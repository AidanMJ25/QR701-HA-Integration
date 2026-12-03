"""Enforce Home Assistant's per-module coverage threshold."""

import json
import sys
from pathlib import Path

report = json.loads(Path(sys.argv[1]).read_text())
failed = []
for name, data in report["files"].items():
    summary = data["summary"]
    covered = summary["covered_lines"]
    total = summary["num_statements"]
    if total and covered / total <= 0.95:
        failed.append(f"{name}: {covered}/{total}")
if failed:
    print("Modules at or below 95% coverage:\n" + "\n".join(failed))
    raise SystemExit(1)
print("Every measured module exceeds 95% line coverage.")
