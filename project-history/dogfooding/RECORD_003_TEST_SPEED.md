# Dogfooding Record 003 - Test speed on Windows (TASK-0008 to TASK-0010, TASK-0012)

Dates: 2026-11-28. Executor: Cline (Windows 10, PowerShell 5.1, Python 3.15.0, Git 2.56.0.windows.2, AMD Athlon 200GE, 2 cores / 4 threads). Technical lead: Linux, Python 3.13, Git 2.43. All Windows numbers are executor-reported, not observed by the technical lead.

## What was done

| Task | Work | Result |
|---|---|---|
| TASK-0008 AL-PERF-001 | Investigation with a probe script; no product change | Git process starts cost 56 to 76 ms on this machine (1.5 to 2.6 ms on Linux). The 76-test suite starts 2,476 Git processes, about 165 of its 177 s. One snapshot makes about 15 Git calls and takes 1.0 to 1.3 s. |
| TASK-0009 AL-PERF-002 | `scripts/run_tests.py`, one process per test file in parallel; 5 tests | 76 tests: 166.8 s sequential, 90 to 92 s with 4 jobs, 104.3 s with 2 jobs. About 1.8x, below the technical lead's 2 to 3x estimate; wall time is bounded by total work and the longest file. |
| TASK-0010 AL-PERF-003 | Fewer Git processes: version cached per process, three `rev-parse` merged into one with the old logic as fallback, `collect_workspace_state()` for `run` digests; 8 tests | Linux: Git processes for the 81 existing tests 2,476 to 1,627 (-34%). Windows, 89 tests: 98.8 s before (81 tests) to 70.2 s and 68.8 s parallel; 145.9 s sequential. |

| TASK-0012 AL-PERF-004 | Branch inventory with 2 Git processes in total (was up to 3 per branch); 4 tests | No suite speed-up, as expected (test repositories have one branch): 83.1 s before (101 tests), 83.5 s and 81.5 s after (105 tests). A 60-branch repository needs 2 Git processes (checked on Linux). |

TASK-0011 (AL-CMD-003, required checks) ran in the same period and is a feature, not a speed task. It added 12 slow tests: the suite went from 64 s (89 tests) to 83 s (101 tests) in parallel on Windows.

## Observations

- The technical lead's estimates were optimistic twice: the parallel runner gave 1.8x, not 2 to 3x, and the Git-process work gave about 30% on Windows against a 34% reduction in process count.
- Under 4 parallel jobs each test takes about twice as long as alone (summed per-file time 316 to 352 s against about 167 s sequential): the machine has 2 cores.
- Each task was dogfooded: `run` recorded the executor's own test runs and `verify` corroborated them (TASK-0010: 5 command claims corroborated, none stale or contradicted).
- The new digest function is validated by equality with the full snapshot digest in eight workspace states, not by reading the code alone.

## Remaining

- A full snapshot still makes about 11 Git processes; the branch inventory no longer scales with the number of branches.
- `test_required_checks.py` takes about 45 s of Windows test time; sharing setup between its tests would cut that.
- The longest test file takes about 50 s of the 69 s wall time.
- Defender involvement is unproven (exclusions could not be read without admin rights).
- macOS and older Git are not tested.
