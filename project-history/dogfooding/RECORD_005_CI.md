# Dogfooding Record 005 - First CI (AL-CI-001, 2026-11-28)

## What was done

`.github/workflows/tests.yml`: tests on ubuntu-latest (Python 3.10 and 3.13), windows-latest and macos-latest (Python 3.13), for pull requests and pushes to `main`, plus manual runs. Official actions only, pinned to commit SHAs, read-only token. Written and pushed by the technical lead directly (not through a Cline task, so there is no TASK record): a CI file can only be validated by running it, and the usual round trip through the executor would have cost about ten minutes per attempt. The owner gave the go on 2026-11-28; whether Actions was enabled for the private repository could not be read through the technical lead's session and was settled by the first run.

## What CI found (all real, none visible before)

| Run | Failure | Cause | Fix |
|---|---|---|---|
| 1 | All four jobs failed: "Author identity unknown" | Tests that commit relied on a global Git `user.name`, present on the owner's machine and the technical lead's sandbox, absent on clean machines | Test helpers in `test_verify.py` and `test_snapshot.py` set the identity through environment variables |
| 2 | macOS: `OSError: Illegal byte sequence` in the non-UTF-8 file name test | APFS refuses file names that are not valid UTF-8 | The test skips where the file system refuses the name |
| 3 | Ubuntu (Python 3.10) and macOS: `shutil.Error` on `.git/objects/maintenance.lock`, intermittent | Copying the template repository raced with Git's background auto-maintenance | `maintenance.auto` and `gc.auto` disabled in the template repositories |

The first fix was reproduced locally by running the suite with an empty HOME. After the third fix all four jobs passed, and a re-run of the same commit passed again (the intermittent failure makes one green run weak evidence; two is better, still not proof).

## Measurements (GitHub runners, Git 2.56.1, final commit)

- Linux Python 3.10: 105 tests in 9.6 s; Linux Python 3.13: 6.3 s; macOS: 12.7 s (2 skipped); Windows: 87.0 s (2 skipped).
- The Windows runner takes about as long as the owner's machine (about 80 s for the same suite in parallel). A clean cloud VM is slow too, so the slowness is largely Windows process creation, not something specific to the owner's CPU or antivirus configuration. This weakens the Defender hypothesis; it does not rule it out.

## What this does and does not show

- The suite passes on Linux, Windows and macOS with the latest Git, and on the README's stated minimum Python (3.10) on Linux. That claim had never been exercised.
- Not covered: older Git releases, Python 3.10 on Windows and macOS, a store round trip and the default store location on Windows and macOS (CI runs only the test suite), and tests the suite does not contain.
- CI passing is observed evidence about the tests only; it says nothing about whether the tests are sufficient.
