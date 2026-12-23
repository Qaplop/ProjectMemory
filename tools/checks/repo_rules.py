#!/usr/bin/env python3
"""Mechanical checks for AGENTS.md rules that would otherwise rely on someone remembering them.

Checks (run one alone with --only NAME):
  build       Rule 13: a change to shipped code must bump the build counter.
  comments    no comment block over MAX_COMMENT_BLOCK lines; a changed file may not gain
              comment lines carrying a YYYY-MM-DD date.
  infra       Rule 3: no real infrastructure names in tracked files. The patterns are NOT in the
              repo: one regex per line in tools/checks/infra_denylist.local.txt (gitignored), or
              in the INFRA_DENYLIST environment variable (CI secret).
  positional  Rule 9: positional data access needs "positional-ok: <reason>" on the line.
  changelog   no CRLF/LF mix; the first entry after the header is dated.
  playbook    AGENTS.md stays within its line budget.
  i18n-keys   all translation files have the reference file's keys.
  doc-links   every relative Markdown link in tracked .md files points at an existing file.

Scope of the diff-based checks (build, comment dates):
  --staged    index against HEAD (pre-commit hook)
  --base REF  REF..HEAD (CI)
  neither     working tree against HEAD

A check whose configuration is empty or whose file is missing is skipped. Exit code 1 on failure.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
from pathlib import Path
from typing import Callable, Dict, List, Optional, Set, Tuple

ROOT = Path(__file__).resolve().parents[2]

# --------------------------------------------------------------------------- configure per project
BUILD_FILE = ""                      # e.g. "src/version.py"; empty = no build check
BUILD_PATTERN = r"^BUILD = (\d+)"    # group 1 = the counter
SHIPPED_PATTERN = r"^src/"           # repo-relative paths whose change needs a build bump
COMMENT_PREFIXES: Dict[str, str] = {
    ".py": "#", ".ps1": "#", ".sh": "#", ".js": "//", ".ts": "//", ".go": "//", ".rs": "//",
    ".c": "//", ".h": "//", ".cpp": "//", ".hpp": "//", ".java": "//", ".cs": "//", ".sql": "--",
}
MAX_COMMENT_BLOCK = 20
POSITIONAL_PATTERN = ""              # e.g. r"\brow\[\d+\]"
POSITIONAL_SUFFIXES: Tuple[str, ...] = (".py",)
TRANSLATIONS_DIR = ""                # e.g. "translations" (flat or nested *.json)
TRANSLATIONS_REFERENCE = "en.json"
CHANGELOG = "changelog.txt"
PLAYBOOK = "AGENTS.md"
MAX_PLAYBOOK_LINES = 330
FROZEN_DOCS: Tuple[str, ...] = ("plans/implemented/", "docs/history/")
# ---------------------------------------------------------------------------

DENYLIST_FILE = Path(__file__).with_name("infra_denylist.local.txt")


def _git(*args: str) -> Optional[str]:
    """Return git's stdout, or None when the command fails (e.g. unknown ref or path)."""
    proc = subprocess.run(["git", *args], cwd=ROOT, capture_output=True, text=True,
                          encoding="utf-8", errors="replace")
    return proc.stdout if proc.returncode == 0 else None


def _paths(*args: str) -> List[str]:
    return [p for p in (_git(*args) or "").split("\0") if p]


def _tracked(*patterns: str) -> List[str]:
    return [p for p in _paths("ls-files", "-z", *patterns) if (ROOT / p).is_file()]


def _read(path: str) -> str:
    return (ROOT / path).read_text(encoding="utf-8-sig", errors="replace")


class Diff:
    """The changed files of the selected scope, with their old and new contents."""

    def __init__(self, staged: bool, base: Optional[str]) -> None:
        self.staged, self.base = staged, base
        self.old_ref = base or "HEAD"
        self.files: List[str] = []
        if base and (set(base) == {"0"} or _git("rev-parse", "--verify", f"{base}^{{commit}}") is None):
            # All-zero base = first push of a branch. Say so: a silent skip looks like a pass.
            print(f"notice: diff-based checks skipped, base {base} not found")
            return
        if base:
            spec = [f"{base}..HEAD"]
        elif staged:
            spec = ["--cached"]
        else:
            spec = ["HEAD"]
        self.files = _paths("diff", "--name-only", "-z", "--diff-filter=AMDR", *spec)

    def old(self, path: str) -> str:
        return _git("show", f"{self.old_ref}:{path}") or ""

    def new(self, path: str) -> str:
        if self.base:
            return _git("show", f"HEAD:{path}") or ""
        if self.staged:
            return _git("show", f":{path}") or ""
        return _read(path) if (ROOT / path).is_file() else ""


def check_build(diff: Diff) -> List[str]:
    if not BUILD_FILE:
        return []
    shipped = [p for p in diff.files if p != BUILD_FILE and re.search(SHIPPED_PATTERN, p)]
    if not shipped:
        return []
    old = re.search(BUILD_PATTERN, diff.old(BUILD_FILE), re.M)
    new = re.search(BUILD_PATTERN, diff.new(BUILD_FILE), re.M)
    if not new:
        return [f"build: no build counter matching BUILD_PATTERN in {BUILD_FILE}"]
    if old and int(new.group(1)) <= int(old.group(1)):
        return [f"build: shipped file(s) changed ({', '.join(shipped[:5])}) but the build is still "
                f"{new.group(1)}. Bump it in {BUILD_FILE} and name it in the changelog (Rule 13)."]
    return []


def _comment_lines(source: str, prefix: str) -> List[Tuple[int, str]]:
    """Return (line number, text) of full-line comments. Block comments are not recognised."""
    return [(n, line.strip()) for n, line in enumerate(source.splitlines(), 1)
            if line.strip().startswith(prefix) and not line.startswith("#!")]


def check_comments(diff: Diff) -> List[str]:
    hint = "history goes to the changelog, a plan or docs/history/ (AGENTS.md, Code quality)"
    out: List[str] = []
    for path in _tracked():
        prefix = COMMENT_PREFIXES.get(Path(path).suffix)
        if not prefix:
            continue
        run: List[int] = []
        for n, _ in _comment_lines(_read(path), prefix) + [(-1, "")]:
            if run and n != run[-1] + 1:
                if len(run) > MAX_COMMENT_BLOCK:
                    out.append(f"comments: {path}:{run[0]} comment block of {len(run)} lines "
                               f"(limit {MAX_COMMENT_BLOCK}): {hint}")
                run = []
            run.append(n)

    date = re.compile(r"\b20\d{2}-\d{2}-\d{2}\b")
    for path in diff.files:
        prefix = COMMENT_PREFIXES.get(Path(path).suffix)
        if not prefix:
            continue
        old = [t for _, t in _comment_lines(diff.old(path), prefix) if date.search(t)]
        new = [(n, t) for n, t in _comment_lines(diff.new(path), prefix) if date.search(t)]
        if len(new) > len(old):
            lines = ", ".join(str(n) for n, t in new if t not in old)
            out.append(f"comments: {path} gains dated comment line(s) (line {lines or '?'}): {hint}")
    return out


def _denylist() -> List[str]:
    raw = os.environ.get("INFRA_DENYLIST", "")
    if not raw and DENYLIST_FILE.exists():
        raw = DENYLIST_FILE.read_text(encoding="utf-8-sig")
    return [ln.strip() for ln in raw.splitlines() if ln.strip() and not ln.strip().startswith("#")]


def check_infra() -> List[str]:
    patterns = _denylist()
    if not patterns:
        print("infra: skipped (no tools/checks/infra_denylist.local.txt and no INFRA_DENYLIST)")
        return []
    args = ["grep", "-n", "-I", "-i", "-P"]
    for p in patterns:
        args += ["-e", p]
    proc = subprocess.run(["git", *args], cwd=ROOT, capture_output=True, text=True,
                          encoding="utf-8", errors="replace")
    if proc.returncode > 1:  # 1 = no match; anything higher means the check did not run
        return ["infra: git grep failed - is a denylist pattern invalid?"]
    # Only file:line, never the matched text: CI logs may be public.
    return [f"infra: real infrastructure detail at {':'.join(h.split(':', 2)[:2])} (Rule 3)"
            for h in proc.stdout.splitlines() if h]


def check_positional() -> List[str]:
    if not POSITIONAL_PATTERN:
        return []
    out: List[str] = []
    for path in _tracked():
        if not path.endswith(POSITIONAL_SUFFIXES) or path.startswith(("tests/", "tools/")):
            continue
        for n, line in enumerate(_read(path).splitlines(), 1):
            if re.search(POSITIONAL_PATTERN, line) and "positional-ok:" not in line:
                out.append(f"positional: {path}:{n} positional access without "
                           "'positional-ok: <reason>' (Rule 9)")
    return out


def check_changelog() -> List[str]:
    if not (ROOT / CHANGELOG).is_file():
        return []
    data = (ROOT / CHANGELOG).read_bytes()
    out: List[str] = []
    crlf = data.count(b"\r\n")
    if data.replace(b"\r\n", b"").count(b"\r") or (crlf and data.count(b"\n") > crlf):
        out.append(f"changelog: mixed line endings in {CHANGELOG}")
    lines = data.decode("utf-8-sig", errors="replace").splitlines()
    seps = [i for i, ln in enumerate(lines[:30]) if ln.strip() and set(ln.strip()) == {"="}]
    body = "\n".join(lines[seps[-1] + 1:] if seps else lines).lstrip("\n")
    if body and not re.match(r"\d{4}-\d{2}-\d{2} \(\d+\)", body):
        out.append("changelog: the first entry after the header must start with 'YYYY-MM-DD (N)'")
    return out


def check_playbook() -> List[str]:
    if not (ROOT / PLAYBOOK).is_file():
        return []
    n = len(_read(PLAYBOOK).splitlines())
    if n > MAX_PLAYBOOK_LINES:
        return [f"playbook: {PLAYBOOK} has {n} lines (limit {MAX_PLAYBOOK_LINES}): move how-tos and "
                "incident detail to docs/ and link them"]
    return []


def _flat_keys(data: object, prefix: str = "") -> Set[str]:
    out: Set[str] = set()
    if isinstance(data, dict):
        for k, v in data.items():
            key = f"{prefix}.{k}" if prefix else str(k)
            out |= _flat_keys(v, key) if isinstance(v, dict) else {key}
    return out


def check_i18n_keys() -> List[str]:
    if not TRANSLATIONS_DIR:
        return []
    sets = {f.name: _flat_keys(json.loads(f.read_text(encoding="utf-8-sig")))
            for f in sorted((ROOT / TRANSLATIONS_DIR).glob("*.json"))}
    if TRANSLATIONS_REFERENCE not in sets:
        return [f"i18n-keys: {TRANSLATIONS_DIR}/{TRANSLATIONS_REFERENCE} not found"]
    ref = sets[TRANSLATIONS_REFERENCE]
    out: List[str] = []
    for name, keys in sets.items():
        for label, diff in (("lacks", ref - keys), ("has extra", keys - ref)):
            if diff:
                out.append(f"i18n-keys: {name} {label} {len(diff)} key(s), e.g. {sorted(diff)[:3]}")
    return out


def check_doc_links() -> List[str]:
    link = re.compile(r"(?<!!)\[[^\]\n]*\]\(([^)\s]+)(?:\s+\"[^\"]*\")?\)")
    out: List[str] = []
    for path in _tracked("*.md"):
        if path.startswith(FROZEN_DOCS):
            continue
        in_fence = False
        for n, line in enumerate(_read(path).splitlines(), 1):
            if line.lstrip().startswith(("```", "~~~")):
                in_fence = not in_fence
                continue
            if in_fence:
                continue
            for target in link.findall(re.sub(r"`[^`]*`", "", line)):
                if re.match(r"[a-z][a-z0-9+.-]*:", target, re.I) or target.startswith(("#", "<")):
                    continue  # URL, mailto:, in-page anchor, placeholder
                file_part = target.split("#", 1)[0]
                if not re.search(r"[./]", file_part) or "{" in file_part:
                    continue  # placeholder, not a path
                if not ((ROOT / path).parent / file_part).exists():
                    out.append(f"doc-links: {path}:{n} broken link -> {target}")
    return out


CHECKS: Dict[str, Callable[[Diff], List[str]]] = {
    "build": check_build,
    "comments": check_comments,
    "infra": lambda _: check_infra(),
    "positional": lambda _: check_positional(),
    "changelog": lambda _: check_changelog(),
    "playbook": lambda _: check_playbook(),
    "i18n-keys": lambda _: check_i18n_keys(),
    "doc-links": lambda _: check_doc_links(),
}


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--staged", action="store_true", help="compare the index with HEAD")
    ap.add_argument("--base", help="compare BASE..HEAD")
    ap.add_argument("--only", action="append", choices=sorted(CHECKS), help="run only these checks")
    args = ap.parse_args(argv)

    diff = Diff(args.staged, args.base)
    problems: List[str] = []
    for name in args.only or CHECKS:
        problems += CHECKS[name](diff)
    for p in problems:
        print(p)
    if problems:
        print(f"\nFAIL: {len(problems)} rule violation(s).")
        return 1
    print("OK: repo rule checks passed.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
