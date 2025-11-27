# shapler_wrapper/watcher/backend.py
import json
from pathlib import Path
from typing import Dict, Any
from ..config import BACKEND_URL, SNAPSHOT_DIR, POLL_TIMEOUT
from ..logger import get_logger
import urllib.request
import urllib.error

log = get_logger(__name__)

BACKLOG_FILE = SNAPSHOT_DIR / "backlog.json"

def send_payload(payload: Dict[str, Any]) -> bool:
    """
    Send to BACKEND_URL if set; otherwise append to backlog file.
    Returns True on success (or write).
    """
    if BACKEND_URL:
        try:
            data = json.dumps(payload).encode("utf-8")
            req = urllib.request.Request(BACKEND_URL, data=data, headers={"Content-Type": "application/json"})
            with urllib.request.urlopen(req, timeout=POLL_TIMEOUT) as resp:
                status = resp.status
                log.info("Backend responded: %s", status)
                return 200 <= status < 300
        except urllib.error.HTTPError as e:
            log.error("Backend HTTP error: %s", e)
            return False
        except Exception as e:
            log.exception("Failed sending to backend: %s", e)
            return False
    else:
        # Append to backlog file atomically
        try:
            existing = []
            if BACKLOG_FILE.exists():
                existing = json.loads(BACKLOG_FILE.read_text(encoding="utf-8"))
            existing.append(payload)
            BACKLOG_FILE.write_text(json.dumps(existing, indent=2), encoding="utf-8")
            log.info("Wrote payload to backlog: %s", BACKLOG_FILE)
            return True
        except Exception:
            log.exception("Failed writing payload to backlog")
            return False
