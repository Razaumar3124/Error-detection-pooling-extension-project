# shapler_wrapper/cli.py
import argparse
from pathlib import Path
from .logger import get_logger
from .watcher.poller import Poller
from .config import POLL_INTERVAL, BACKEND_URL

log = get_logger(__name__)

def main():
    parser = argparse.ArgumentParser(prog="shapler-engine")
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_watch = sub.add_parser("watch", help="Start the polling watcher")
    p_watch.add_argument("--project", "-p", required=True, help="Path to project root")
    p_watch.add_argument("--interval", "-i", type=float, default=POLL_INTERVAL, help="Poll interval seconds")
    p_watch.add_argument("--backend", "-b", default="", help="Backend URL (optional)")
    p_watch.set_defaults(func=cmd_watch)

    args = parser.parse_args()
    return args.func(args)

def cmd_watch(args):
    project = Path(args.project).resolve()
    if not project.exists():
        log.error("Project path does not exist: %s", project)
        return 2

    # set backend if provided
    if args.backend:
        from . import config
        config.BACKEND_URL = args.backend
        log.info("Backend URL set to %s", config.BACKEND_URL)

    poller = Poller(project_root=str(project), poll_interval=args.interval)
    try:
        poller.start()
    except KeyboardInterrupt:
        log.info("Interrupted by user, shutting down...")
    finally:
        poller.stop()

if __name__ == "__main__":
    main()
