#!/usr/bin/env python3
"""Fail CI when the test run proved nothing (OregonAI/oregon-counties#131).

Reads the junit XML pytest wrote and fails when zero tests passed (tests minus skipped, errored
and failed), or when more were skipped than `--max-skipped`. Pytest itself already fails a red run
and exits 5 when it collects nothing, so the new behaviour is the skip ceiling: it catches a suite
that quietly skips itself.

The ceiling is the number of tests that need the gitignored raw snapshots and so skip in CI
(see AGENTS.md, "Tests — what CI runs and what runs only locally"). Raising it needs the same justification.
"""
from __future__ import annotations

import argparse
import sys
import xml.etree.ElementTree as ET


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("junit")
    ap.add_argument("--max-skipped", type=int, required=True)
    args = ap.parse_args(argv)
    try:
        root = ET.parse(args.junit).getroot()
    except (OSError, ET.ParseError) as e:
        print(f"FAIL: cannot read {args.junit}: {e}")
        return 1
    suites = [root] if root.tag == "testsuite" else list(root.iter("testsuite"))
    try:
        def count(attr: str) -> int:
            return sum(int(s.get(attr, 0)) for s in suites)
        ran, skipped, errors, failures = (count(a) for a in ("tests", "skipped", "errors", "failures"))
    except ValueError as e:
        print(f"FAIL: malformed count in {args.junit}: {e}")
        return 1
    passed = ran - skipped - errors - failures
    print(f"{ran} tests collected, {passed} passed, {skipped} skipped (ceiling {args.max_skipped}), "
          f"{failures} failed, {errors} errored")
    if ran == 0:
        print("FAIL: zero tests ran")
        return 1
    if passed <= 0:
        print("FAIL: zero tests passed (all skipped, errored or failed)")
        return 1
    if errors or failures:
        print(f"FAIL: {failures} failed and {errors} errored in the results file")
        return 1
    if skipped > args.max_skipped:
        print(f"FAIL: {skipped} skipped, more than the {args.max_skipped} that need the "
              "gitignored raw snapshots; a test is skipping itself in CI")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
