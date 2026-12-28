#!/usr/bin/env python3
"""Create a consistent SQLite backup using SQLite's online backup API."""
from __future__ import annotations

import argparse
import os
import sqlite3
from datetime import datetime, timezone
from pathlib import Path

from sqlalchemy.engine import make_url


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--database-url", default=os.getenv("PORCH_DATABASE_URL", "sqlite:///./porch.db"))
    parser.add_argument("--output-dir", default="backups")
    args = parser.parse_args()
    url = make_url(args.database_url)
    if not url.drivername.startswith("sqlite") or not url.database or url.database == ":memory:":
        parser.error("--database-url must point to a file-backed SQLite database")
    source = Path(url.database).expanduser().resolve()
    if not source.is_file():
        parser.error(f"SQLite database does not exist: {source}")
    output_dir = Path(args.output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    timestamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    destination = output_dir / f"porch-{timestamp}.sqlite3"
    with sqlite3.connect(source) as source_connection, sqlite3.connect(destination) as backup_connection:
        source_connection.backup(backup_connection)
    destination.chmod(0o600)
    print(destination)


if __name__ == "__main__":
    main()
