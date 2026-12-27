# SPDX-License-Identifier: Apache-2.0
# SPDX-FileCopyrightText: 2026 The Linux Foundation
"""Regression tests for robot-gate.py's result reading and summary Markdown.

Run from the repository root: python3 -B -m unittest discover -s tests -p 'test_*.py' -v
"""

from __future__ import annotations

import importlib.util
import io
import os
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from types import ModuleType
from typing import Any
from unittest.mock import patch

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"


def _load_gate() -> ModuleType:
    """Import scripts/robot-gate.py without re-executing another Python."""
    with patch.dict(os.environ, {"CSIT_PYTHON": ""}):
        if str(SCRIPTS) not in sys.path:
            sys.path.insert(0, str(SCRIPTS))
        spec = importlib.util.spec_from_file_location(
            "robot_gate", SCRIPTS / "robot-gate.py"
        )
        assert spec is not None and spec.loader is not None
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
    return module


gate = _load_gate()
render = sys.modules["robot_render"]


def _output(stat: str, body: str = "") -> str:
    return f"<robot>{body}<statistics><total>{stat}</total></statistics></robot>"


class ReadResultsTests(unittest.TestCase):
    def _read(self, xml: str) -> dict[str, Any]:
        with tempfile.TemporaryDirectory() as scratch:
            path = Path(scratch, "output.xml")
            path.write_text(xml, encoding="utf-8")
            return dict(gate.read_results(path, detail=True))

    def test_counts_must_be_ascii_digits(self) -> None:
        """Reject signs, whitespace, and non-ASCII digits."""
        for attrs in (
            'pass="5" fail="-3"',
            'pass="-1" fail="0"',
            'pass="\u0665" fail="0"',
            'pass=" 5" fail="0"',
            'pass="+5" fail="0"',
            'pass="5" fail="0" skip="-1"',
        ):
            with self.subTest(attrs=attrs), self.assertRaises(ValueError):
                self._read(_output(f"<stat {attrs}>All Tests</stat>"))

    def test_malformed_count_is_not_echoed_in_summary(self) -> None:
        xml = _output(
            '<stat pass="&quot;&gt;&lt;details&gt;&lt;summary&gt;'
            'Injected&lt;/summary&gt;spoofed&lt;/details&gt;" fail="0">'
            "All Tests</stat>"
        )
        with tempfile.TemporaryDirectory() as scratch:
            path = Path(scratch, "output.xml")
            path.write_text(xml, encoding="utf-8")
            stdout, stderr = io.StringIO(), io.StringIO()
            with (
                patch.dict(os.environ, {"GITHUB_STEP_SUMMARY": ""}),
                redirect_stdout(stdout),
                redirect_stderr(stderr),
            ):
                self.assertEqual(gate.gate([str(path)]), 1)

        self.assertNotIn("Injected", stdout.getvalue())
        self.assertNotIn("Injected", stderr.getvalue())

    def test_plain_counts_still_read(self) -> None:
        result = self._read(
            _output('<stat pass="9" fail="1" skip="2">All Tests</stat>')
        )
        self.assertEqual(
            (result["passed"], result["total"], result["skipped"]), (9, 10, 2)
        )

    def test_deep_nesting_does_not_raise_recursion_error(self) -> None:
        depth = 3000
        body = '<suite name="s">' * depth + "</suite>" * depth
        result = self._read(_output('<stat pass="1" fail="0">All Tests</stat>', body))
        self.assertEqual(len(result["suites"]), 1)
        self.assertEqual(result["suites"][0][0], ".".join(["s"] * depth))

    def test_suite_order_is_unchanged(self) -> None:
        body = (
            '<suite name="a"><test name="t1"><status status="PASS"/></test>'
            '<suite name="b"><test name="t2"><status status="FAIL"/></test></suite>'
            '<suite name="c"/></suite>'
            '<suite name="d"/>'
        )
        result = self._read(_output('<stat pass="1" fail="1">All Tests</stat>', body))
        self.assertEqual(
            [path for path, _ in result["suites"]], ["a", "a.b", "a.c", "d"]
        )


if __name__ == "__main__":
    unittest.main()
