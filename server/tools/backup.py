"""Copy the database to a dated backup file (safe while the server is running).

    python tools/backup.py            -> data/backups/den_central-2026-10-25T091400Z.db
Keeps the newest 30 backups.
"""

import os
import sqlite3
import sys
from datetime import datetime, timezone
from pathlib import Path

SERVER = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(SERVER))

import config  # noqa: E402

KEEP = 30

if __name__ == "__main__":
    config.load_env_file(SERVER / ".env")
    src = Path(os.environ.get("DEN_DB_PATH") or SERVER / "data" / "den_central.db")
    if not src.is_file():
        sys.exit(f"No database at {src}.")
    out_dir = src.parent / "backups"
    out_dir.mkdir(parents=True, exist_ok=True)
    dest = out_dir / f"den_central-{datetime.now(timezone.utc).strftime('%Y-%m-%dT%H%M%SZ')}.db"
    with sqlite3.connect(str(src)) as a, sqlite3.connect(str(dest)) as b:
        a.backup(b)
    for old in sorted(out_dir.glob("den_central-*.db"))[:-KEEP]:
        old.unlink()
    print(f"Backed up to {dest}")
