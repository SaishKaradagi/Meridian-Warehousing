"""Stops a pull request that contains a credential, an email address, a workspace address or a private file.

Usage: python scripts/check_repository.py
"""
import re
import subprocess
import sys
from pathlib import Path

FORBIDDEN_TEXT = {
    "Databricks token": r"\b(dapi|dkea|dose)[0-9a-f]{32}",
    "GitHub token": r"\b(gh[pousr]_\w{36}|github_pat_\w{20,})",
    "AWS access key": r"\b(AKIA|ASIA)[0-9A-Z]{16}\b",
    "private key": r"-----BEGIN [A-Z ]*PRIVATE KEY",
    "signed token": r"\beyJ[\w-]{10,}\.eyJ[\w-]{10,}\.",
    "workspace address": r"\b(dbc-[0-9a-f]{8}-[0-9a-f]{4}|adb-\d{10,}\.\d+)\b",
    "warehouse path": r"/sql/1\.0/warehouses/[0-9a-f]{16}",
    "email address": r"\b[\w.+-]+@[\w-]+\.(com|org|net|in|io|edu)\b",
}
FORBIDDEN_FILES = r"(^|/)(project-context/|\.databrickscfg|\.env)|\.(dbc|pbix|pbit|pem|key|token)$"


def tracked_files():
    output = subprocess.run(["git", "ls-files", "-z"], capture_output=True, text=True, check=True).stdout
    return [name for name in output.split("\0") if name]


def problems_in(name, text):
    """Name the kind of problem and its line, never the value: the log of a public repository is public."""
    return [
        f"{name}:{number}: {kind}"
        for number, line in enumerate(text.splitlines(), start=1)
        for kind, pattern in FORBIDDEN_TEXT.items()
        if re.search(pattern, line)
    ]


def main():
    files = tracked_files()
    problems = [f"{name}: private file" for name in files if re.search(FORBIDDEN_FILES, name)]
    for name in files:
        if Path(name).is_file():
            problems += problems_in(name, Path(name).read_bytes().decode("utf-8", errors="ignore"))
    if problems:
        sys.exit("\n".join(problems))
    print(f"{len(files)} files checked, nothing forbidden found")


if __name__ == "__main__":
    main()
