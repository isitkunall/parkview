"""Small helpers shared by all web pages."""

from __future__ import annotations

import sqlite3

from flask import g

from .config import Config
from .db import connect


class ApiError(Exception):
    def __init__(self, status: int, code: str, message: str, retry_s: int | None = None) -> None:
        super().__init__(code)
        self.status, self.code, self.message, self.retry_s = status, code, message, retry_s


def database() -> sqlite3.Connection:
    if "db" not in g:
        config: Config = g.config
        g.db = connect(config.db_path, config.mode)
    return g.db
