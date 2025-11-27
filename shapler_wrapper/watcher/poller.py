# shapler_wrapper/watcher/poller.py
import time
import threading
import signal
from pathlib import Path
from ..logger import get_logger
from .paths import problems_report_path
from .html_parser import parse_problems_report
from .lifecycle import process
from ..config import POLL_INTERVAL

log = get_logger(__name__)

class Poller:
    def __init__(self, project_root: str, poll_interval: float = POLL_INTERVAL):
        self.project_root = project_root
        self.poll_interval = poll_interval
        self._running = False
        self._thread = None
        self._last_mtime = None
        self._report_path = problems_report_path(project_root)

    def start(self):
        self._running = True
        log.info("Starting poller for %s (report: %s) interval=%.2fs", self.project_root, self._report_path, self.poll_interval)
        self._thread = threading.Thread(target=self._run_loop, daemon=True)
        self._thread.start()

        # wait until thread finishes (or ctrl-c)
        try:
            while self._running:
                time.sleep(0.2)
        except KeyboardInterrupt:
            self.stop()

    def stop(self):
        self._running = False
        log.info("Stopping poller...")
        if self._thread:
            self._thread.join(timeout=2.0)

    def _file_mtime(self, path: Path):
        try:
            return path.stat().st_mtime
        except Exception:
            return None

    def _run_loop(self):
        while self._running:
            try:
                mtime = self._file_mtime(self._report_path)
                if mtime and mtime != self._last_mtime:
                    log.debug("Detected change in problems report (mtime %s -> %s)", self._last_mtime, mtime)
                    self._last_mtime = mtime
                    parsed = parse_problems_report(str(self._report_path), project_root=self.project_root)
                    stats = process(parsed, project_root=self.project_root)
                    log.info("Lifecycle processed: new=%s disappeared=%s persistent=%s", stats["new"], stats["disappeared"], stats["persistent"])
                time.sleep(self.poll_interval)
            except Exception:
                log.exception("Error in poller loop")
                time.sleep(self.poll_interval)
