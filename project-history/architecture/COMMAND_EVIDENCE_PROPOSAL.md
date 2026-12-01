# Command Evidence - Design Proposal

**Status:** Approved by the owner on 2026-11-27 as the technical lead recommended (the owner replied "Approved" to the recommendations below); not yet implemented. Written by the technical lead, 2026-11-27.
**Owner decisions (section 9):** 1 recording wrapper: approved. 2 executor prompts require `run` for tests and cited commands, unrecorded claims stay unverified: approved. 3 CI: approved only as a later, separate decision after AL-CMD-001/002; the workflow file itself needs a further explicit go once GitHub Actions availability is checked. 4 1 MiB output cap: approved.
**Recommended order:** AL-CMD-001, AL-CMD-002, AL-CI-001, AL-CMD-003.

## 1. The problem, with numbers

`verify` checks file claims against snapshots. It cannot check anything an executor says about commands or tests ("ran X", "54 tests OK"). Those lines are listed as `unverified: no captured evidence`. In the live store: TASK-0002 had 25 such claims, TASK-0003 had 32, TASK-0004 had 21, TASK-0005 had 21, and all four were accepted. For TASK-0004 and TASK-0005, which I reviewed, I re-ran the tests by hand, and those re-runs left no record in the ledger. So the most decision-relevant evidence, whether the tests pass on the final state, is both unchecked by the tool and, on my side, unrecorded.

A second weakness: even a true "tests passed" claim may describe an earlier state. Tests run before the last edit say nothing about the commit that gets merged.

## 2. Goals and non-goals

Goals:
- Turn "the executor says tests passed" into an observation: command, exit code, output, time and workspace state, recorded by the tool, not typed by the executor.
- Say whether a recorded run reflects the final workspace state.
- Record the reviewer's own re-runs the same way, labelled by actor.
- Stay Python stdlib, T0-compatible (plain files), no hosted service.

Non-goals:
- Tamper-proofing. The store is plain files owned by the same user; anyone with write access can edit them. Evidence here means "observed by the tool", not "cannot be forged".
- Judging whether a command is a meaningful test.
- Sandboxing or restricting commands.

## 3. Options considered

| Option | What it gives | Weakness |
|---|---|---|
| A. Recording wrapper: `python -m agentledger run TASK -- <command>` | Exit code, output and workspace state observed by the tool; reviewer can use it too | Executor can skip it; those claims stay unverified |
| B. Shell transcripts (Start-Transcript, script) | Needs no wrapper | Host-specific, noisy, hard to parse, no workspace binding |
| C. Executor-supplied logs imported with a hash | Easy | Still reported, not observed; adds nothing over today's report |
| D. CI on the pushed commit (GitHub Actions) | Independent of the executor; ties to a commit; runs Linux and Windows | Repo has no workflow today; needs network and the owner's approval; only covers what CI runs |

Recommendation: A first (this proposal), D later as a separate decision. They complement each other: A covers the local loop and non-test commands, D covers "does the merged commit pass".

## 4. Design of the recording wrapper

Command: `python -m agentledger run TASK-ID [--timeout SECONDS] [--shell] -- <argv...>`

Behaviour:
1. Capture a workspace digest before (see 5).
2. Run the command with `subprocess` as an argv list (no shell unless `--shell`), cwd = repo root, stdout and stderr captured together, with a timeout (default 900 s).
3. Capture the workspace digest after.
4. Store a record and the output, append an event `command_run`, and print the command's output and exit code to the console so the executor sees what a normal run would show. The wrapper exits with the command's exit code.

Record `runs/run-NNNN.json` (provenance `observed`, except the actor name which is `reported`):
- `argv`, `shell`, `cwd` (repo-relative), `started_at`, `finished_at`, `duration_s`, `timed_out`
- `exit_code`
- `output_file` (`runs/run-NNNN.out`), `output_sha256` of the full output, `output_bytes`, `output_truncated` (stored copy capped at 1 MiB, keeping the head and tail; the hash covers the full output)
- `workspace_before`, `workspace_after` (digests)
- `python_version`, `git_version`, `platform`
- `actor`

Environment variables are not recorded. Output can contain secrets or local paths; the store is local and exports carry the existing sensitivity warning. Secret scanning remains open (DEC-06).

## 5. Workspace digest

`digest = sha256(HEAD hash + sorted list of (relative path, content sha256) for every changed or untracked file)`, built from the existing snapshot collector and its content hashes (AL-TL006). It is cheap, deterministic, and the same fields `verify` already uses. Two runs with equal digests ran against the same tracked and changed content. Limits: ignored files are not covered; files past the hashing limits make the digest `partial` and verification must say so.

The end snapshot gets the same digest, so "run reflects final state" is `workspace_after == end_snapshot_digest`.

## 6. Linking claims to runs

Report template change: each line under `## Commands run` and `## Tests` cites a run id:

`- python -m unittest discover -s tests => OK (54 tests) [run-0003]`

`verify` then, for each cited run id:
- run exists and the claim's command text equals the recorded argv (whitespace-normalized) -> otherwise `contradicted: run does not match claim`;
- claim says success and exit code is non-zero -> `contradicted`;
- exit code 0 and `workspace_after` equals the end snapshot digest -> `corroborated: exit 0 on final state`;
- exit code 0 but a different digest -> `corroborated, stale: ran before later changes`;
- no run id -> stays `unverified: no captured evidence` (unchanged).

Rules that keep this honest:
- Evidence converts specific claims only. It never raises the ceiling by itself. A contradicted command claim lowers it to `needs_changes`, like a contradicted file claim.
- The tool checks that the run happened, how it ended and on what state. It does not parse test output or decide the command was sufficient; counts like "54 tests" stay as typed unless the output text contains the claimed summary (optional, phase 2).
- A stale corroboration is reported as a warning, not as a pass.

## 7. Reviewer runs and required checks

- The reviewer uses the same wrapper with `--actor technical-lead`. `task show` and the verification list runs by actor, so "executor said" and "reviewer observed" are separate lines.
- Phase 2: `task new --check "<command>"` declares required checks. `verify` then reports each as `met` (a run of that command exited 0 on the final state), `stale`, `failed` or `missing`. This is the first mechanical acceptance criterion.

## 8. Proposed work

| ID | Scope | Notes |
|---|---|---|
| AL-CMD-001 | `run` command, run records and output storage, `command_run` event, `task show` listing, tests | No change to `verify` yet |
| AL-CMD-002 | Report template and executor boilerplate cite run ids; `verify` links claims to runs, staleness check, ceiling rule for contradictions | Needs AL-CMD-001 |
| AL-CMD-003 | `--check` required checks and their verification line | Optional |
| AL-CI-001 | GitHub Actions workflow running the suite on Linux and Windows | Separate owner decision; adds an outside service |

Each is a Cline task issued the usual way and dogfooded through the ledger, using `run` for its own test runs once AL-CMD-001 lands.

## 9. Questions for the owner

1. Approve the recording-wrapper direction (A)? If not, which option?
2. Should executor prompts require `run` for tests and commands, accepting that unrecorded claims simply stay unverified?
3. Do you want CI (D) considered as a follow-up, given it adds a workflow file and depends on GitHub Actions being available to the repo?
4. Is a 1 MiB cap on stored output acceptable?

## 10. Risks

- Executors may forget or skip the wrapper; the result is no worse than today.
- Output storage grows; capped per run, and the store is local.
- The digest can be `partial` for very large trees.
- Windows: argv execution and quoting differ from the shell; `--shell` exists for PowerShell built-ins, and AL-CMD-001 must test paths with spaces and non-ASCII names, as AL-VAL-001 did for the store.
- Adds a second kind of trust boundary: recorded output is evidence of what ran, not of what is correct.
