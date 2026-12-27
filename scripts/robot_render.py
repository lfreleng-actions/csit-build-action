# SPDX-License-Identifier: Apache-2.0
# SPDX-FileCopyrightText: 2026 The Linux Foundation
"""Format Robot suite results for the job summary."""

from collections.abc import Sequence

from csit_site import md_cell

RobotTest = tuple[str, str]
SuiteResult = tuple[str, list[RobotTest]]

# A summary over GitHub's 1 MiB limit is cut mid-table, untrustworthy just
# when a job is big; at ~40 bytes a row this stays well clear of it.
MAX_TESTS_LISTED = 2000

STATUS_MARK = {"PASS": "\u2705", "FAIL": "\u274c", "SKIP": "\u23ed\ufe0f"}


def suite_table(suites: Sequence[SuiteResult]) -> list[str]:
    """One row per robot suite, so every test in the run is accounted for."""
    rows = [
        "| Suite | Tests | \u2705 | \u274c | \u23ed\ufe0f | Pass rate |",
        "| --- | ---: | ---: | ---: | ---: | ---: |",
    ]
    for path, tests in suites:
        passed = sum(1 for _, st in tests if st == "PASS")
        failed = sum(1 for _, st in tests if st == "FAIL")
        skipped = sum(1 for _, st in tests if st == "SKIP")
        denom = passed + failed
        rate = f"{100.0 * passed / denom:.2f}%" if denom else "\u2013"
        name = md_cell(path)
        rows.append(
            f"| {name} | {len(tests)} | {passed} | {failed} | {skipped} | {rate} |"
        )
    return rows


def test_list(suites: Sequence[SuiteResult]) -> list[str]:
    """Every test name with its status, collapsed by default.

    The suite table above says how many; a release discussion regularly needs
    to know exactly which. log.html in the artifact is the richer view, but it
    costs a download -- this is the same information one click away.
    """
    total = sum(len(tests) for _, tests in suites)
    lines = [f"<details><summary>All {total} tests</summary>", ""]
    shown = 0
    for path, tests in suites:
        if not tests:
            continue
        if shown >= MAX_TESTS_LISTED:
            break
        lines += [f"**{md_cell(path)}**", ""]
        for name, status in tests:
            if shown >= MAX_TESTS_LISTED:
                break
            mark = md_cell(STATUS_MARK.get(status, status))
            lines.append(f"- {mark} {md_cell(name)}")
            shown += 1
        lines.append("")
    if shown < total:
        lines += [f"... and {total - shown} more, see `log.html`.", ""]
    lines.append("</details>")
    return lines
