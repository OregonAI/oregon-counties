#!/usr/bin/env python3
"""Fail CI when the test run proved nothing (OregonAI/oregon-counties#131).

Reads the junit XML pytest wrote and fails when zero tests ran, or when more were skipped than
`--max-skipped`. A failing test already fails pytest itself; this catches the two ways a green
run can be empty: a collection that found nothing, and a suite that quietly skips itself.

The ceiling is the number of tests that need the gitignored raw snapshots and so skip in CI
(see AGENTS.md, "Tests that run only locally"). Raising it needs the same justification.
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
    ran = sum(int(s.get("tests", 0)) for s in suites)
    skipped = sum(int(s.get("skipped", 0)) for s in suites)
    print(f"{ran} tests collected, {skipped} skipped (ceiling {args.max_skipped})")
    if ran == 0:
        print("FAIL: zero tests ran")
        return 1
    if ran - skipped == 0:
        print("FAIL: every test was skipped, zero tests ran")
        return 1
    if skipped > args.max_skipped:
        print(f"FAIL: {skipped} skipped, more than the {args.max_skipped} that need the "
              "gitignored raw snapshots; a test is skipping itself in CI")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
