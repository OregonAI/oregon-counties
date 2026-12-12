"""OregonAI/oregon-counties#128: the offline re-baseline that follows the extended events pattern.

Widening a volatile pattern moves the detector hash of every page it now matches, so the manifest
baselines of those pages must move with it. `src/rebaseline_more_events.py` recomputes them from
the held raw bytes, and only for a source whose current baseline IS the hash of its held raw under
the OLD patterns; a source whose baseline is anything else (a real pending change, a re-ingest
from a newer page) is left alone and listed. These tests pin that guard on synthetic pages.
"""
from __future__ import annotations

import pathlib

from corpus_toolkit.repo import content_hash

from src import rebaseline_more_events as rb

WIDGET = (b'<h3><a href="/events?dept=1">Related Events</a></h3><table><tr><td>Hearing</td></tr>'
          b'</table>')
LINK = b'</div><div class="more-link form-group"><a href="/events/9">more events</a></div>'
PAGE = b"<section><p>Section 1. Law text here.</p>" + WIDGET + LINK + b"</section>"


def _h(raw: bytes, patterns) -> str:
    return content_hash(raw, "html", patterns)


def _src(raw: bytes) -> dict:
    return {"id": "x", "url": "https://e/x", "format": "html", "sha256": _h(raw, rb.OLD_PATTERNS)}


def test_the_new_patterns_hash_the_page_differently_from_the_old_ones() -> None:
    assert _h(PAGE, rb.OLD_PATTERNS) != _h(PAGE, rb.NEW_PATTERNS)


def test_a_baseline_that_is_the_old_hash_of_the_held_raw_moves_to_the_new_hash() -> None:
    plan = rb.plan_one(_src(PAGE), PAGE)
    assert plan.action == "move"
    assert plan.new == _h(PAGE, rb.NEW_PATTERNS)


def test_a_baseline_that_is_not_the_old_hash_of_the_held_raw_is_left_alone() -> None:
    # A real pending change: the baseline came from a different page than the held raw.
    other = PAGE.replace(b"Law text here.", b"Law text amended.")
    src = _src(other)
    assert rb.plan_one(src, PAGE).action == "left-alone"


def test_a_page_the_patterns_do_not_touch_is_unaffected() -> None:
    plain = b"<section><p>Section 1. Law text here.</p></section>"
    assert rb.plan_one(_src(plain), plain).action == "unaffected"


def test_old_patterns_are_the_corpus_patterns_minus_the_more_events_tail() -> None:
    new_events = [p.pattern for p in rb.NEW_PATTERNS if b"Related Events" in p.pattern][0]
    old_events = [p.pattern for p in rb.OLD_PATTERNS if b"Related Events" in p.pattern][0]
    assert new_events.startswith(old_events) and b"more events" in new_events
    assert b"more events" not in old_events
    assert len(rb.OLD_PATTERNS) == len(rb.NEW_PATTERNS) == 3  # footer, events, Cloudflare token (#139)
