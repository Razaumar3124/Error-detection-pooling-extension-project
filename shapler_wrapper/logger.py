# shapler_wrapper/logger.py
import logging
import sys
from pathlib import Path
from .config import LOG_DIR

def get_logger(name: str = "shapler"):
    logger = logging.getLogger(name)
    logger.setLevel(logging.DEBUG)

    if not logger.handlers:
        # Console handler
        sh = logging.StreamHandler(sys.stdout)
        sh.setLevel(logging.DEBUG)
        formatter = logging.Formatter("[%(asctime)s] %(levelname)s %(name)s: %(message)s")
        sh.setFormatter(formatter)
        logger.addHandler(sh)

        # File handler
        LOG_DIR.mkdir(parents=True, exist_ok=True)
        fh_path = LOG_DIR / f"{name}.log"
        fh = logging.FileHandler(str(fh_path), encoding="utf-8")
        fh.setLevel(logging.DEBUG)
        fh.setFormatter(formatter)
        logger.addHandler(fh)

    return logger
