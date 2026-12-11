#!/usr/bin/env python3
"""Offline re-baseline after the Clackamas events pattern gained its "more events" tail (#128).

Widening a `volatile_patterns` entry moves the detector hash of every page it now matches, so
the manifest baselines of those pages move with it. This recomputes them from the raw bytes the
mirror HOLDS, never from a live page, so it can neither fetch nor absorb a real change. It is
the same shape as the #136 re-baseline (each new value is `content_hash` of the held raw, with
the detector's own format rule, patterns and `watch`).

GUARD. A source moves only if its current baseline equals `content_hash(held raw)` under the OLD
patterns, which proves the baseline described those held bytes. Anything else (a real pending
change, a re-ingest from a newer page, no held raw) is left alone and listed.

    RAW_SNAPSHOT_DIR=<checkout holding the raw files> python3 src/rebaseline_more_events.py
    ... --write      # rewrite the sha256 lines (default is a dry run)

This is not the change detector and never uses its refresh mode. It is a one-off: the commit that
adds it can be dropped, together with the pattern change it follows.
"""
from __future__ import annotations

import argparse
import os
import pathlib
import re
import sys
from dataclasses import dataclass

import yaml

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))

from corpus_toolkit import config as config_mod                       # noqa: E402
from corpus_toolkit.repo import content_hash                          # noqa: E402
from corpus_toolkit.sources.changes import _format_for                # noqa: E402

ROOT = pathlib.Path(__file__).resolve().parent.parent
NEW_PATTERNS = config_mod.load(ROOT / "_meta" / "corpus.yml").volatile_patterns

# The events pattern before this change ended at `</table>`; the optional tail is what was added.
_TAIL = (r'(?:\s*</div>\s*<div class="more-link[^"]*"><a href="/events/[^"]*">'
         r'more events</a></div>)?')


def _old(pattern: re.Pattern) -> re.Pattern:
    src = pattern.pattern.decode()
    if b"Related Events" in pattern.pattern:
        assert src.endswith(_TAIL), "the corpus events pattern no longer ends with the tail"
        src = src[: -len(_TAIL)]
    return re.compile(src.encode(), pattern.flags)


OLD_PATTERNS = [_old(p) for p in NEW_PATTERNS]


@dataclass
class Plan:
    action: str        # move | unaffected | left-alone
    new: str | None = None


def plan_one(src: dict, raw: bytes) -> Plan:
    fmt = _format_for(src.get("url", ""), src.get("format"))
    old_h = content_hash(raw, fmt, OLD_PATTERNS, src.get("watch"))
    new_h = content_hash(raw, fmt, NEW_PATTERNS, src.get("watch"))
    if old_h == new_h:
        return Plan("unaffected")
    if src.get("sha256") != old_h:
        return Plan("left-alone")
    return Plan("move", new_h)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--write", action="store_true")
    ap.add_argument("--raw-dir", default=os.environ.get("RAW_SNAPSHOT_DIR"))
    args = ap.parse_args()
    raw_dir = pathlib.Path(args.raw_dir) if args.raw_dir else None
    if raw_dir is None or not raw_dir.is_dir():
        print("set RAW_SNAPSHOT_DIR to a checkout that holds the raw files", file=sys.stderr)
        return 2
    moved, left = [], []
    for group in sorted((ROOT / "_meta" / "sources").glob("*.yml")):
        text = group.read_text(encoding="utf-8")
        edited = text
        for src in yaml.safe_load(text).get("sources") or []:
            if not src.get("sha256"):
                continue
            raw_path = raw_dir / f"{src['id']}.{_format_for(src.get('url', ''), src.get('format'))}"
            if not raw_path.is_file():
                continue
            plan = plan_one(src, raw_path.read_bytes())
            if plan.action == "left-alone":
                left.append(src["id"])
            elif plan.action == "move":
                moved.append(src["id"])
                i = edited.index(f"- id: {src['id']}\n")
                j = edited.find("\n- id:", i + 1)
                j = len(edited) if j < 0 else j
                blk = edited[i:j]
                assert blk.count(src["sha256"]) == 1
                edited = edited[:i] + blk.replace(src["sha256"], plan.new) + edited[j:]
        if args.write and edited != text:
            group.write_text(edited, encoding="utf-8")
    print(f"{'moved' if args.write else 'would move'} {len(moved)}; left alone {len(left)}")
    for sid in left:
        print(f"  left alone (baseline is not the old hash of the held raw): {sid}")
    print("moved ids:", *moved)
    return 0


if __name__ == "__main__":
    sys.exit(main())
