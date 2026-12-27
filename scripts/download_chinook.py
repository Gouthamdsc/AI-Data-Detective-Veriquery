"""Download the official Chinook SQLite database into data/ (not committed to git).

Usage:  python scripts/download_chinook.py
Source: https://github.com/lerocha/chinook-database (MIT licence; fictional data)
"""
import hashlib
import sys
import urllib.request
from pathlib import Path

URL = ("https://github.com/lerocha/chinook-database/releases/download/"
       "v1.4.5/Chinook_Sqlite.sqlite")
DEST = Path(__file__).resolve().parents[1] / "data" / "chinook.sqlite"


def main() -> int:
    DEST.parent.mkdir(exist_ok=True)
    if DEST.exists():
        print(f"Already present: {DEST}")
    else:
        print(f"Downloading {URL}")
        urllib.request.urlretrieve(URL, DEST)
    digest = hashlib.sha256(DEST.read_bytes()).hexdigest()
    print(f"Saved {DEST} ({DEST.stat().st_size:,} bytes) sha256={digest[:16]}")
    print("Record this hash in PROGRESS.md so every member uses the same file.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
