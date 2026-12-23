"""Proves each check can fire. Run: python -m unittest discover -s tools/checks"""
from __future__ import annotations

import contextlib
import io
import os
import subprocess
import tempfile
import unittest
from collections import Counter
from pathlib import Path
from unittest import mock

import repo_rules as rr
import static_baseline as sb


class RepoRulesTest(unittest.TestCase):
    def setUp(self) -> None:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        for name, value in (("ROOT", self.root), ("DENYLIST_FILE", self.root / "none"),
                            ("BUILD_FILE", "src/version.py"), ("POSITIONAL_PATTERN", r"\brow\[\d+\]"),
                            ("TRANSLATIONS_DIR", "i18n")):
            patch = mock.patch.object(rr, name, value)
            patch.start()
            self.addCleanup(patch.stop)
        env = mock.patch.dict(os.environ, {"INFRA_DENYLIST": ""})
        env.start()
        self.addCleanup(env.stop)
        self.git("init", "-q")
        self.write("src/version.py", "BUILD = 1\n")
        self.write("src/app.py", "x = 1\n")
        self.write("i18n/en.json", '{"a": "1"}')
        self.commit()

    def git(self, *args: str) -> None:
        subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@example.invalid",
                        "-c", "core.autocrlf=false", "-c", "core.hooksPath=.nohooks", *args],
                       cwd=self.root, check=True, capture_output=True)

    def write(self, path: str, text: str) -> None:
        target = self.root / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(text.encode("utf-8"))

    def commit(self) -> None:
        self.git("add", ".")
        self.git("commit", "-q", "-m", "c")

    def run_check(self, name: str, *args: str) -> str:
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            self.code = rr.main(["--only", name, *args])
        return out.getvalue()

    def assert_fails(self, name: str, *args: str) -> None:
        out = self.run_check(name, *args)
        self.assertEqual(self.code, 1, out)

    def assert_passes(self, name: str, *args: str) -> None:
        out = self.run_check(name, *args)
        self.assertEqual(self.code, 0, out)

    def test_build(self) -> None:
        self.write("src/app.py", "x = 2\n")
        self.assert_fails("build")
        self.git("add", ".")
        self.assert_fails("build", "--staged")
        self.write("src/version.py", "BUILD = 2\n")
        self.assert_passes("build")

    def test_build_against_base(self) -> None:
        self.write("src/app.py", "x = 2\n")
        self.commit()
        self.assert_fails("build", "--base", "HEAD~1")
        self.assertIn("skipped", self.run_check("build", "--base", "0" * 40))

    def test_comments(self) -> None:
        self.write("src/app.py", "# changed 2026-01-02\nx = 1\n")
        self.assert_fails("comments")
        self.write("src/app.py", "# why\n" * 21)
        self.assert_fails("comments")
        self.write("src/app.py", "# why\nx = 1\n")
        self.assert_passes("comments")

    def test_infra(self) -> None:
        self.write("notes.txt", "host secret-box\n")
        self.git("add", ".")
        with mock.patch.dict(os.environ, {"INFRA_DENYLIST": "secret-box"}):
            out = self.run_check("infra")
        self.assertEqual(self.code, 1)
        self.assertIn("notes.txt:1", out)
        self.assertNotIn("secret-box", out)

    def test_positional(self) -> None:
        self.write("src/app.py", "y = row[0]\n")
        self.assert_fails("positional")
        self.write("src/app.py", "y = row[0]  # positional-ok: PRAGMA\n")
        self.assert_passes("positional")

    def test_changelog(self) -> None:
        self.write("changelog.txt", "Log\n=====\n\nundated\n")
        self.assert_fails("changelog")
        self.write("changelog.txt", "Log\n=====\n\n2026-01-01 (1)\n- x\n")
        self.assert_passes("changelog")

    def test_playbook(self) -> None:
        self.write("AGENTS.md", "x\n" * (rr.MAX_PLAYBOOK_LINES + 1))
        self.assert_fails("playbook")

    def test_i18n_keys(self) -> None:
        self.write("i18n/de.json", "{}")
        self.assert_fails("i18n-keys")

    def test_doc_links(self) -> None:
        self.write("README.md", "[a](missing.md)\n")
        self.git("add", ".")
        self.assert_fails("doc-links")


class BaselineTest(unittest.TestCase):
    def test_only_new_findings_count(self) -> None:
        old = Counter({("ruff", "a.py", "E1"): 2})
        new, fixed = sb.compare(Counter({("ruff", "a.py", "E1"): 1, ("ruff", "b.py", "E2"): 1}), old)
        self.assertEqual(new, {("ruff", "b.py", "E2"): 1})
        self.assertEqual(fixed, {("ruff", "a.py", "E1"): 1})


if __name__ == "__main__":
    unittest.main()
