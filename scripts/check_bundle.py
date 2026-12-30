"""Checks databricks.yml and resources/ against the schema of the installed CLI. Needs no login.

Usage: python scripts/check_bundle.py
"""
import json
import subprocess
import sys
from pathlib import Path

import yaml
from jsonschema import Draft202012Validator


def bundle_schema():
    output = subprocess.run(["databricks", "bundle", "schema"], capture_output=True, encoding="utf-8", check=True).stdout
    # Python regular expressions do not know \p{L} (any letter) and \p{N} (any digit)
    return json.loads(output.replace(r"\\p{L}", "a-zA-Z").replace(r"\\p{N}", "0-9"))


def read_bundle():
    """All bundle files. A target only overrides parts of a resource, so it is merged with the full one first."""
    files = {str(path): yaml.safe_load(path.read_text(encoding="utf-8")) for path in sorted(Path("resources").glob("*.yml"))}
    shared = {kind: items for content in files.values() for kind, items in content["resources"].items()}
    root = yaml.safe_load(Path("databricks.yml").read_text(encoding="utf-8"))
    for target in root["targets"].values():
        for kind, items in target.get("resources", {}).items():
            target["resources"][kind] = {name: {**shared[kind].get(name, {}), **parts} for name, parts in items.items()}
    return {"databricks.yml": root, **files}


def deepest(error):
    """The schema allows alternatives. The most precise message is the one furthest inside the file."""
    options = [deepest(inner) for inner in error.context]
    return max(options, key=lambda e: len(e.absolute_path)) if options else error


def main():
    validator = Draft202012Validator(bundle_schema())
    files = read_bundle()
    problems = []
    for name, content in files.items():
        for error in map(deepest, validator.iter_errors(content)):
            problems.append(f"{name}: {'.'.join(map(str, error.absolute_path))}: {error.message[:200]}")
    if problems:
        sys.exit("\n".join(problems))
    print(f"{len(files)} bundle files match the schema")


if __name__ == "__main__":
    main()
