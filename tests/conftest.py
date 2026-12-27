"""Shared fixtures. Every test gets its own temporary folder and a test-mode database."""

from __future__ import annotations

from pathlib import Path

import pytest
from werkzeug.security import generate_password_hash

from parking.clock import ReplayClock
from parking.config import Config
from parking.db import connect, migrate

START = 1_798_259_400_000  # 26 Dec 2026, 10:00:00 IST
PASSPHRASE = "test-only passphrase"
PHRASE_HASH = generate_password_hash(PASSPHRASE, method="scrypt:1024:8:1")  # quick, tests only


@pytest.fixture
def config(tmp_path: Path) -> Config:
    return Config(
        mode="test",
        data_dir=tmp_path / "data",
        host="127.0.0.1",
        port=8000,
        allowed_hosts=("localhost",),
        public_base_url="",
        secret_key="k" * 40,
        operator_passphrase_hash=PHRASE_HASH,
        device_keys={"cam-01": "d" * 40},
    )


@pytest.fixture
def con(config: Config):
    migrate(config.db_path, "test")
    db = connect(config.db_path, "test")
    add_sites(db)
    ReplayClock().start(db, START)
    yield db
    db.close()


def add_sites(db) -> None:
    """Two made-up sites, only for tests."""
    for site, bays in (("demo-lot", ("A03", "B02")), ("sample-two", ("C01",))):
        db.execute("INSERT INTO facility (id, name) VALUES (?, ?)", (site, f"Test {site}"))
        for bay in bays:
            db.execute(
                "INSERT INTO bay (facility_id, id, zone) VALUES (?, ?, ?)", (site, bay, bay[0])
            )
            db.execute("INSERT INTO bay_state (facility_id, bay_id) VALUES (?, ?)", (site, bay))


def add_hold(db, name: str, bay: str, visitor: int, site: str = "demo-lot", at: int = START):
    db.execute(
        "INSERT INTO allocation (id, facility_id, bay_id, visitor_id, status, stay_min, held_ms, "
        "hold_expires_ms) VALUES (?, ?, ?, ?, 'held', 60, ?, ?)",
        (name, site, bay, visitor, at, at + 300_000),
    )
