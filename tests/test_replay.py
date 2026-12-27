"""Uses drawn photos with the real replay, worker, intake and detector."""

import csv
import json
from dataclasses import replace

import cv2
import pytest

from parking.__main__ import main
from parking.availability import snapshot
from parking.clock import ClockError, ReplayClock
from parking.db import connect, get_meta, migrate
from parking.media import FILE_COLUMNS
from parking.replay import ReplayError, load_scenario, next_step, progress, reset
from parking.vision import Camera, Settings
from parking.worker import Worker

from .test_vision import BAYS, PATCHES, scene

T0 = 1_798_259_400_000


@pytest.fixture
def demo(tmp_path, config):
    """A loaded replay with two bays: empty, one car, moved camera, no image, two cars."""
    import hashlib

    from .test_config import write
    from .test_layout import sample

    settings = replace(config, mode="replay", data_dir=tmp_path / "data")
    media = tmp_path / "photos"
    media.mkdir()
    rows = []
    for n, cars in enumerate(([], ["A03"], [], [], ["A03", "B02"])):
        name = f"p{n}.png"
        (media / name).write_bytes(cv2.imencode(".png", scene(cars, seed=n + 2))[1].tobytes())
        when = f"2013-03-05T07:0{n}:00-03:00"
        rows.append([name, "", "photo", "s", "calibration", when, "drawn", "own", "no"])
    rows.append(["secret.png", "", "photo", "u", "unseen", when, "drawn", "own", "no"])
    with (media / "manifest.csv").open("w", newline="") as file:
        csv.writer(file).writerows([FILE_COLUMNS, *rows])
    change = {2: "camera_moved", 3: "no_image"}
    steps = [
        {"file": f"p{n}.png"} | ({"change": change[n]} if n in change else {}) for n in range(5)
    ]
    plan = {"facility": "demo-lot", "start": "2026-12-26T10:00:00+05:30", "interval_min": 5}
    (tmp_path / "plan.json").write_text(json.dumps(plan | {"steps": steps}))

    reference = cv2.imencode(".png", scene())[1].tobytes()
    layout = sample() | {"reference_sha256": hashlib.sha256(reference).hexdigest()}
    (tmp_path / "layout.json").write_text(json.dumps(layout))
    (tmp_path / "ref.png").write_bytes(reference)
    camera = Camera(layout, scene(), PATCHES)
    full = camera.features(cv2.GaussianBlur(scene(BAYS)[:, :, 0], (3, 3), 0))
    edge = sum(full[b][0] - camera.empty[b][0] for b in BAYS) / 2
    area = sum(full[b][1] - camera.empty[b][1] for b in BAYS) / 2
    Settings(camera.roi, edge, area, 0.3, 0.5, 60, 10, 0.8, PATCHES).save(tmp_path / "v.json")
    toml = str(write(tmp_path, mode='mode = "replay"'))
    assert main(["migrate", "--config", toml]) == 0
    names = [str(tmp_path / n) for n in ("layout.json", "ref.png", "v.json")]
    command = ["import-layout", names[0], "demo-lot", names[1], "--vision", names[2]]
    assert main([*command, "--config", toml]) == 0
    plan_file = str(tmp_path / "plan.json")
    assert main(["load-replay", str(media), plan_file, "--config", toml]) == 0
    con = connect(settings.db_path, "replay")
    worker = Worker(settings)
    worker.start()
    yield con, worker, settings, media, tmp_path
    worker.stop()
    con.close()


def play(con, worker):
    seen = []
    for _ in range(progress(con)[1]):
        next_step(con)
        worker.tick()
        now = ReplayClock().now(con)
        s = snapshot(con, "demo-lot", now)
        seen.append(((now - T0) // 1000, s.site_status, s.count, s.last_attempt))
    return seen


def test_two_resets_give_the_same_ordered_counts(demo):
    con, worker, *_ = demo
    first = play(con, worker)
    assert first == [
        (5, "available", 2, "ok"),
        (305, "available", 1, "ok"),
        (605, "available", 1, "failed"),  # still inside the seven minutes
        (905, "unknown", None, "failed"),
        (1205, "full", 0, "ok"),
    ]
    with pytest.raises(ReplayError, match="ended"):
        next_step(con)
    reset(con)
    assert snapshot(con, "demo-lot", ReplayClock().now(con)).site_status == "unknown"
    assert play(con, worker) == first
    reasons = [r[0] for r in con.execute("SELECT reason FROM batch WHERE status = 'failed'")]
    assert reasons == ["camera_moved", "no_image"]


def test_original_scenario_and_processing_times_stay_apart(demo):
    con, worker, *_ = demo
    next_step(con)
    worker.tick()
    row = con.execute(
        "SELECT m.original_capture_ms, m.source, b.capture_ms, b.started_ms, b.finished_ms "
        "FROM batch b JOIN media m ON m.id = b.media_id"
    ).fetchone()
    assert row["original_capture_ms"] < 1_400_000_000_000  # 2013
    assert row["capture_ms"] == T0
    assert row["source"] == "replay"
    assert row["finished_ms"] >= row["started_ms"] > 1_700_000_000_000


def test_steps_cannot_race(demo):
    con, worker, *_ = demo
    next_step(con)
    for action in (next_step, reset):
        with pytest.raises(ReplayError) as error:
            action(con)
        assert error.value.code == "batch_running"
    assert progress(con) == (1, 5)
    for _ in range(3):
        worker.tick()
    assert con.execute("SELECT count(*) FROM batch").fetchone()[0] == 1  # no schedule in replay


def test_replay_cannot_touch_live_data(demo, tmp_path):
    con, worker, settings, media, folder = demo
    path = folder / "data" / "live" / "parking.db"
    migrate(path, "live")
    live = connect(path, "live")
    before = "\n".join(live.iterdump())
    for action in (next_step, reset):
        with pytest.raises(ReplayError) as error:
            action(live)
        assert error.value.code == "wrong_mode"
    with pytest.raises(ReplayError):
        load_scenario(live, settings, media, folder / "plan.json")
    with pytest.raises(ClockError):
        ReplayClock().now(live)
    play(con, worker)
    reset(con)
    assert "\n".join(live.iterdump()) == before
    live.close()


@pytest.mark.parametrize(
    "steps", [[], [{"file": "secret.png"}], [{"file": "gone.png"}], [{"file": "p0.png"}] * 2]
)
def test_bad_scenarios(demo, steps):
    con, _, settings, media, folder = demo
    before = get_meta(con, "scenario")
    plan = json.loads((folder / "plan.json").read_text()) | {"steps": steps}
    (folder / "bad.json").write_text(json.dumps(plan))
    with pytest.raises(ReplayError):
        load_scenario(con, settings, media, folder / "bad.json")
    assert get_meta(con, "scenario") == before


def test_uncalibrated_site_fails_clearly(demo):
    con, worker, settings, *_ = demo
    for file in (settings.mode_dir / "layouts").glob("*.json"):
        file.unlink()
    next_step(con)
    worker.tick()
    assert con.execute("SELECT status, reason FROM batch").fetchone()[1] == "not_calibrated"
