"""Speed and memory on this laptop. Targets are in docs/metrics.md, section 2.

Run from the project folder: python scripts/bench.py REPORT.json
Uses real calibration photos, the real service, and a temporary data folder.
"""

from __future__ import annotations

import ctypes
import http.client
import json
import os
import platform
import re
import statistics
import subprocess
import sys
import tempfile
import time
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from ctypes import wintypes
from pathlib import Path

ROOT = Path(__file__).parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "scripts")]

from make_clip import make_clip  # noqa: E402

from parking.__main__ import main  # noqa: E402
from parking.batch import Job  # noqa: E402
from parking.clock import ReplayClock  # noqa: E402
from parking.config import load_config  # noqa: E402
from parking.db import connect, write_tx  # noqa: E402
from parking.intake import store_media  # noqa: E402
from parking.worker import Worker, request_job  # noqa: E402

PORT, CLIENTS, ROUNDS, STILLS, CLIPS = 8123, 20, 5, 20, 20
START = 1_798_259_400_000
TARGETS = {"still_s": 20, "clip_s": 60, "hold_ms": 500, "page_ms": 1000}


class Memory(ctypes.Structure):
    _fields_ = [("cb", wintypes.DWORD), ("PageFaultCount", wintypes.DWORD)] + [
        (name, ctypes.c_size_t)
        for name in "PeakWorkingSetSize WorkingSetSize a b c d PagefileUsage PeakPagefileUsage".split()
    ]


def peak_mb(pid: int) -> float:
    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel.OpenProcess.restype = wintypes.HANDLE
    kernel.K32GetProcessMemoryInfo.argtypes = [
        wintypes.HANDLE,
        ctypes.POINTER(Memory),
        wintypes.DWORD,
    ]
    kernel.CloseHandle.argtypes = [wintypes.HANDLE]
    handle = kernel.OpenProcess(0x1000, False, pid)
    info = Memory(cb=ctypes.sizeof(Memory))
    ok = kernel.K32GetProcessMemoryInfo(handle, ctypes.byref(info), info.cb)
    kernel.CloseHandle(handle)
    return round(info.PeakWorkingSetSize / 2**20, 1) if ok else -1


def figures(times: list[float], target: float) -> dict:
    ranked = sorted(times)
    p95 = ranked[max(0, -(-len(ranked) * 95 // 100) - 1)]
    return {
        "count": len(times),
        "median": round(statistics.median(times), 2),
        "p95": round(p95, 2),
        "max": round(ranked[-1], 2),
        "target_p95": target,
        "met": p95 <= target,
    }


class Phone:
    """One visitor with its own local address, so the per-address limit works as in real use."""

    def __init__(self, number: int) -> None:
        self.number, self.source = number, (f"127.0.0.{number + 2}", 0)
        page, headers = self.ask("GET", "/me")[1:]
        self.cookie = headers["Set-Cookie"].split(";")[0]
        self.token = re.search(rb'name="token" value="(\w+)"', page).group(1).decode()

    def ask(self, method: str, path: str, body: dict | None = None, key: str = ""):
        headers = {"Host": f"localhost:{PORT}", "Cookie": getattr(self, "cookie", "")}
        if body is not None:
            headers |= {"X-CSRF-Token": self.token, "Idempotency-Key": key}
            headers["Content-Type"] = "application/json"
        link = http.client.HTTPConnection("127.0.0.1", PORT, 30, source_address=self.source)
        link.request(method, path, json.dumps(body) if body is not None else None, headers)
        reply = link.getresponse()
        data = reply.read()
        link.close()
        return reply.status, data, reply.headers


def timed(call, *args):
    start = time.perf_counter()
    result = call(*args)
    return (time.perf_counter() - start) * 1000, result


def run(report: Path, folder: Path) -> int:
    from werkzeug.security import generate_password_hash

    toml = folder / "config.toml"
    toml.write_text(
        f'mode = "test"\ndata_dir = "data"\n[server]\nport = {PORT}\n'
        f'allowed_hosts = ["localhost"]\n[security]\nsecret_key = "{"k" * 40}"\n'
        f'operator_passphrase_hash = "{generate_password_hash("bench only")}"\n',
        encoding="utf-8",
    )
    photos = sorted((ROOT / "media" / "calibration").glob("2013-03-09*.jpg"))
    layout, vision = "layouts/demo-lot.json", "layouts/demo-lot.vision.json"
    reference = "media/calibration/2013-03-09_07_30_01.jpg"
    main(["migrate", "--config", str(toml)])
    main(["import-layout", layout, "demo-lot", reference, "--vision", vision, "--config", str(toml)])
    config = load_config(toml)
    con = connect(config.db_path, "test")
    ReplayClock().start(con, START)
    worker = Worker(config)
    worker.scheduled = False
    worker.start()

    def check(path: Path, kind: str, moment: int = 0) -> tuple[float, str]:
        """From the request to the published result, in seconds. Time to store is not included."""
        now = ReplayClock().advance(con, 60_000)
        with path.open("rb") as stream:
            media = store_media(
                con,
                config.mode_dir / "media",
                facility="demo-lot",
                kind=kind,
                source="operator",
                stream=stream,
                capture_ms=now - moment,
                now=now,
            )
        with write_tx(con):
            request_job(con, Job("demo-lot", media, now, now, moment))
        took, _ = timed(worker.tick)
        row = con.execute("SELECT status, reason FROM batch ORDER BY id DESC LIMIT 1").fetchone()
        states = con.execute(
            "SELECT group_concat(bay_id || state) FROM observation WHERE batch_id = "
            "(SELECT MAX(id) FROM batch)"
        ).fetchone()[0]
        if row["status"] != "published":
            raise SystemExit(f"{path.name}: {row['status']} {row['reason']}")
        return took / 1000, states

    stills = [check(p, "still") for p in photos[:STILLS]]
    clips = []
    for number in range(CLIPS):
        make_clip(photos[number], folder / "clip.mp4")
        clips.append(check(folder / "clip.mp4", "clip", 9_000 + number))
    same = sum(a[1] == b[1] for a, b in zip(stills, clips, strict=True))

    # The interpreter itself, not the small launcher in the environment folder, so that the
    # memory figure belongs to the service.
    command = [sys._base_executable, "-m", "parking", "serve", "--config", str(toml)]
    settings = os.environ | {"PYTHONPATH": os.pathsep.join(p for p in sys.path if p)}
    server = subprocess.Popen(  # noqa: S603 - our own program
        command,
        cwd=ROOT,
        env=settings,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    try:
        for _ in range(100):
            try:
                phones = [Phone(n) for n in range(CLIENTS)]
                break
            except OSError:
                time.sleep(0.1)
        holds, answers, winners, most = [], Counter(), 0, 0
        with ThreadPoolExecutor(CLIENTS) as pool:
            for turn in range(ROUNDS):
                check(photos[STILLS + turn], "still")

                def hold(phone: Phone, turn: int = turn):
                    key = f"bench-phone-{phone.number:03d}-{turn}-hold"
                    return timed(
                        phone.ask, "POST", "/api/f/demo-lot/holds", {"stay_minutes": 60}, key
                    )

                results = list(pool.map(hold, phones))
                holds += [took for took, _ in results]
                answers.update(status for _, (status, _, _) in results)
                if {status for _, (status, _, _) in results} - {201, 409}:
                    raise SystemExit(f"Not a valid test. Answers: {dict(answers)}")
                won = [json.loads(r[1]) for _, r in results if r[0] == 201]
                winners += len(won)
                most = max([most, *Counter(w["bay"] for w in won).values()])
                for phone, (_, reply) in zip(phones, results, strict=True):
                    if reply[0] == 201:
                        name = json.loads(reply[1])["allocation"]
                        key = f"bench-phone-{phone.number:03d}-{turn}-cancel"
                        phone.ask("POST", f"/api/allocations/{name}/cancel", {}, key)
            pages = {}
            for name, path in (("sign", "/f/demo-lot/sign"), ("phone", "/f/demo-lot")):
                got = list(pool.map(lambda p, x=path: timed(p.ask, "GET", x), phones * 5))
                assert all(r[0] == 200 for _, r in got)
                pages[name] = [took for took, _ in got]
        result = {
            "computer": platform.processor(),
            "windows": platform.version(),
            "python": platform.python_version(),
            "still_s": figures([s for s, _ in stills], TARGETS["still_s"]),
            "clip_s": figures([s for s, _ in clips], TARGETS["clip_s"]),
            "clip_result_same_as_photo": f"{same} of {CLIPS}",
            "hold_ms": figures(holds, TARGETS["hold_ms"]),
            "hold_answers": dict(answers),
            "holds_won": winners,
            "most_owners_of_one_bay": most,
            "sign_ms": figures(pages["sign"], TARGETS["page_ms"]),
            "phone_ms": figures(pages["phone"], TARGETS["page_ms"]),
            "service_peak_mb": peak_mb(server.pid),
            "worker_peak_mb": peak_mb(os.getpid()),
        }
    finally:
        server.terminate()
        server.wait(10)
        worker.stop()
        con.close()
    report.write_text(json.dumps(result, indent=1) + "\n", encoding="utf-8")
    print(json.dumps(result, indent=1))
    parts = [v for v in result.values() if isinstance(v, dict) and "met" in v]
    return 0 if all(v["met"] for v in parts) and most == 1 else 1


if __name__ == "__main__":
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as place:
        sys.exit(run(Path(sys.argv[1]).resolve(), Path(place)))
