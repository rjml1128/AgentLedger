"""AL-FIX-007: tables, code blocks, labels and "none" lines are not counted one by one as unverified claims;
the handoff packet words a dispatch without a prompt number correctly."""
from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from agentledger.verify import check_report_text, parse_report
from tests.test_store import run_cli
from tests.test_verify import init_repo

REPORT = """## Commands run

- python scripts/run_tests.py => exit 0 [run-0003]

Runs 0001-0002 are the baseline gates; run 0003 is the final gate.

## Tests

- python scripts/run_tests.py => 208 tests OK [run-0003]

## Deviations

- None.
- Skipped step 4 because it was already done.

## Not verified

- No runtime check was performed.
- Manual checklist for the owner:
  | Check | Expected result |
  | --- | --- |
  | Button | Looks the same |
  | Menu | Looks the same |

## Confirmation

- Pre-edit comparison:
  | Rule | Before | After |
  | :--- | :---: | ---: |
  | one | a | b |
  | two | c | d |
- Final status:
  ```
   M a.py
   M b.py
  ```
- Run table:
  | command | result |
  | --- | --- |
  | python x [run-0003] | ok |
- Report saved as C:\\temp\\report.md.
-----

## Files changed

- modified: a.py (change)
- modified: b.py (change)
"""


class ReportNoiseTests(unittest.TestCase):
    def claims(self) -> list[str]:
        parsed = parse_report(REPORT)
        return [c["claim"] for c in parsed["unverified_claims"]]

    def test_tables_and_code_blocks_are_one_statement_each(self) -> None:
        claims = self.claims()
        tables = [c for c in claims if c.startswith("(table,")]
        self.assertEqual(sorted(tables), ["(table, 2 row(s)) | Check | Expected result |", "(table, 2 row(s)) | Rule | Before | After |"])
        self.assertEqual([c for c in claims if c.startswith("(code block,")], ["(code block, 2 line(s)) M a.py"])

    def test_separators_rules_labels_and_none_lines_are_not_claims(self) -> None:
        claims = self.claims()
        for claim in claims:
            self.assertFalse(claim.startswith("| ---") or claim.startswith("| :--"), claim)
            self.assertFalse(claim.endswith(":"), claim)
            self.assertNotIn(claim, ("- None.", "-----"))
        self.assertNotIn("- Manual checklist for the owner:", claims)

    def test_lines_that_cite_a_run_stay_on_their_own(self) -> None:
        claims = self.claims()
        self.assertIn("- python scripts/run_tests.py => exit 0 [run-0003]", claims)
        self.assertIn("| python x [run-0003] | ok |", claims)
        self.assertEqual(sum("[run-0003]" in c for c in claims), 3)

    def test_real_statements_are_still_counted(self) -> None:
        claims = self.claims()
        self.assertIn("Runs 0001-0002 are the baseline gates; run 0003 is the final gate.", claims)
        self.assertIn("- Skipped step 4 because it was already done.", claims)
        self.assertIn("- No runtime check was performed.", claims)
        self.assertIn("- Report saved as C:\\temp\\report.md.", claims)
        self.assertEqual(len(claims), 10)

    def test_report_check_reports_only_the_one_prose_line_in_the_commands_section(self) -> None:
        result = check_report_text(REPORT)
        self.assertTrue(result["files_section_found"])
        self.assertEqual([f["path"] for f in result["claimed_files"]], ["a.py", "b.py"])
        self.assertEqual(result["uncited_command_claims"], ["Runs 0001-0002 are the baseline gates; run 0003 is the final gate."])
        self.assertEqual(len(result["problems"]), 1)


class HandoffDispatchWordingTests(unittest.TestCase):
    def test_dispatch_without_a_prompt_number_is_not_printed_as_prompt_none(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(init_repo(Path(tmp) / "repo"))
            created = run_cli(["task", "new", "--title", "t", "--objective", "o", "--json", "--repo", str(repo)])
            tid = json.loads(created.stdout.decode("utf-8"))["task_id"]
            run_cli(["task", "prompt", tid, "--stdin", "--repo", str(repo)], stdin_bytes=b"p\n")
            run_cli(["task", "dispatch", tid, "--state", "attempted", "--executor", "codex", "--repo", str(repo)])
            text = run_cli(["task", "handoff", tid, "--repo", str(repo)]).stdout.decode("utf-8")
            self.assertNotIn("Prompt None", text)
            self.assertIn("- Dispatch with no prompt number [reported]: attempted, executor codex", text)


if __name__ == "__main__":
    unittest.main()
