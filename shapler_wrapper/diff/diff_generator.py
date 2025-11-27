# shapler_wrapper/diff_generator.py

import difflib

def generate_diff(before_content: str, after_content: str, file_path: str) -> str:
    """
    Generate a unified diff between before and after file contents.

    before_content : cleaned content of file before fix
    after_content  : cleaned content of file after fix
    file_path      : original file location (used as diff header)
    """

    # Normalize input to avoid false positives from missing \n
    before_content = (before_content or "").rstrip("\n") + "\n"
    after_content = (after_content or "").rstrip("\n") + "\n"

    before_lines = before_content.splitlines(keepends=True)
    after_lines = after_content.splitlines(keepends=True)

    diff = difflib.unified_diff(
        before_lines,
        after_lines,
        fromfile=f"{file_path} (before)",
        tofile=f"{file_path} (after)",
        n=3
    )

    return "".join(diff)
