#!/usr/bin/env python3
"""Mirror moomoo connector auth transitions into state/link.json.

The desktop app tears the whole moomoo server down when the gateway answers 409
`connection_authorization_required`, so a drop is only visible in the app log. This watcher tails that log and
writes the state the dashboard reads, so a drop or a recovery shows up within a second.

  nohup .venv/bin/python scripts/link_watch.py >> state/link_watch.log 2>&1 &
"""
from __future__ import annotations

import glob
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from ballast import live                                   # noqa: E402

LOGS = Path.home() / "Library/Application Support/com.qoder.app.stable/logs"
PATTERN = str(LOGS / "*/mcp/cd48a8f9-*.log")               # the moomoo connector's own log


def newest() -> str | None:
    files = glob.glob(PATTERN)
    return max(files, key=lambda p: Path(p).stat().st_mtime) if files else None


def main() -> int:
    path, fh = newest(), None
    if path:
        fh = open(path, errors="replace")
        fh.seek(0, 2)
    while True:
        if fh is None:
            time.sleep(5)
            path = newest()
            if path:
                fh = open(path, errors="replace")
                fh.seek(0, 2)
            continue
        line = fh.readline()
        if not line:
            time.sleep(0.5)
            if newest() != path:                          # the app started a new log
                fh.close()
                fh = None
            continue
        if '"status":"needs-auth"' in line:
            live.link_check(False, tool="connector",
                            error="gateway 409 connection_authorization_required",
                            note="auto-detected in the connector log")
        elif '"status":"ready"' in line:
            live.link_check(True, tool="connector", note="connector ready (no trade call yet)")


if __name__ == "__main__":
    raise SystemExit(main())
