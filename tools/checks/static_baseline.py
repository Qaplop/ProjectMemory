#!/usr/bin/env python3
"""Ratchet gate for linters and type checkers: only NEW findings fail.

Existing findings are frozen as counts per (tool, file, rule) in static_baseline.json next to this
file. Counts, not line numbers, so edits that shift lines don't trip it.

    python tools/checks/static_baseline.py            # check (CI and before committing)
    python tools/checks/static_baseline.py --update   # rewrite the baseline to the current counts
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
from collections import Counter
from pathlib import Path
from typing import Any, Callable, Dict, Iterable, List, Optional, Tuple

ROOT = Path(__file__).resolve().parents[2]
BASELINE = Path(__file__).with_name("static_baseline.json")

# --------------------------------------------------------------------------- configure per project
# Names from PARSERS below, e.g. ["ruff", "pyright"]. Empty = check skipped.
# Another tool: add its JSON command and a parser yielding (file, rule) per finding.
TOOLS: List[str] = []
# ---------------------------------------------------------------------------

Finding = Tuple[str, str]
Key = Tuple[str, str, str]

PARSERS: Dict[str, Tuple[List[str], Callable[[Any], Iterable[Finding]]]] = {
    "ruff": (
        [sys.executable, "-m", "ruff", "check", ".", "--output-format", "json", "--no-cache"],
        lambda data: ((d["filename"], d.get("code") or "syntax") for d in data),
    ),
    "pyright": (
        # --pythonpath: resolve imports against this interpreter, so CI and DEV agree.
        [sys.executable, "-m", "pyright", "--outputjson", "--pythonpath", sys.executable],
        lambda data: ((d["file"], d.get("rule") or "error")
                      for d in data["generalDiagnostics"] if d.get("severity") == "error"),
    ),
}


def _rel(path: str) -> str:
    p = Path(path)
    try:
        p = p.resolve().relative_to(ROOT)
    except ValueError:
        pass
    return p.as_posix()


def collect() -> Counter[Key]:
    counts: Counter[Key] = Counter()
    for tool in TOOLS:
        cmd, parse = PARSERS[tool]
        proc = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True, encoding="utf-8")
        try:
            data = json.loads(proc.stdout)
        except json.JSONDecodeError:  # tool missing or crashed: never read that as "no findings"
            sys.stderr.write(f"No JSON from {tool}:\n{proc.stdout}\n{proc.stderr}\n")
            raise SystemExit(2)
        for file, rule in parse(data):
            counts[(tool, _rel(file), rule)] += 1
    return counts


def compare(current: Counter[Key], baseline: Counter[Key]) -> Tuple[Dict[Key, int], Dict[Key, int]]:
    """Return (new, fixed) finding counts relative to the baseline."""
    return dict(current - baseline), dict(baseline - current)


def load_baseline() -> Counter[Key]:
    if not BASELINE.exists():
        return Counter()
    data = json.loads(BASELINE.read_text(encoding="utf-8"))
    return Counter({(tool, f, r): n for tool, files in data.items()
                    for f, rules in files.items() for r, n in rules.items()})


def save_baseline(counts: Counter[Key]) -> None:
    data: Dict[str, Dict[str, Dict[str, int]]] = {}
    for (tool, f, r), n in sorted(counts.items()):
        data.setdefault(tool, {}).setdefault(f, {})[r] = n
    BASELINE.write_text(json.dumps(data, indent=1, sort_keys=True) + "\n", encoding="utf-8")


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--update", action="store_true", help="rewrite the baseline to the current counts")
    args = ap.parse_args(argv)

    if not TOOLS:
        print("static_baseline: skipped (no TOOLS configured)")
        return 0
    current = collect()
    if args.update:
        save_baseline(current)
        print(f"Baseline written: {sum(current.values())} findings.")
        return 0

    new, fixed = compare(current, load_baseline())
    for label, group, sign in (("fixed", fixed, "-"), ("NEW", new, "+")):
        for (tool, f, r), n in sorted(group.items()):
            print(f"{label:6}{tool:8} {f}  {r}  {sign}{n}")
    if new:
        print(f"\nFAIL: {sum(new.values())} new finding(s). Fix them; do not raise the baseline.")
        return 1
    print("OK: no new findings." + (" Some were fixed: run --update and commit." if fixed else ""))
    return 0


if __name__ == "__main__":
    sys.exit(main())
