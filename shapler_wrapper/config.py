# shapler_wrapper/config.py
from pathlib import Path

ROOT = Path.cwd()
TMP = ROOT / "tmp"
SNAPSHOT_DIR = TMP / "snapshots"
DIFF_DIR = TMP / "diffs"
LOG_DIR = ROOT / "logs"

# Poller defaults
POLL_INTERVAL = 1.0   # seconds
POLL_TIMEOUT = 300    # seconds for backend requests if used

# Backend (optional). If empty, payloads are written to SNAPSHOT_DIR/backlog.json
BACKEND_URL = ""  # set via CLI or runtime config

# Ensure dirs exist
for p in (SNAPSHOT_DIR, DIFF_DIR, LOG_DIR):
    p.mkdir(parents=True, exist_ok=True)
