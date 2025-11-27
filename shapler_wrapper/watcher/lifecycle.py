# shapler_wrapper/watcher/lifecycle.py
from typing import Dict, Any, List
from .error_pool import ErrorPool, make_error_key
from ..logger import get_logger
from ..snapshot.snapshot import save_snapshot
from ..diff.diff_generator import generate_diff
from .backend import send_payload

log = get_logger(__name__)

def build_error_key(err: Dict[str, Any]) -> str:
    return make_error_key(err["path"], err["line"])

def process(parsed_errors: Dict[str, Any], project_root: str):
    """
    parsed_errors: result of html_parser.parse_problems_report(...)
    """
    pool = ErrorPool()
    current = {}

    # combine primary + related
    for e in parsed_errors.get("primary_errors", []) + parsed_errors.get("related_files", []):
        current_key = build_error_key(e)
        current[current_key] = e

    existing = pool.list()

    # 1) Find disappeared (in pool but not in current)
    disappeared = [k for k in existing.keys() if k not in current]

    # 2) Find new (in current but not in pool)
    new_keys = [k for k in current.keys() if k not in existing]

    # 3) Find persistent (in both)
    persistent = [k for k in current.keys() if k in existing]

    # Handle new errors -> take BEFORE snapshot and add to pool
    for k in new_keys:
        e = current[k]
        try:
            before = save_snapshot(e["path"], "before", e["line"])
        except Exception:
            log.exception("Failed saving before snapshot for %s", e.get("path"))
            before = None

        entry = {
            "key": k,
            "path": e["path"],
            "line": e["line"],
            "error_type": e.get("error_type"),
            "error_message": e.get("error_message"),
            "first_seen": e.get("first_seen") or None,
            "before": before,
            "state": "open"
        }
        pool.add(k, entry)
        log.info("New error recorded: %s at %s:%s", e.get("error_type"), e.get("path"), e.get("line"))

    # Handle disappeared -> finalize
    for k in disappeared:
        entry = pool.get(k)
        if not entry:
            continue

        path = entry["path"]
        line = entry["line"]

        try:
            after = save_snapshot(path, "after", line)
            diff_text = generate_diff(
                before_content=entry["before"]["content"] if entry.get("before") else "",
                after_content=after["content"] if after else "",
                file_path=path
            )
        except Exception:
            log.exception("Failed finalize for %s", path)
            after = None
            diff_text = ""

        payload = {
            "key": k,
            "path": path,
            "line": line,
            "error_type": entry.get("error_type"),
            "error_message": entry.get("error_message"),
            "before": entry.get("before"),
            "after": after,
            "diff": {"unified": diff_text}
        }

        ok = send_payload(payload)
        if ok:
            pool.remove(k)
            log.info("Finalized and removed error: %s", k)
        else:
            # If backend fails, keep it in pool (optionally mark retry count)
            log.error("Failed to send payload for %s — keeping in pool for retry", k)
            
    log.debug("Current keys: %s", list(current.keys()))
    log.debug("Pool keys: %s", list(existing.keys()))   

    # Persistent: nothing to do, keep entries as-is
    return {
        "new": len(new_keys),
        "disappeared": len(disappeared),
        "persistent": len(persistent)
    }
