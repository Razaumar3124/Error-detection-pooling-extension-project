# shapler_wrapper/watcher/html_parser.py
"""
Robust HTML parser for Gradle's problems-report.html.

This parser:
 - parses common table-based reports where location/message are in <td class="...">
 - parses div/span based blocks (fallback)
 - when DOM extraction fails, falls back to regex over stripped text
 - uses functions from shapler_wrapper.parser.parser to resolve paths, classify errors,
   and extract code lines where possible.

No external dependencies.
"""

from html.parser import HTMLParser
import re
from pathlib import Path
from typing import Dict, Any, List, Optional

from ..logger import get_logger
from ..parser.parser import (
    classify_error,
    extract_code_line,   # returns line content given a full path and line
    resolve_path
)

log = get_logger(__name__)

# Fallback regex to find "path:line" style occurrences inside text nodes
PATH_LINE_RE = re.compile(r"(?P<path>[\w\\/:.\- ]+?\.(java|kt|scala))\s*[:#]\s*(?P<line>\d+)", re.IGNORECASE)


class ProblemsHTMLParser(HTMLParser):
    """
    Minimal DOM walker to extract rows of problems from the HTML.
    We collect cell values per row when tables are present. We also try to capture
    blocks like <div class="problem"> with nested spans.
    """
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.stack: List[str] = []
        self.current_attrs: Dict[str, str] = {}
        self.rows: List[List[Dict[str, str]]] = []      # list of rows; each row is list of cell dicts
        self._current_row_cells: List[Dict[str, str]] = []
        self._current_cell: Optional[Dict[str, str]] = None
        self._collect_text: List[str] = []

    def handle_starttag(self, tag, attrs):
        self.stack.append(tag)
        attrd = {k: v for k, v in attrs}
        self.current_attrs = attrd

        if tag in ("tr", "li", "div"):
            # start of a potential row/block
            if tag == "tr":
                self._current_row_cells = []
        if tag in ("td", "th", "span", "div", "li"):
            # begin a cell - store its class and role if present
            cls = attrd.get("class", "")
            role = attrd.get("role", "")
            self._current_cell = {"tag": tag, "class": cls, "role": role, "text": ""}
            self._collect_text = []

    def handle_endtag(self, tag):
        if not self.stack:
            return
        popped = self.stack.pop()

        if tag in ("td", "th", "span", "div", "li"):
            if self._current_cell is not None:
                text = "".join(self._collect_text).strip()
                self._current_cell["text"] = text
                # append to current row cells if inside a tr; else stash as loose row
                if self._current_row_cells is not None:
                    self._current_row_cells.append(self._current_cell)
                else:
                    # treat as a single-cell row
                    self.rows.append([self._current_cell])
                self._current_cell = None
                self._collect_text = []

        if tag == "tr":
            # finish row
            if self._current_row_cells:
                self.rows.append(self._current_row_cells)
            self._current_row_cells = []

    def handle_data(self, data):
        if self._current_cell is not None:
            self._collect_text.append(data)


def _parse_rows_to_errors(rows: List[List[Dict[str, str]]], project_root: str) -> List[Dict[str, Any]]:
    """
    Convert parsed rows/cells into error dicts.
    We look for cells whose class contains 'location' or 'file' or 'path' for location,
    and cells whose class contains 'message' or 'details' for message.
    If class names aren't present, we try to find path:line in any cell text.
    """
    errors = []

    for row in rows:
        loc_text = ""
        msg_text = ""
        severity = ""
        # first, attempt to find location and message by class
        for cell in row:
            cls = (cell.get("class") or "").lower()
            txt = (cell.get("text") or "").strip()
            if "location" in cls or "file" in cls or "path" in cls:
                loc_text = txt
            elif "message" in cls or "details" in cls or "description" in cls:
                msg_text = txt
            elif "severity" in cls:
                severity = txt
        # If we didn't find loc_text, search each cell's text for path:line
        if not loc_text:
            for cell in row:
                m = PATH_LINE_RE.search(cell.get("text", ""))
                if m:
                    loc_text = f"{m.group('path')}:{m.group('line')}"
                    break

        # If message empty, try concatenating non-location cells
        if not msg_text:
            pieces = []
            for cell in row:
                txt = (cell.get("text") or "").strip()
                # skip if it matches loc_text exactly
                if loc_text and txt == loc_text:
                    continue
                pieces.append(txt)
            msg_text = " ".join(pieces).strip()

        if not loc_text and not msg_text:
            # skip empty row
            continue

        # attempt to split loc_text into path and line
        file_path = None
        line_no = None
        if loc_text:
            # common formats: path:line or path (line) or path#L12
            m = re.search(r"(?P<path>[\w\\/:.\- ]+?\.(java|kt|scala))\s*[:#(]\s*(?P<line>\d+)", loc_text)
            if m:
                raw_path = m.group("path").strip()
                ln = int(m.group("line"))
                # try to resolve via project layout; resolve_path returns str or None
                resolved = resolve_path(raw_path, project_root)
                if not resolved:
                    # if raw_path is already absolute, try that
                    rp = Path(raw_path)
                    if rp.exists():
                        resolved = str(rp.resolve())
                file_path = resolved or None
                line_no = ln

        # If we have a message but no path, attempt to find path:line in message text
        if not file_path:
            m = PATH_LINE_RE.search(msg_text)
            if m:
                raw_path = m.group("path").strip()
                ln = int(m.group("line"))
                resolved = resolve_path(raw_path, project_root)
                if not resolved:
                    rp = Path(raw_path)
                    if rp.exists():
                        resolved = str(rp.resolve())
                file_path = resolved or None
                line_no = ln

        # Build error dict only for project files (we only track project files)
        if file_path:
            error_type = classify_error(msg_text)
            code_line = None
            try:
                # attempt to extract exact code line if possible
                if line_no:
                    code_line = extract_code_line(file_path, line_no)
            except Exception:
                code_line = None

            errors.append({
                "path": file_path,
                "line": line_no or 0,
                "error_type": error_type,
                "error_message": msg_text,
                "error_code": code_line
            })
        else:
            # no path resolvable; skip or optionally log
            log.debug("Skipped non-project row (no resolvable path): %s", msg_text[:200])

    return errors


def _strip_html_to_text(html: str) -> str:
    """
    Fallback: remove tags and collapse whitespace
    """
    text = re.sub(r"<[^>]+>", " ", html)
    text = re.sub(r"\s+", " ", text)
    return text.strip()


def parse_problems_report(path: str, project_root: str) -> Dict[str, Any]:
    """
    Parse the problems-report.html and return a dict with keys:
      - primary_errors: list of {path, line, error_type, error_message, error_code}
      - related_files: list (currently empty; kept for compatibility)
    """
    p = Path(path)
    if not p.exists():
        return {"primary_errors": [], "related_files": []}

    raw = p.read_text(encoding="utf-8", errors="replace")

    # Try DOM-based parsing first
    parser = ProblemsHTMLParser()
    try:
        parser.feed(raw)
        rows = parser.rows
        parsed_errors = _parse_rows_to_errors(rows, project_root)
        if parsed_errors:
            return {"primary_errors": parsed_errors, "related_files": []}
    except Exception:
        log.exception("DOM parsing failed for problems-report.html")

    # Fallback: try to find path:line occurrences in stripped text and build simple entries
    text = _strip_html_to_text(raw)
    errors = []
    for m in PATH_LINE_RE.finditer(text):
        raw_path = m.group("path").strip()
        ln = int(m.group("line"))
        resolved = resolve_path(raw_path, project_root)
        if not resolved:
            rp = Path(raw_path)
            if rp.exists():
                resolved = str(rp.resolve())
        if not resolved:
            continue
        # find surrounding message (heuristic)
        # take up to 120 chars after the match in the stripped text
        start = m.end()
        snippet = text[start:start+240].strip()
        error_type = classify_error(snippet)
        code_line = None
        try:
            code_line = extract_code_line(resolved, ln)
        except Exception:
            code_line = None
        errors.append({
            "path": resolved,
            "line": ln,
            "error_type": error_type,
            "error_message": snippet,
            "error_code": code_line
        })

    return {"primary_errors": errors, "related_files": []}
