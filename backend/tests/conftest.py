"""Ensure backend pytest collection uses an isolated SQLite DB rather than live Postgres from .env."""
import os
import tempfile
from pathlib import Path

os.environ.setdefault(
    "VOLTROUTE_DB_PATH",
    str(Path(tempfile.gettempdir()) / "voltroute_pytest_import.db"),
)
