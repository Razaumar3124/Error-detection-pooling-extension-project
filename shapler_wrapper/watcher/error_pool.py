# shapler_wrapper/watcher/error_pool.py
import json
from pathlib import Path
from typing import Dict, Any, Optional
from ..config import SNAPSHOT_DIR
from ..logger import get_logger
from ..utils import atomic_write_json, sha256_text

log = get_logger(__name__)

POOL_FILE = SNAPSHOT_DIR / "temp_errors.json"

def _load_raw() -> Dict[str, Any]:
    if not POOL_FILE.exists():
        return {"errors": {}}
    try:
        return json.loads(POOL_FILE.read_text(encoding="utf-8"))
    except Exception:
        log.exception("Failed reading temp_errors.json, recreating")
        return {"errors": {}}

def _write_raw(obj: Dict[str, Any]):
    atomic_write_json(POOL_FILE, obj)

def make_error_key(path: str, line: int) -> str:
    """
    Stable key based ONLY on file path + line number.
    Error message/type may change, but path+line stays stable.
    """
    raw = f"{path}:{line}"
    return sha256_text(raw)

class ErrorPool:
    def __init__(self):
        self._data = _load_raw()

    def _persist(self):
        _write_raw(self._data)

    def list(self) -> Dict[str, Any]:
        return self._data.get("errors", {})

    def get(self, key: str) -> Optional[Dict[str, Any]]:
        return self._data.get("errors", {}).get(key)

    def add(self, key: str, entry: Dict[str, Any]):
        self._data.setdefault("errors", {})[key] = entry
        self._persist()
        log.debug("Added error to pool: %s", key)

    def remove(self, key: str):
        if key in self._data.get("errors", {}):
            del self._data["errors"][key]
            self._persist()
            log.debug("Removed error from pool: %s", key)

    def update(self, key: str, patch: Dict[str, Any]):
        obj = self.get(key) or {}
        obj.update(patch)
        self._data.setdefault("errors", {})[key] = obj
        self._persist()
        log.debug("Updated error in pool: %s", key)
