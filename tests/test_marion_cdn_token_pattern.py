"""OregonAI/oregon-counties#139: Marion's short pages carry a per-fetch Cloudflare token.

Code Publishing sits behind Cloudflare, which injects `<a href=".../cdn-cgi/content?id=TOKEN"
style="display: none">` into each page it serves. TOKEN is new on every fetch (a random part, a
timestamp and a second random part, 113-114 characters). Nine Marion pages extract to under the
detector's 200-character text floor, so the toolkit hashes their raw bytes and the token made
each read as changed on every run. The 15 other held Marion pages and the 14 Lake pages that
carry the token extract to more than 200 characters, so the text path ignores it already.

What this pins:
  (i)   the pattern removes the token and leaves the rest of the anchor (and the page) alone;
  (ii)  two fetches that differ only by token hash the same; a real edit still changes the hash;
  (iii) over the held raw files it touches 24 Marion and 14 Lake pages and no other county, and
        it moves the hash of exactly the nine pages the issue names;
  (iv)  those nine manifest baselines are the detector hash of their held bytes.
(iii) and (iv) need the raw snapshots (gitignored); where absent they are skipped. Never restore
them by re-fetching: that moves every baseline.
"""
from __future__ import annotations

import os
import pathlib
import re

import pytest
import yaml

from corpus_toolkit import config as config_mod
from corpus_toolkit.html_to_text import html_to_text
from corpus_toolkit.repo import content_hash, normalize_volatile
from corpus_toolkit.sources.changes import _format_for

ROOT = pathlib.Path(__file__).resolve().parent.parent
SNAPSHOTS = pathlib.Path(os.environ.get("RAW_SNAPSHOT_DIR", ROOT / "_meta" / "snapshots"))
PAGE = ROOT / "tests" / "fixtures" / "marion" / "code-marioncounty04.2026-07-31.html"

PATTERNS = config_mod.load(ROOT / "_meta" / "corpus.yml").volatile_patterns
TOKEN_RE = next((p for p in PATTERNS if b"cdn-cgi" in p.pattern), None)

NINE = {"marion-code-marioncountynt", "marion-code-marioncounty01", "marion-code-marioncounty04",
        "marion-code-marioncounty06", "marion-code-marioncounty07", "marion-code-marioncounty12",
        "marion-code-marioncounty13", "marion-code-marioncounty14",
        "marion-land-use-marioncompnt"}
PREFIX = b"/cdn-cgi/content?id="


def _raw() -> bytes:
    return PAGE.read_bytes()


def _token(raw: bytes) -> bytes:
    return re.search(rb"/cdn-cgi/content\?id=([^\"]+)", raw).group(1)


def _refetched(raw: bytes) -> bytes:
    """The same page fetched again: only the token differs."""
    return raw.replace(_token(raw), b"Zm9vYmFy.other-1785999999.1234567-1.2.1.1-bm90aGVy")


def test_the_corpus_declares_the_token_pattern() -> None:
    assert TOKEN_RE is not None
    assert len(PATTERNS) == 3


def test_the_fixture_is_under_the_text_floor_and_carries_the_token() -> None:
    raw = _raw()
    assert len(raw) < 3200 and PREFIX in raw
    assert len(re.sub(r"\s+", " ", html_to_text(raw)).strip()) < 200


def test_the_pattern_removes_exactly_the_token_and_keeps_the_prefix() -> None:
    raw = _raw()
    hits = TOKEN_RE.findall(raw)
    assert hits == [_token(raw)]
    out = normalize_volatile(raw, PATTERNS)
    assert out == raw.replace(_token(raw), b"")
    assert PREFIX + b'" aria-hidden="true"' in out


def test_two_fetches_that_differ_only_by_token_hash_the_same() -> None:
    raw = _raw()
    again = _refetched(raw)
    assert again != raw
    assert content_hash(raw, "xml") != content_hash(again, "xml")
    assert content_hash(raw, "xml", PATTERNS) == content_hash(again, "xml", PATTERNS)


def test_a_real_edit_to_the_page_still_changes_the_hash() -> None:
    raw = _raw()
    edited = raw.replace(b"Title 4<br />(Reserved)", b"Title 4<br />Animals")
    assert edited != raw
    assert content_hash(raw, "xml", PATTERNS) != content_hash(edited, "xml", PATTERNS)
    # ...and a different link target in the page is not mistaken for the token.
    moved = raw.replace(b'href="../MarionCounty05/MarionCounty05.html"',
                        b'href="../MarionCounty06/MarionCounty06.html"')
    assert content_hash(raw, "xml", PATTERNS) != content_hash(moved, "xml", PATTERNS)


def test_a_different_cdn_cgi_path_is_not_removed() -> None:
    page = b'<a href="/cdn-cgi/challenge-platform/scripts/jsd/main.js?id=abc">x</a>'
    assert normalize_volatile(page, PATTERNS) == page


def test_the_token_stops_at_the_closing_quote() -> None:
    page = b'<a href="https://h/cdn-cgi/content?id=AbC.d_e-1.2" rel="x">t</a>'
    assert normalize_volatile(page, PATTERNS) == b'<a href="https://h/cdn-cgi/content?id=" rel="x">t</a>'


def test_the_token_stops_at_a_single_closing_quote() -> None:
    page = b"<a href='https://h/cdn-cgi/content?id=AbC.d_e-1.2' rel='x'>t</a>"
    assert normalize_volatile(page, PATTERNS) == b"<a href='https://h/cdn-cgi/content?id=' rel='x'>t</a>"


def _sources():
    for group in sorted((ROOT / "_meta" / "sources").glob("*.yml")):
        for src in yaml.safe_load(group.read_text(encoding="utf-8")).get("sources") or []:
            yield group.stem, src


def _held(src) -> pathlib.Path:
    return SNAPSHOTS / f"{src['id']}.{_format_for(src.get('url', ''), src.get('format'))}"


_needs_raw = pytest.mark.skipif(
    not (SNAPSHOTS / "marion-code-marioncounty04.xml").is_file(),
    reason="raw snapshots are gitignored; set RAW_SNAPSHOT_DIR (do not re-fetch to restore them)")


@_needs_raw
def test_it_touches_marion_and_lake_only_and_moves_exactly_the_nine_hashes() -> None:
    old = [p for p in PATTERNS if p is not TOKEN_RE]
    touched: dict[str, int] = {}
    moved: set[str] = set()
    for group, src in _sources():
        fmt = _format_for(src.get("url", ""), src.get("format"))
        path = _held(src)
        if fmt not in ("html", "xml") or not path.is_file():
            continue
        raw = path.read_bytes()
        if TOKEN_RE.search(raw):
            touched[group] = touched.get(group, 0) + 1
        if (content_hash(raw, fmt, old, src.get("watch"))
                != content_hash(raw, fmt, PATTERNS, src.get("watch"))):
            moved.add(src["id"])
    assert touched == {"marion": 24, "lake": 14}
    assert moved == NINE


@_needs_raw
def test_every_held_token_is_113_or_114_characters_of_one_alphabet() -> None:
    tokens = [m for p in [*SNAPSHOTS.glob("*.xml"), *SNAPSHOTS.glob("*.html")] for m in TOKEN_RE.findall(p.read_bytes())]
    assert tokens and {len(t) for t in tokens} == {113, 114}
    assert all(re.fullmatch(rb"[A-Za-z0-9._-]+", t) for t in tokens)


@_needs_raw
def test_the_nine_baselines_are_the_detector_hash_of_their_held_bytes() -> None:
    rows = {s["id"]: s for _, s in _sources() if s["id"] in NINE}
    assert set(rows) == NINE
    for sid, src in rows.items():
        fmt = _format_for(src.get("url", ""), src.get("format"))
        assert src["sha256"] == content_hash(_held(src).read_bytes(), fmt, PATTERNS,
                                             src.get("watch")), sid
