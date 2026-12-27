"""Phone link: the right addresses, honest problems, and no operator pages on the Wi-Fi."""

import re
import tomllib
from dataclasses import replace

import pytest

from parking import network
from parking.__main__ import main
from parking.web import create_app

from .conftest import PASSPHRASE, START
from .helpers import add_layouts
from .test_access import LOCAL, login
from .test_roles import calls

WIFI = "192.168.1.20"
LINK = f"http://{WIFI}:8000"


@pytest.fixture
def wifi(monkeypatch):
    """This laptop has one Wi-Fi address, and the website answers on it."""
    found = [WIFI]
    monkeypatch.setattr(network, "wifi_addresses", lambda: list(found))
    monkeypatch.setattr(network, "answers", lambda host, port: True)
    return found


@pytest.fixture
def linked(config):
    return replace(config, public_base_url=LINK, allowed_hosts=("localhost", WIFI))


def test_real_addresses_are_private_and_not_this_laptop_only():
    for address in network.wifi_addresses():
        assert re.fullmatch(r"\d+\.\d+\.\d+\.\d+", address)
        assert not address.startswith(("127.", "169.254."))


def test_listens_on_laptop_and_wifi(config, linked, wifi):
    assert network.listen_on(config) == "127.0.0.1:8000"
    assert network.listen_on(linked) == f"127.0.0.1:8000 {WIFI}:8000"
    wifi[:] = ["192.168.1.77"]  # an address that is gone would stop the program
    assert network.listen_on(linked) == "127.0.0.1:8000"
    assert network.listen_on(replace(config, host=WIFI)) == "127.0.0.1:8000"


def test_operator_pages_refused_on_wifi_address(linked, con, wifi):
    add_layouts(con)
    app = create_app(linked, lambda: START)
    phone = app.test_client()
    tried = 0
    for rule, method, path in calls(app):
        if "/operator" in rule:
            for where, client_address in (
                (LINK, "192.168.1.50"),
                ("http://localhost", "192.168.1.50"),  # a false Host header does not help
                (LINK, "127.0.0.1"),
            ):
                reply = phone.open(
                    path,
                    method=method,
                    base_url=where,
                    environ_overrides={"REMOTE_ADDR": client_address},
                )
                assert reply.status_code == 403, (rule, where)
                tried += 1
    assert tried > 30
    away = {"REMOTE_ADDR": "192.168.1.50"}
    assert phone.get("/f/demo-lot", base_url=LINK, environ_overrides=away).status_code == 200
    assert login(app.test_client()).status_code == 200  # still works on the laptop


def test_changed_wifi_address_is_reported(linked, wifi):
    assert network.phone_status(linked) == network.PhoneStatus(True, LINK, None, None)
    wifi[:] = ["192.168.1.77"]
    status = network.phone_status(linked)
    assert not status.ok and "192.168.1.77" in status.fix
    assert "python -m parking phone" in status.fix
    wifi[:] = []
    assert "Wi-Fi" in network.phone_status(linked).problem


def test_silent_website_is_reported(linked, wifi, monkeypatch):
    monkeypatch.setattr(network, "answers", lambda host, port: False)
    status = network.phone_status(linked)
    assert not status.ok and "start" in status.fix.lower()


def test_sign_without_link_explains(config, linked, con, wifi):
    add_layouts(con)
    plain = create_app(config, lambda: START).test_client().get("/f/demo-lot/sign", **LOCAL).text
    assert "Phone link is not set up" in plain and "qr.svg" not in plain
    client = create_app(linked, lambda: START).test_client()
    assert "qr.svg" in client.get("/f/demo-lot/sign", **LOCAL).text
    wifi[:] = ["192.168.1.77"]  # the hotspot was restarted: no dead QR
    page = client.get("/f/demo-lot/sign", **LOCAL).text
    assert "qr.svg" not in page and "Phone link has stopped" in page


def test_qr_never_contains_localhost(config, con):
    add_layouts(con)
    for url in ("http://localhost:8000", "http://127.0.0.1:8000"):
        client = create_app(replace(config, public_base_url=url), lambda: START).test_client()
        for kind in ("png", "svg"):
            assert client.get(f"/f/demo-lot/qr.{kind}", **LOCAL).status_code == 404


SETTINGS = f"""mode = "replay"   # keep this note
data_dir = "data"

[server]
host = "192.168.9.9"
port = 8000
allowed_hosts = ["127.0.0.1", "localhost", "192.168.9.9"]
public_base_url = "http://192.168.9.9:8000"

[security]
secret_key = "{"s" * 40}"
operator_passphrase_hash = "scrypt:1:1:1$x$y"

[devices]
"cam-01" = "{"d" * 40}"
"""


def test_phone_command_changes_only_the_link(tmp_path, wifi, monkeypatch, capsys):
    file = tmp_path / "config.toml"
    file.write_text(SETTINGS, encoding="utf-8")
    monkeypatch.setattr("builtins.input", lambda _: "n")
    assert main(["phone", "--config", str(file)]) == 0
    assert file.read_text(encoding="utf-8") == SETTINGS  # "no" changes nothing
    monkeypatch.setattr("builtins.input", lambda _: "y")
    assert main(["phone", "--config", str(file)]) == 0
    old, new = tomllib.loads(SETTINGS), tomllib.loads(file.read_text(encoding="utf-8"))
    assert new["server"] == {
        "host": "127.0.0.1",
        "port": 8000,
        "allowed_hosts": ["127.0.0.1", "localhost", WIFI],
        "public_base_url": LINK,
    }
    assert {k: v for k, v in new.items() if k != "server"} == {
        k: v for k, v in old.items() if k != "server"
    }
    assert "# keep this note" in file.read_text(encoding="utf-8")
    assert (tmp_path / "config.toml.before-phone").read_text(encoding="utf-8") == SETTINGS
    shown = capsys.readouterr().out
    assert LINK in shown and "s" * 40 not in shown
    wifi[:] = []
    assert main(["phone", "--config", str(file)]) == 2


def test_operator_passphrase_is_not_asked_on_a_phone(linked, con, wifi):
    client = create_app(linked, lambda: START).test_client()
    page = client.get(
        "/operator/login", base_url=LINK, environ_overrides={"REMOTE_ADDR": "192.168.1.50"}
    )
    assert "Passphrase" not in page.text and "on the laptop" in page.text
    assert PASSPHRASE not in page.text
