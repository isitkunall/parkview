"""Commands: init-config, phone, migrate, serve, import-layout, show-layout, check-media,
import-pklot, calibrate, measure, worker,
load-replay, add-device, send-test-still,
clean, backup, restore, export."""

from __future__ import annotations

import argparse
import getpass
import logging
import os
import re
import secrets
import sqlite3
import sys
import time
from logging.handlers import TimedRotatingFileHandler
from pathlib import Path

from .config import Config, ConfigError, load_config
from .db import DatabaseError, connect, migrate

WAIT_S = 65  # a little longer than a worker's lease
EXAMPLE = Path(__file__).parents[1] / "config.example.toml"


def init_config(path: Path) -> None:
    from werkzeug.security import generate_password_hash

    if path.exists():
        raise ConfigError(f"{path.name} already exists. It was not changed.")
    phrase = getpass.getpass("Choose an operator passphrase (at least 10 characters): ")
    if len(phrase) < 10:
        raise ConfigError("The passphrase is too short. Nothing was saved.")
    if getpass.getpass("Type it again: ") != phrase:
        raise ConfigError("The passphrases do not match. Nothing was saved.")
    text = EXAMPLE.read_text(encoding="utf-8")
    for name, value in (
        ("secret_key", secrets.token_urlsafe(48)),
        ("operator_passphrase_hash", generate_password_hash(phrase)),
    ):
        text = re.sub(rf'(?m)^{name} = "".*$', lambda _, n=name, v=value: f'{n} = "{v}"', text)
    with path.open("x", encoding="utf-8", newline="\n") as file:
        file.write(text)
    print(f"Saved {path.name}. Keep it private.")


def start_logs(config: Config, name: str) -> None:
    """Each program has its own file. Windows cannot rename a log that two programs use."""
    folder = config.mode_dir / "logs"
    folder.mkdir(parents=True, exist_ok=True)
    handler = TimedRotatingFileHandler(
        folder / f"{name}.log", when="midnight", backupCount=7, encoding="utf-8", delay=True
    )
    handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(message)s"))
    logger = logging.getLogger("parking")
    logger.setLevel(logging.INFO)
    logger.addHandler(handler)


def serve(config: Config) -> None:
    from waitress import create_server

    from .network import listen_on, phone_status
    from .web import create_app

    connect(config.db_path, config.mode).close()  # stop early with a clear message
    start_logs(config, "web")
    server = create_server(
        create_app(config),
        listen=listen_on(config),
        threads=8,
        ident="",
        max_request_body_size=201 * 1024 * 1024,
    )
    print(f"Running in {config.mode} mode at http://127.0.0.1:{config.port}", flush=True)
    phone = phone_status(config)
    print("Phones:", phone.link if phone.ok else f"{phone.problem} {phone.fix}", flush=True)
    print("Press Ctrl+C to stop.", flush=True)
    server.run()


def show_media(folder: Path, bays: list[str]) -> int:
    from .media import check_media

    report = check_media(folder, bays)
    print(f"Files: {report.files}. Sessions: {len(report.sessions)}.")
    for group, counts in report.states.items():
        print(f"{group}: " + ", ".join(f"{n} {state}" for state, n in counts.items()))
    for problem in report.problems:
        print(f"- {problem}")
    print(f"Problems: {len(report.problems)}" if report.problems else "No problems found.")
    return 1 if report.problems else 0


def show_layout(file: Path, facility: str, photo: Path, out: Path) -> int:
    import cv2

    from .layout import LayoutError, check_reference, draw_layout, read_layout

    try:
        data = read_layout(file, facility)
        picture = draw_layout(data, check_reference(data, photo.read_bytes()))
        out.write_bytes(cv2.imencode(".jpg", picture)[1].tobytes())
    except (LayoutError, OSError) as error:
        print(f"Cannot show the layout: {error}", file=sys.stderr)
        return 2
    print(f"Saved {out.name}. Check every outline by eye.")
    return 0


def work(config: Config) -> int:
    from .worker import LeaseHeld, Worker

    start_logs(config, "worker")
    worker = Worker(config)
    print(f"Worker running in {config.mode} mode. Press Ctrl+C to stop.", flush=True)
    for second in range(WAIT_S + 1):
        try:
            worker.renew()
            break
        except LeaseHeld as error:
            if second == 0:
                print("Another worker is running, or was just closed. Waiting up to a minute.")
                sys.stdout.flush()
            if second == WAIT_S:
                worker.con.close()
                print(f"Cannot start: {error}", file=sys.stderr)
                return 2
            time.sleep(1)
    worker.loop()
    return 0


def load_replay(config: Config, media: Path, scenario: Path) -> int:
    from .replay import ReplayError, load_scenario

    con = connect(config.db_path, config.mode)
    try:
        steps = load_scenario(con, config, media, scenario)
    except ReplayError as error:
        print(f"Cannot load the replay: {error}", file=sys.stderr)
        return 2
    finally:
        con.close()
    print(f"Replay ready with {steps} steps.")
    return 0


def add_device(config: Config, device: str, facility: str) -> int:
    if device not in config.device_keys:
        raise ConfigError(f"Add a key for '{device}' under [devices] in config.toml first.")
    con = connect(config.db_path, config.mode)
    try:
        con.execute("INSERT INTO device (id, facility_id) VALUES (?, ?)", (device, facility))
    except sqlite3.IntegrityError:
        print("That car park does not exist, or the camera is already added.", file=sys.stderr)
        return 2
    finally:
        con.close()
    print(f"{device} added to {facility}.")
    return 0


def send_test_still(config: Config, device: str, photo: Path, seq: int) -> int:
    """Checks the upload rules from the laptop. This is never evidence about a real board."""
    import urllib.error
    import urllib.request

    from .clock import to_iso, wall_ms
    from .security import device_signature

    if device not in config.device_keys:
        raise ConfigError(f"There is no key for '{device}' in config.toml.")
    body, at = photo.read_bytes(), to_iso(wall_ms())
    headers = {
        "Content-Type": "image/jpeg",
        "X-Device-Id": device,
        "X-Seq": str(seq),
        "X-Captured-At": at,
        "X-Signature": device_signature(config.device_keys[device], device, str(seq), at, body),
        "User-Agent": "parking-protocol-test",
    }
    url = f"http://127.0.0.1:{config.port}/api/device/stills"
    try:
        call = urllib.request.Request(url, body, headers)  # noqa: S310 - own local server
        with urllib.request.urlopen(call, timeout=10) as reply:  # noqa: S310
            status, text = reply.status, reply.read().decode()
    except urllib.error.HTTPError as error:
        status, text = error.code, error.read().decode()
    except urllib.error.URLError:
        print("PROTOCOL TEST: the laptop service did not answer.", file=sys.stderr)
        return 2
    print(f"PROTOCOL TEST, not a real camera. Reply {status}: {text.strip()}")
    return 0 if status in (200, 202) else 1


def import_layout(
    config: Config, file: Path, facility: str, photo: Path, vision: Path | None = None
) -> int:
    from .layout import LayoutError, check_reference, read_layout, save_layout
    from .vision import Settings, VisionError, roi_version

    try:
        data = read_layout(file, facility)
        check_reference(data, photo.read_bytes())
        if vision and Settings.load(vision).roi != roi_version(data):
            raise VisionError("The detection settings belong to another layout.")
    except (LayoutError, VisionError) as error:
        print(f"Layout refused:\n{error}", file=sys.stderr)
        return 2
    con = connect(config.db_path, config.mode)
    try:
        version = save_layout(con, data, facility)
        folder = config.mode_dir / "layouts"
        folder.mkdir(parents=True, exist_ok=True)
        (folder / f"{facility}-{version}.photo").write_bytes(photo.read_bytes())
        if vision:
            (folder / f"{facility}-{version}.json").write_bytes(vision.read_bytes())
    finally:
        con.close()
    print(f"{facility}: layout version {version} saved with {len(data['bays'])} bays.")
    return 0


def run_vision(options: argparse.Namespace) -> int:
    import json

    from .layout import LayoutError, check_reference, read_layout
    from .measure import calibrate, evaluate, write_report
    from .vision import Camera, Detector, Settings, VisionError

    try:
        facility = json.loads(options.layout.read_text(encoding="utf-8"))["facility"]
        layout = read_layout(options.layout, facility)
        reference = check_reference(layout, options.photo.read_bytes())
        if options.command == "calibrate":
            patches = json.loads(options.patches.read_text(encoding="utf-8"))
            settings = calibrate(Camera(layout, reference, patches), options.media, patches)
            settings.save(options.settings)
            print(f"Saved {options.settings.name}: low {settings.low}, high {settings.high}")
            return 0
        if options.report.exists():
            raise VisionError("This report already exists. The set was already measured.")
        settings = Settings.load(options.settings)
        detector = Detector(Camera(layout, reference, settings.patches), settings)
        report = evaluate(detector, options.media, options.set)
        write_report(report, options.report)
    except (LayoutError, VisionError, OSError, KeyError, ValueError) as error:
        print(f"Cannot continue: {error}", file=sys.stderr)
        return 2
    for name, value in report["rates"].items():
        print(f"{name}: " + ("undefined" if value is None else f"{value:.2%}"))
    print(f"Pictures {report['pictures']}, rejected {report['rejected']}")
    print("Targets met" if report["targets_met"] else "Targets NOT met")
    return 0


def main(arguments: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m parking")
    commands = parser.add_subparsers(dest="command", required=True)
    for name in ("init-config", "migrate", "serve", "worker"):
        command = commands.add_parser(name)
        command.add_argument("--config", type=Path, help="settings file, default config.toml")
    command = commands.add_parser("phone", help="set the address that phones open, for the QR code")
    command.add_argument("--address", help="one of this laptop's addresses")
    command.add_argument("--yes", action="store_true", help="save without asking")
    command.add_argument("--config", type=Path)
    for name in ("import-layout", "show-layout"):
        command = commands.add_parser(name)
        command.add_argument("file", type=Path)
        command.add_argument("facility")
        command.add_argument("photo", type=Path, help="the reference photo")
        if name == "show-layout":
            command.add_argument("out", type=Path, help="picture to create, .jpg")
        else:
            command.add_argument("--config", type=Path)
            command.add_argument("--vision", type=Path, help="frozen detection settings")
    command = commands.add_parser("load-replay")
    command.add_argument("media", type=Path)
    command.add_argument("scenario", type=Path)
    command.add_argument("--config", type=Path)
    command = commands.add_parser("add-device")
    command.add_argument("device")
    command.add_argument("facility")
    command.add_argument("--config", type=Path)
    command = commands.add_parser("send-test-still", help="protocol test, not a real camera")
    command.add_argument("device")
    command.add_argument("photo", type=Path)
    command.add_argument("--seq", type=int, required=True)
    command.add_argument("--config", type=Path)
    for name, text in (
        ("clean", "delete data past its time; the worker also does this every hour"),
        ("backup", "complete copy, last three kept"),
        ("restore", "copy a backup into a new, empty data folder"),
        ("export", "results without private fields, as CSV"),
    ):
        command = commands.add_parser(name, help=text)
        if name in ("restore", "export"):
            command.add_argument("folder", type=Path)
        command.add_argument("--config", type=Path)
    command = commands.add_parser("check-media")
    command.add_argument("folder", type=Path)
    command.add_argument("--bays", nargs="+", required=True)
    for name in ("calibrate", "measure"):
        command = commands.add_parser(name)
        command.add_argument("media", type=Path)
        command.add_argument("layout", type=Path)
        command.add_argument("photo", type=Path, help="the reference photo")
        command.add_argument("settings", type=Path)
        if name == "calibrate":
            command.add_argument("patches", type=Path, help="fixed objects in the view, JSON")
        else:
            command.add_argument("set", choices=("calibration", "unseen"))
            command.add_argument("report", type=Path, help="new file, never replaced")
    command = commands.add_parser("import-pklot")
    command.add_argument("archive", type=Path)
    command.add_argument("work", type=Path, help="folder for the unpacked camera files")
    command.add_argument("media", type=Path)
    options = parser.parse_args(arguments)
    if options.command == "import-pklot":
        from .pklot import ImportProblem, import_pklot

        try:
            print("\n".join(import_pklot(options.archive, options.work, options.media)))
        except (ImportProblem, OSError) as error:
            print(f"Cannot import: {error}", file=sys.stderr)
            return 2
        return 0
    if options.command == "check-media":
        return show_media(options.folder, options.bays)
    if options.command in ("calibrate", "measure"):
        return run_vision(options)
    if options.command == "show-layout":
        return show_layout(options.file, options.facility, options.photo, options.out)
    path = options.config or Path(os.environ.get("PARKING_CONFIG", "config.toml"))
    try:
        if options.command == "init-config":
            init_config(path)
            return 0
        if options.command == "phone":
            from .network import set_up

            return set_up(path, options.address, options.yes)
        config = load_config(path)
        if options.command == "migrate":
            count = migrate(config.db_path, config.mode)
            print(f"Database ready ({config.mode} mode). Steps applied: {count}")
        elif options.command == "import-layout":
            return import_layout(
                config, options.file, options.facility, options.photo, options.vision
            )
        elif options.command == "worker":
            return work(config)
        elif options.command == "load-replay":
            return load_replay(config, options.media, options.scenario)
        elif options.command == "add-device":
            return add_device(config, options.device, options.facility)
        elif options.command == "send-test-still":
            return send_test_still(config, options.device, options.photo, options.seq)
        elif options.command in ("clean", "backup", "restore", "export"):
            from .keep import KeepError, run

            try:
                return run(options.command, config, getattr(options, "folder", None))
            except (KeepError, FileExistsError) as error:
                text = str(error) if isinstance(error, KeepError) else "That file already exists."
                print(f"Stopped: {text}", file=sys.stderr)
                return 2
        else:
            serve(config)
    except (ConfigError, DatabaseError) as error:
        print(f"Cannot continue: {error}", file=sys.stderr)
        return 2
    except sqlite3.Error as error:
        print(f"Cannot use the database: {type(error).__name__}", file=sys.stderr)
        return 2
    except OSError as error:
        print(f"Cannot start: {error.strerror or type(error).__name__}", file=sys.stderr)
        return 2
    except KeyboardInterrupt:
        print("Stopped.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
