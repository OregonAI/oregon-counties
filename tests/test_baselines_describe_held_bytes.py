"""OregonAI/oregon-counties#136: a manifest baseline is the detector hash of the bytes the
mirror holds (corpus-toolkit ADR-0016).

128 baselines were written by the change detector's seed on 2026-08-25 from the live page of
that day, not from the bytes ingested on 2026-07-31. Clackamas (101), Crook (11), Washington (4)
and Multnomah (3) therefore described a later version of the source than the text mirrored
here, and the drift detector compared live pages with the wrong thing. The nine Marion
baselines are a different case: raw-byte hashes of short pages that carry a per-fetch
Cloudflare token, not a later version of the source (they read changed on every run whatever
the baseline is; see CHANGELOG).

This checks, for every source whose raw bytes are held, that `sha256` is
`content_hash(raw, format, volatile_patterns, watch)`, the hash the detector computes. Raw files
are gitignored (hash-only policy); point RAW_SNAPSHOT_DIR at a checkout that holds them. Where
they are absent the test is skipped. Never restore them by re-fetching: that moves every baseline.
"""
from __future__ import annotations

import os
import pathlib

import pytest
import yaml

from corpus_toolkit import config as config_mod
from corpus_toolkit.repo import content_hash
from corpus_toolkit.sources.changes import _format_for

ROOT = pathlib.Path(__file__).resolve().parent.parent
SNAPSHOTS = pathlib.Path(os.environ.get("RAW_SNAPSHOT_DIR", ROOT / "_meta" / "snapshots"))
PATTERNS = config_mod.load(ROOT / "_meta" / "corpus.yml").volatile_patterns

# Re-ingested after the held raw file was written, so the held bytes are OLDER than the baseline
# and the baseline is correct: clackamas-code-title2 was re-ingested 2026-12-03 (#128) and its
# baseline written by that ingest; the raw of that fetch was not kept. On 2026-12-11 (#128) the
# same was done for jackson-code-ch1034, clackamas-code-title9, clackamas-code-appendixb and
# clackamas-land-use-zdo512, whose held text was out of date.
RAW_OLDER_THAN_BASELINE = {"clackamas-code-title2", "jackson-code-ch1034", "clackamas-code-title9",
                           "clackamas-code-appendixb", "clackamas-land-use-zdo512"}


def _sources():
    for group in sorted((ROOT / "_meta" / "sources").glob("*.yml")):
        for src in yaml.safe_load(group.read_text(encoding="utf-8")).get("sources") or []:
            yield group.stem, src


def _raw(s):
    return SNAPSHOTS / f"{s['id']}.{_format_for(s.get('url', ''), s.get('format'))}"


def test_every_baseline_with_held_raw_equals_the_detector_hash_of_it():
    held = [(g, s) for g, s in _sources()
            if s.get("sha256") and _raw(s).is_file()]
    if not held:
        pytest.skip("raw snapshots not held here; set RAW_SNAPSHOT_DIR")
    wrong = [f"{g}/{s['id']}" for g, s in held
             if s["id"] not in RAW_OLDER_THAN_BASELINE
             and content_hash(_raw(s).read_bytes(),
                              _format_for(s.get("url", ""), s.get("format")), PATTERNS, s.get("watch")) != s["sha256"]]
    assert not wrong, f"{len(wrong)} baseline(s) do not describe the held bytes: {wrong[:5]}"
