# AgentLedger — Pre-Commit Validation Report

**Date:** Wed Nov 25 2026  
**Project directory:** `[LOCAL_PROJECT_DIRECTORY]`  
**Intended remote:** `https://github.com/rjml1128/AgentLedger.git`  
**Status:** Pre-commit candidate prepared. **No commit, push, Git initialization, or remote configuration has occurred.**

---

## 1. Baseline State and Files Inspected

The project is a non-Git directory containing the AgentLedger 0.2.0 implementation. No `.git` directory exists; no remote is configured.

### Top-level structure
```
AgentLedger/
├── agentledger/          # Python package (collector)
├── architecture/
├── archive/
├── decisions/
├── dogfooding/
├── handoffs/
├── scripts/
├── skills/
├── tests/
├── .gitignore            [NEW]
├── DOGFOODING_STATUS.md
├── GOVERNANCE.md
├── IMPLEMENTATION_REPORT_002.md
├── PRE_COMMIT_VALIDATION_REPORT.md  [NEW]
├── README.md
└── REVIEW_ADJUDICATION.md
```

### Key pre-existing state verified
- `agentledger/__init__.py` previously held `__version__ = "0.1.0"` (stale).
- `agentledger/snapshot.py` held `VERSION = "0.2.0"` and `SCHEMA_VERSION = "0.2.0"`.
- `README.md` already references `0.2.0`.
- No `.gitignore` existed; `agentledger/__pycache__/` contained `.pyc` bytecode files.
- Tests: 15 tests, of which 2 errored and 1 skipped on Windows in the prior run.

---

## 2. Changes Made (with exact file paths)

### 2.1 `agentledger/__init__.py` — version correction
**Before:** `__version__ = "0.1.0"`  
**After:** `from agentledger.snapshot import VERSION as __version__`

This makes `agentledger/__init__.py` derive `__version__` from the single authoritative source in `agentledger/snapshot.py` (`VERSION = "0.2.0"`). No packaging dependencies or project restructuring introduced.

Verified:
```
__init__.__version__ = '0.2.0'
snapshot.VERSION = '0.2.0'
Match: True
```

### 2.2 `.gitignore` — new file
Created `[LOCAL_PROJECT_DIRECTORY]/.gitignore`:
```gitignore
__pycache__/
*.py[cod]
*.egg-info/
```

Minimal exclusions only: Python bytecode caches and egg-info. Does not hide any source files, tests, documentation, or evidence. The pre-existing `agentledger/__pycache__/*.pyc` files are covered by `__pycache__/`.

### 2.3 `agentledger/snapshot.py` — `_decode` cross-platform fix
**Before:**
```python
def _decode(value: bytes) -> str:
    """Decode Git path/ref bytes losslessly for round-tripping through JSON."""
    return os.fsdecode(value)
```
**After:**
```python
def _decode(value: bytes) -> str:
    """Decode Git path/ref bytes losslessly for round-tripping through JSON.

    Uses UTF-8 with surrogateescape so that invalid bytes (for example
    non-UTF-8 filenames on POSIX) are preserved as surrogate code points and
    can be round-tripped back to the original bytes with os.fsencode. This
    works identically on POSIX and Windows; os.fsdecode alone would raise
    UnicodeDecodeError on Windows for bytes that are not valid UTF-8.
    """
    return value.decode("utf-8", errors="surrogateescape")
```

Rationale: `os.fsdecode` on Windows uses strict UTF-8 decoding and raises `UnicodeDecodeError` on bytes such as `0xff` that are not valid UTF-8. The collector's guarantee is to preserve path bytes without loss; switching to `utf-8` + `surrogateescape` preserves invalid bytes as surrogate code points on all platforms. Valid UTF-8 multi-byte sequences (e.g. `café.txt`) decode correctly; invalid bytes round-trip via `.encode("utf-8", errors="surrogateescape")`.

No information is silently replaced or dropped. JSON serialization with `ensure_ascii=True` represents surrogates as `\udcXX` escapes, which `json.loads` can recover.

### 2.4 `tests/test_snapshot.py` — Windows test corrections

#### A. `test_rename_and_odd_paths_are_exact`
Removed `tab\tname.txt` and `line\nbreak.txt` from the real-filesystem fixture set because Windows prohibits tab and newline (control characters) in filenames. Kept `quote'name.txt` and `café.txt`, which are legal on all supported hosts. The rename integration test (`old name.txt` → `new name.txt`) is unchanged.

#### B. New `test_parser_preserves_tab_and_newline_paths`
Added a synthetic NUL-delimited parser test covering `tab\tname.txt`, `line\nbreak.txt`, and `quote'name.txt` without creating files on disk. This isolates the parser's byte-preservation ability from filesystem naming restrictions and remains executable on Windows.

#### C. `test_parser_preserves_special_and_non_utf8_path_bytes`
Updated the assertion to use `.encode("utf-8", errors="surrogateescape")` instead of `os.fsencode(...)`, because `os.fsencode` on this Windows build does not reverse surrogates back to original bytes. The symmetric encode call is the correct inverse of `_decode`. The test input `b"odd\tquote'\nname-\xff.txt"` (tab, newline, quote, and non-UTF-8 `0xff` byte) now passes on Windows.

#### D. New `test_package_version_matches_collector_version`
Added a test asserting `agentledger.__version__ == agentledger.snapshot.VERSION == "0.2.0"`, preventing silent divergence between package and collector versions.

#### E. `test_non_utf8_filename_round_trips`
Retained `@unittest.skipIf(os.name == "nt")` because the Windows filesystem cannot reliably create a file with a `0xff` byte in its name. The parser-level coverage for non-UTF-8 bytes is provided by `test_parser_preserves_special_and_non_utf8_path_bytes` (synthetic bytes, no filesystem), which runs on Windows.

---

## 3. Explanation of Both Windows Test Issues and Resolutions

### Issue A: Rename and tab-containing paths (`test_rename_and_odd_paths_are_exact`)

**Root cause:** The test attempted to create a real file named `tab\tname.txt` (and `line\nbreak.txt`) on disk. Windows filesystems prohibit control characters (0x00–0x1F), including tab (0x09) and newline (0x0A), in filenames. `pathlib.Path.write_text` raised `OSError: [Errno 22] Invalid argument`.

**Resolution:** Separated parser-level verification from filesystem-dependent setup:
- Tab and newline paths are now tested only via synthetic NUL-delimited `git status --porcelain=v2 -z` output in `test_parser_preserves_tab_and_newline_paths` (no disk files).
- The integration test keeps only filenames legal on all supported hosts: `quote'name.txt` and `café.txt`, plus the Git rename scenario.

### Issue B: Non-UTF-8 filename handling (`test_parser_preserves_special_and_non_utf8_path_bytes`)

**Root cause:** `_decode` used `os.fsdecode(value)`, which on Windows applies strict UTF-8 decoding. The byte `0xff` is not valid UTF-8, causing `UnicodeDecodeError`. On POSIX, `os.fsdecode` uses `surrogateescape` and preserves the byte.

**Resolution:** Replaced `os.fsdecode(value)` with `value.decode("utf-8", errors="surrogateescape")`. This:
- Decodes valid UTF-8 correctly on all platforms (e.g. `café.txt`).
- Preserves invalid bytes as surrogate code points (U+DC80–U+DCFF) on all platforms.
- Allows symmetric round-trip via `.encode("utf-8", errors="surrogateescape")`.
- Does not silently replace, drop, or lossily transform any byte.
- JSON output with `ensure_ascii=True` safely represents surrogates as `\udcXX`.

**Platform behavior summary:**
| Behavior | POSIX | Windows |
|---|---|---|
| Valid UTF-8 paths (e.g. `café.txt`) | Decoded correctly | Decoded correctly |
| Non-UTF-8 bytes (e.g. `0xff`) | Preserved via surrogateescape | Preserved via surrogateescape |
| Real non-UTF-8 filenames on disk | Supported | Not supported (test skipped) |
| Tab/newline in real filenames | Supported | Not supported (parser-tested only) |

No cross-platform support is claimed beyond what is demonstrated: the parser preserves unusual path bytes on all hosts; real-filesystem creation of such names remains POSIX-only.

---

## 4. Test Results with Actual Exit Codes

### Command 1 — Full test suite
```powershell
python -m unittest discover -s tests -v
```
**Exit code:** `0`  
**Tests run:** 17  
**Passed:** 16  
**Failed:** 0  
**Errored:** 0  
**Skipped:** 1 (`test_non_utf8_filename_round_trips` — Windows filesystem limitation, by design)

All 16 non-skipped tests pass, including the previously erroring parser test and rename/odd-paths test.

### Command 2 — Syntax compilation
```powershell
python -m py_compile agentledger/snapshot.py scripts/agentledger-snapshot.py tests/test_snapshot.py
```
**Exit code:** `0` — syntax compilation succeeded.

### Command 3 — CLI smoke test (help)
```powershell
python scripts/agentledger-snapshot.py --help
```
**Exit code:** `0` — help displayed `--full`, `--include-absolute-paths`, `--max-output-bytes` options.

### Note on the earlier exit-code discrepancy
The previous integration report stated `exit code 0` despite two test errors. The earlier shell captured PowerShell's `$?` boolean (which was `$False`, indicating failure) but the report interpreted it as exit code 0. `$?` is a success/failure boolean, not a numeric exit code. The accurate numeric exit code is obtained via `$LASTEXITCODE`. The current run confirms exit code `0` with no errors — the suite genuinely passes on this host after the Windows-specific corrections.

### Python / Git versions
- Python: `3.15.0`
- Git: `2.56.0.windows.2`

---

## 5. Remaining Limitations and Unverified Platforms

- **Windows/macOS:** The collector has not been validated on macOS. On this Windows host, the full suite passes, but real-filesystem creation of non-UTF-8 filenames and tab/newline filenames remains impossible (documented skips). Parser-level coverage for these cases is in place.
- **Older Git releases:** Compatibility not established; the collector uses `git worktree list --porcelain -z` and `git status --porcelain=v2 -z -Z`.
- **Very large repositories:** Output bounding verified (30,000-file probe on Linux), but performance across very large tracked trees is untested.
- **Concurrent executor races:** Collection is sequential; not atomic under concurrent workspace changes.
- **The implementation report's "15 tests passed, 0 failures" was recorded on Linux (Python 3.13.5 / Git 2.47.3).** This Windows run shows 16 passed, 1 skipped after corrections.

---

## 6. Final Proposed Initial Commit File List

Files to be included in the initial commit (22 files, including the 2 new/modified files below):

```
agentledger/__init__.py          [MODIFIED: version now 0.2.0 via import from snapshot.py]
agentledger/snapshot.py          [MODIFIED: _decode cross-platform fix]
scripts/agentledger-snapshot.py
tests/test_snapshot.py           [MODIFIED: Windows test fixes + version test]
architecture/BASELINE.md
architecture/MVP_SPEC.md
archive/ORIGINAL_SPECIFICATIONS.md
decisions/DECISION_REGISTER.md
dogfooding/VALIDATION_PLAN.md
handoffs/LATEST_HANDOFF.md
skills/agentledger/SKILL.md
skills/agentledger/procedures/resume.md
skills/agentledger/procedures/delegate.md
skills/agentledger/procedures/verify.md
skills/agentledger/templates/TASK.md
DOGFOODING_STATUS.md
GOVERNANCE.md
IMPLEMENTATION_REPORT_002.md
README.md
REVIEW_ADJUDICATION.md
.gitignore                       [NEW]
```

Excluded by `.gitignore` (present on disk, not committed):
```
agentledger/__pycache__/__init__.cpython-315.pyc
agentledger/__pycache__/snapshot.cpython-315.pyc
```

### Pre-commit review findings
- **Credentials/secrets:** None. Tests use `agentledger-test@example.invalid` (reserved `.invalid` domain).
- **Local absolute paths:** None in source. Collector redacts absolute paths by default.
- **Python bytecode caches:** Covered by `.gitignore` (`__pycache__/`).
- **Temporary files:** None in the project folder; test scratch repos use the system temp directory.
- **Generated output:** None; collector is stdout-only.
- **Decision records/governance:** Unchanged. No owner-approved decisions (AL-D001–AL-D005) modified.
- **No staging has occurred.**

---

## 7. New Risks or Findings

1. `os.fsencode` on this Windows/Python 3.15 build does not reverse `surrogateescape` surrogates back to original bytes. Test assertions for non-UTF-8 path round-trips use the symmetric `.encode("utf-8", errors="surrogateescape")` instead. This is a test-harness detail, not a collector defect: JSON serialization/deserialization of surrogates works correctly on all platforms.
2. `test_non_utf8_filename_round_trips` remains skipped on Windows because the host filesystem cannot create files with non-UTF-8 bytes in their names. This is an environment limitation, not a collector limitation; parser-level coverage exists via synthetic bytes.
3. `__init__.py` now imports from `snapshot.py` at package import time. This is safe (no circular import: `snapshot.py` imports only standard library), but any future change that makes `snapshot.py` import from `agentledger.__init__` would create a cycle.

---

## 8. Explicit Confirmation

- **No Git repository was initialized.**
- **No remote was configured or modified.**
- **No files were staged.**
- **No commit was made.**
- **No push was made.**
- **No files were deleted or discarded.**
- **No owner-approved decisions (AL-D001–AL-D005) were modified.**
- **No existing project content was overwritten with a fresh extraction.**

The initial commit candidate is ready for owner/technical-lead review. Stop here pending approval before any Git initialization, staging, commit, or push.