"""Load and check settings. Bad settings stop the program with a clear message."""

from __future__ import annotations

import tomllib
from dataclasses import dataclass, field
from pathlib import Path
from urllib.parse import urlsplit

MODES = ("live", "replay", "test")
FIX = "Run: python -m parking init-config"


class ConfigError(Exception):
    """A setting is missing or wrong. The message says what to do."""


@dataclass(frozen=True)
class Config:
    mode: str
    data_dir: Path
    host: str
    port: int
    allowed_hosts: tuple[str, ...]
    public_base_url: str
    secret_key: str = field(repr=False)
    operator_passphrase_hash: str = field(repr=False)
    device_keys: dict[str, str] = field(default_factory=dict, repr=False)

    @property
    def mode_dir(self) -> Path:
        return self.data_dir / self.mode

    @property
    def db_path(self) -> Path:
        return self.mode_dir / "parking.db"


def _table(raw: dict, name: str) -> dict:
    value = raw.get(name, {})
    if not isinstance(value, dict):
        raise ConfigError(f"[{name}] must be a section in the settings file.")
    return value


def load_config(path: Path) -> Config:
    path = Path(path)
    if not path.is_file():
        raise ConfigError(f"Settings file not found: {path.name}. {FIX}")
    try:
        raw = tomllib.loads(path.read_text(encoding="utf-8"))
    except (tomllib.TOMLDecodeError, UnicodeDecodeError) as exc:
        raise ConfigError(f"{path.name} is not valid TOML: {exc}") from exc

    server, security = _table(raw, "server"), _table(raw, "security")

    mode = raw.get("mode")
    if mode not in MODES:
        raise ConfigError(f"'mode' must be one of {', '.join(MODES)}.")

    port = server.get("port", 8000)
    if type(port) is not int or not 1 <= port <= 65535:
        raise ConfigError("'server.port' must be a whole number from 1 to 65535.")

    host = server.get("host", "127.0.0.1")
    if not isinstance(host, str) or not host:
        raise ConfigError("'server.host' must be an address such as 127.0.0.1.")

    hosts = server.get("allowed_hosts", [])
    if not isinstance(hosts, list) or not hosts or not all(isinstance(h, str) and h for h in hosts):
        raise ConfigError("'server.allowed_hosts' must list at least one host name.")
    if any("*" in h for h in hosts):
        raise ConfigError("'server.allowed_hosts' must not contain wildcards.")

    base = server.get("public_base_url", "")
    if not isinstance(base, str):
        raise ConfigError("'server.public_base_url' must be text.")
    if base:
        parts = urlsplit(base)
        if (
            parts.scheme not in ("http", "https")
            or not parts.hostname
            or parts.path not in ("", "/")
        ):
            raise ConfigError("'server.public_base_url' must look like http://192.168.1.20:8000")
        if parts.hostname not in hosts:
            raise ConfigError("The host in 'public_base_url' must also be in 'allowed_hosts'.")

    secret = security.get("secret_key", "")
    if not isinstance(secret, str) or len(secret) < 32:
        raise ConfigError(f"'security.secret_key' is missing or too short. {FIX}")
    phrase = security.get("operator_passphrase_hash", "")
    if not isinstance(phrase, str) or not phrase.startswith("scrypt:"):
        raise ConfigError(f"'security.operator_passphrase_hash' is missing. {FIX}")

    devices = _table(raw, "devices")
    for name, key in devices.items():
        if not isinstance(key, str) or len(key) < 32:
            raise ConfigError(f"The key for device '{name}' must have at least 32 characters.")

    data_dir = raw.get("data_dir", "data")
    if not isinstance(data_dir, str) or not data_dir:
        raise ConfigError("'data_dir' must be a folder name.")
    folder = Path(data_dir)
    if not folder.is_absolute():
        folder = path.resolve().parent / folder

    return Config(
        mode=mode,
        data_dir=folder,
        host=host,
        port=port,
        allowed_hosts=tuple(h.lower() for h in hosts),
        public_base_url=base.rstrip("/"),
        secret_key=secret,
        operator_passphrase_hash=phrase,
        device_keys=dict(devices),
    )


def address(path: Path) -> int:
    """Prints where the service will answer, or what is wrong. Used by scripts/start.ps1."""
    try:
        config = load_config(path)
    except ConfigError as error:
        print(error)
        return 1
    print(f"http://{config.host}:{config.port}")
    return 0
