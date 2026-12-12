"""OregonAI/oregon-counties#139: the offline re-baseline that follows the Cloudflare-token pattern.

`src/rebaseline_cdn_token.py` recomputes a baseline from the held raw bytes, and only for a source
whose current baseline IS the hash of its held raw under the patterns WITHOUT the token pattern.
Any other source (a real pending change, a re-ingest from a newer page) is left alone and listed.
"""
from __future__ import annotations

from corpus_toolkit.repo import content_hash

from src import rebaseline_cdn_token as rb

SHORT = (b'<html><body><a href="https://h/cdn-cgi/content?id=AAA.bbb-1785559695.5-1.2.1.1-CCC" '
         b'style="display: none"></a><h1>Title 4 (Reserved)</h1></body></html>')
LONG = SHORT.replace(b"<h1>Title 4 (Reserved)</h1>", b"<p>" + b"Law text. " * 40 + b"</p>")


def _src(raw: bytes) -> dict:
    return {"id": "x", "url": "https://e/x", "format": "html",
            "sha256": content_hash(raw, "html", rb.OLD_PATTERNS)}


def test_old_patterns_are_the_corpus_patterns_without_the_token_pattern() -> None:
    assert len(rb.OLD_PATTERNS) == len(rb.NEW_PATTERNS) - 1
    assert not any(b"cdn-cgi" in p.pattern for p in rb.OLD_PATTERNS)
    assert sum(b"cdn-cgi" in p.pattern for p in rb.NEW_PATTERNS) == 1


def test_a_short_page_baseline_that_is_the_old_hash_of_its_held_raw_moves() -> None:
    plan = rb.plan_one(_src(SHORT), SHORT)
    assert plan.action == "move"
    assert plan.new == content_hash(SHORT, "html", rb.NEW_PATTERNS)
    assert plan.new != _src(SHORT)["sha256"]


def test_a_baseline_that_is_not_the_old_hash_of_the_held_raw_is_left_alone() -> None:
    other = SHORT.replace(b"Reserved", b"Amended")
    assert rb.plan_one(_src(other), SHORT).action == "left-alone"


def test_a_long_page_is_unaffected_because_its_text_hash_never_saw_the_token() -> None:
    assert rb.plan_one(_src(LONG), LONG).action == "unaffected"
