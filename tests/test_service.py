import socket
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

import pytest

from parking.db import migrate
from parking.web import create_app

from .conftest import PHRASE_HASH, START, add_hold

ROOT = Path(__file__).parents[1]
LOCAL = {"base_url": "http://localhost"}


@pytest.fixture
def client(config, con):
    return create_app(config).test_client()


def test_health_and_readiness(client):
    assert client.get("/healthz", **LOCAL).json == {"status": "ok"}
    ready = client.get("/readyz", **LOCAL)
    assert (ready.status_code, ready.json["checks"]) == (200, {"database": "ok"})
    assert ready.headers["X-Request-Id"].startswith("r-")
    assert ready.headers["Cache-Control"] == "no-store"


@pytest.mark.parametrize("damage", ["missing", "broken", "wrong mode"])
def test_bad_database_is_not_ready_and_leaks_nothing(config, damage):
    config.db_path.parent.mkdir(parents=True)
    if damage == "broken":
        config.db_path.write_bytes(b"this is not a database" * 100)
    elif damage == "wrong mode":
        migrate(config.db_path, "replay")
    client = create_app(config).test_client()
    assert client.get("/healthz", **LOCAL).status_code == 200
    for path in ("/readyz", "/api/facilities"):
        reply = client.get(path, **LOCAL)
        assert reply.status_code == 503
        for private in ("Traceback", str(config.data_dir), "sqlite", ".py"):
            assert private not in reply.text


def test_facilities(client):
    body = client.get("/api/facilities", **LOCAL).json
    assert [f["id"] for f in body["facilities"]] == ["demo-lot", "sample-two"]
    assert body["mode"] == "test"


def test_unknown_page_and_unexpected_fault(config, con, caplog):
    app = create_app(config)

    @app.get("/api/broken")
    def broken():
        raise RuntimeError("private detail 12345")

    client = app.test_client()
    missing = client.get("/api/nothing", **LOCAL)
    assert (missing.status_code, missing.json["error"]["code"]) == (404, "not_found")
    fault = client.get("/api/broken", **LOCAL)
    assert fault.status_code == 500
    assert "12345" not in fault.text + caplog.text
    assert fault.json["error"]["request_id"] in caplog.text


def free_port():
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        return probe.getsockname()[1]


class Server:
    """The real program, started the way a user starts it."""

    def __init__(self, folder):
        self.port, self.folder = free_port(), folder
        self.settings = folder / "config.toml"
        self.settings.write_text(
            f'mode = "test"\n[server]\nport = {self.port}\nallowed_hosts = ["127.0.0.1"]\n'
            f'[security]\nsecret_key = "{"s" * 40}"\noperator_passphrase_hash = "{PHRASE_HASH}"\n',
            encoding="utf-8",
        )

    def command(self, name):
        return [sys.executable, "-m", "parking", name, "--config", str(self.settings)]

    def run(self, name):
        return subprocess.run(
            self.command(name), cwd=ROOT, capture_output=True, text=True, timeout=20
        )

    def __enter__(self):
        self.process = subprocess.Popen(
            self.command("serve"), cwd=ROOT, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL
        )
        for _ in range(100):
            try:
                self.get("/healthz")
                return self
            except urllib.error.URLError:
                time.sleep(0.1)
        self.__exit__()
        raise AssertionError("The server did not start.")

    def get(self, path):
        with urllib.request.urlopen(f"http://127.0.0.1:{self.port}{path}", timeout=5) as reply:
            return reply.status, reply.read().decode()

    def __exit__(self, *_):
        self.process.kill()
        self.process.wait(10)


def test_real_server_starts_stops_and_keeps_data(tmp_path):
    from parking.db import connect

    server = Server(tmp_path)
    early = server.run("serve")
    assert early.returncode == 2
    assert "python -m parking migrate" in early.stderr
    assert "Traceback" not in early.stderr
    assert server.run("migrate").returncode == 0
    with server:
        assert server.get("/readyz")[0] == 200
        db = connect(tmp_path / "data" / "test" / "parking.db", "test")
        db.execute("INSERT INTO facility (id, name) VALUES ('kept', 'Kept site')")
        db.execute("INSERT INTO bay VALUES ('kept', 'A01', 'A', 'ordinary')")
        db.execute("INSERT INTO visitor VALUES (1, 'h', 0)")
        add_hold(db, "one", "A01", 1, "kept", START)
        db.close()
        assert "kept" in server.get("/api/facilities")[1]
    with server:  # killed above, started again
        assert "kept" in server.get("/api/facilities")[1]
    db = connect(tmp_path / "data" / "test" / "parking.db", "test")
    assert db.execute("SELECT status FROM allocation").fetchone()["status"] == "held"
    db.close()


def test_missing_settings_give_a_clear_message(tmp_path):
    result = subprocess.run(
        [sys.executable, "-m", "parking", "serve", "--config", str(tmp_path / "none.toml")],
        cwd=ROOT,
        capture_output=True,
        text=True,
        timeout=20,
    )
    assert result.returncode == 2
    assert "init-config" in result.stderr
    assert "Traceback" not in result.stderr


def test_init_config_makes_usable_private_settings(tmp_path, monkeypatch, capsys):
    from parking import __main__ as program
    from parking.config import load_config

    path = tmp_path / "config.toml"
    monkeypatch.setattr(program.getpass, "getpass", lambda _: "a long passphrase")
    assert program.main(["init-config", "--config", str(path)]) == 0
    config = load_config(path)
    assert "a long passphrase" not in path.read_text(encoding="utf-8")
    assert config.secret_key not in capsys.readouterr().out
    assert program.main(["init-config", "--config", str(path)]) == 2
    assert load_config(path) == config
