# Contributing to AgentLedger

Thank you for looking. Issues and pull requests are welcome.

## Before you start

- **Open an issue first** for anything larger than a small fix, so we can agree on the direction. AgentLedger is deliberately small: Python standard library only, no dependencies, plain files for records. Changes that add dependencies, a hosted service, automatic sync or secret scanning are out of scope for version 1 (see the changelog).
- **Be precise about evidence.** The tool's value is that every statement says whether it was observed, reported, derived or unknown. A change that blurs those labels will not be accepted.

## Running the tests

You need Python 3.10 or later and Git (2.25 or later; the code needs `git branch --show-current`, Git 2.22).

```bash
python scripts/run_tests.py                 # one process per test file, in parallel
python -m unittest discover -s tests -v     # the same tests in one process
```

Set `AGENTLEDGER_SLOW_TESTS=1` to include the 30,000-file output test.

The tests that create Git repositories must not use `git init -b` (it needs Git 2.28) and must not depend on your own Git configuration. Look at the helpers in `tests/test_verify.py` and `tests/test_store.py`.

## Pull requests

- Add or change tests with the code. A change to behaviour without a test will be asked for one.
- Keep each pull request to one purpose and say what you ran.
- CI runs the suite on Linux, Windows and macOS (Python 3.10 and 3.13), builds and installs the package, and runs the suite on Git 2.25.1. Pull requests that change only documentation skip it.
- Output text of commands is not a frozen interface, but documented options and the record formats are: if you change them, update `docs/` and `CHANGELOG.md`.
-

## About the project history

AgentLedger was built using itself, and the working records are kept in [project-history/](project-history/README.md). They explain why some things are the way they are, but they are not rules for contributors: this file is.

## Security

Please do not report vulnerabilities in public issues. See [SECURITY.md](SECURITY.md).
