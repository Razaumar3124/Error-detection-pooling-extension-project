# shapler_wrapper/watcher/paths.py
from pathlib import Path

def problems_report_path(project_root: str):
    """
    Returns the Path to build/reports/problems/problems-report.html
    """
    p = Path(project_root)
    return p / "build" / "reports" / "problems" / "problems-report.html"
