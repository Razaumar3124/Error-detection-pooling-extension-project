# shapler_wrapper/snapshot/snapshot.py

from pathlib import Path
from typing import Dict, Any
from ..utils import sha256_text, read_file_safe, git_blob_hash
from ..logger import get_logger
import re

log = get_logger(__name__)

def strip_comments(content: str) -> str:
    """
    Remove both single-line // comments and multiline /* ... */ comments.
    Clean file content is used for hashing & comparison to avoid noisy diffs.
    """
    content = re.sub(r"//.*?$", "", content, flags=re.MULTILINE)
    content = re.sub(r"/\*.*?\*/", "", content, flags=re.DOTALL)
    return content

def extract_line(content: str, line_no: int) -> str:
    """
    Extracts a specific line number from raw content.
    Returns empty string for invalid or missing lines.
    """
    lines = content.splitlines()
    if 1 <= line_no <= len(lines):
        return lines[line_no - 1].rstrip()
    return ""

def save_snapshot(file_path: str, tag: str, error_line: int = None) -> Dict[str, Any]:
    """
    Creates a snapshot of a file either BEFORE or AFTER fixing an error.

    tag = "before"  -> include error_code
    tag = "after"   -> include fixed_code
    """
    src = Path(file_path)

    raw = read_file_safe(src)
    clean = strip_comments(raw)

    sha = sha256_text(clean)
    git_hash = git_blob_hash(src)

    if tag == "before":
        error_code = extract_line(raw, error_line) if error_line else None
        fixed_code = None
        error_line_out = error_line
    else:
        error_code = None
        fixed_code = extract_line(raw, error_line) if error_line else None
        error_line_out = None

    return {
        "path": str(src),
        "sha256_clean": sha,
        "git_hash": git_hash,
        "error_line": error_line_out,
        "error_code": error_code,
        "fixed_code": fixed_code,
        "content": clean
    }
