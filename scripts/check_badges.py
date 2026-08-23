#!/usr/bin/env python3
"""scripts/check_badges.py — the README's numbers must match the repo.

A badge that says "watchers 7" is a factual claim. Add an eighth watcher and
forget the badge, and the README starts lying — quietly, and in the first thing
anyone reads. This turns those claims into assertions that CI enforces.

    python scripts/check_badges.py

Exit 0 if every claim holds, 1 with a diff if any drifted.
"""

from __future__ import annotations

import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
README = ROOT / "README.md"


def collected_test_count() -> int:
    out = subprocess.run(
        [sys.executable, "-m", "pytest", "--collect-only", "-q"],
        cwd=ROOT, capture_output=True, text=True,
    ).stdout
    return sum(int(m.group(1)) for line in out.splitlines()
               if (m := re.search(r": (\d+)$", line.strip())))


def badge_value(text: str, label: str) -> int | None:
    """Pull N out of .../badge/<label>-N-<colour> or <label>-N%20<word>-<colour>."""
    m = re.search(rf"img\.shields\.io/badge/{label}-(\d+)", text)
    return int(m.group(1)) if m else None


CLAIMS = [
    ("MCP_servers", lambda: len([d for d in (ROOT / "mcp_servers").iterdir() if d.is_dir()]),
     "mcp_servers/*/"),
    ("watchers", lambda: len([f for f in (ROOT / "watchers").glob("*.py")
                              if f.stem != "base_watcher"]),
     "watchers/*.py excluding base_watcher"),
    ("agent_skills", lambda: len(list((ROOT / "skills").glob("*.md"))), "skills/*.md"),
    ("tests", collected_test_count, "pytest --collect-only"),
]


def main() -> int:
    text = README.read_text(encoding="utf-8")
    failures = []

    print("README badge claims vs. repository")
    print("-" * 56)
    for label, counter, source in CLAIMS:
        claimed = badge_value(text, label)
        actual = counter()
        if claimed is None:
            failures.append(f"{label}: no badge found in README.md")
            print(f"  MISSING  {label:<14} (expected a badge; actual {actual})")
            continue
        ok = claimed == actual
        if not ok:
            failures.append(
                f"{label}: README says {claimed}, {source} says {actual}")
        print(f"  {'ok ' if ok else 'DRIFT'}    {label:<14} claimed={claimed:<4} actual={actual:<4} ({source})")

    print("-" * 56)
    if failures:
        print("\nBadge drift detected:")
        for f in failures:
            print("  -", f)
        print("\nUpdate the badge in README.md, or the code, so they agree.")
        return 1

    print("All badge claims match the repository.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
