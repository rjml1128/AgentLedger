#!/usr/bin/env python3
"""Run the AgentLedger test files in parallel processes and print one combined result.

Usage: python scripts/run_tests.py [--jobs N] [--root PATH] [--tests-dir NAME]

Each tests/test_*.py file runs as its own "python -m unittest discover" process, so the result
for a file is the same as in a normal sequential run. Exit code 0 only if every file passed.
"""
from __future__ import annotations

import argparse
import os
import re
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

_RAN_RE = re.compile(r"^Ran (\d+) tests? in ([0-9.]+)s", re.MULTILINE)
_SKIPPED_RE = re.compile(r"skipped=(\d+)")
_FAILED_RE = re.compile(r"^FAILED \(", re.MULTILINE)
_OK_RE = re.compile(r"^OK\b", re.MULTILINE)


def run_one(root: Path, tests_dir: str, test_file: Path) -> dict:
    started = time.monotonic()
    proc = subprocess.run(
        [sys.executable, "-m", "unittest", "discover", "-s", tests_dir, "-p", test_file.name],
        cwd=os.fspath(root),
        stdin=subprocess.DEVNULL,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        check=False,
    )
    text = proc.stdout.decode("utf-8", errors="replace")
    ran = _RAN_RE.search(text)
    skipped = _SKIPPED_RE.search(text)
    ok = proc.returncode == 0 and ran is not None and _OK_RE.search(text) is not None and not _FAILED_RE.search(text)
    return {
        "file": test_file.name,
        "ok": ok,
        "tests": int(ran.group(1)) if ran else 0,
        "skipped": int(skipped.group(1)) if skipped else 0,
        "seconds": float(ran.group(2)) if ran else round(time.monotonic() - started, 3),
        "returncode": proc.returncode,
        "output": text,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Run AgentLedger tests in parallel processes.")
    parser.add_argument("--jobs", type=int, default=min(4, os.cpu_count() or 1), help="parallel processes (default: min(4, CPUs))")
    parser.add_argument("--root", default=str(Path(__file__).resolve().parent.parent), help="repository root")
    parser.add_argument("--tests-dir", default="tests", help="test directory relative to the root (default: tests)")
    args = parser.parse_args(argv)
    if args.jobs < 1:
        parser.error("--jobs must be at least 1")

    root = Path(args.root).resolve()
    files = sorted((root / args.tests_dir).glob("test_*.py"), key=lambda p: p.stat().st_size, reverse=True)
    if not files:
        print(f"no test files found under {root / args.tests_dir}", file=sys.stderr)
        return 1

    started = time.monotonic()
    results: list[dict] = []
    with ThreadPoolExecutor(max_workers=args.jobs) as pool:
        futures = [pool.submit(run_one, root, args.tests_dir, f) for f in files]
        for future in as_completed(futures):
            res = future.result()
            results.append(res)
            print(
                f"{'PASS' if res['ok'] else 'FAIL'} {res['file']}: {res['tests']} tests, {res['skipped']} skipped, {res['seconds']:.1f} s",
                flush=True,
            )
    wall = time.monotonic() - started

    failed = [r for r in results if not r["ok"]]
    for res in failed:
        print(f"\n===== output of {res['file']} (exit code {res['returncode']}) =====\n{res['output']}", file=sys.stderr)
    total = sum(r["tests"] for r in results)
    skipped = sum(r["skipped"] for r in results)
    busy = sum(r["seconds"] for r in results)
    print("-" * 70)
    print(f"Ran {total} tests in {wall:.3f}s ({args.jobs} parallel jobs; {busy:.1f} s of test time in total)")
    print(f"OK (skipped={skipped})" if not failed else f"FAILED ({len(failed)} of {len(results)} test files failed: {', '.join(r['file'] for r in failed)})")
    return 0 if not failed else 1


if __name__ == "__main__":
    raise SystemExit(main())
