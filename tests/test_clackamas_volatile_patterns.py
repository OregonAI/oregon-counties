"""OregonAI/oregon-counties#128: Clackamas page furniture must not read as a code change.

On 2026-12-02 all 102 Clackamas sources showed as changed. Two blocks of site furniture, neither
of them code text, accounted for it: the footer's "ELECTED OFFICIALS" list (the sheriff changed)
and the "Related Events" hearing calendar on the 91 land-use pages. The toolkit hashes the RAW
HTML bytes after stripping `volatile_patterns`, so the two patterns in `_meta/corpus.yml` are what
keep those blocks out of change detection.

What this pins:
  (i)   each pattern matches its block on every Clackamas page that has it;
  (ii)  it removes exactly that block (a changed name or a changed calendar hashes the same,
        a changed section of code still hashes differently);
  (iii) it matches no HTML/XML source of any other county, because the setting is corpus-wide.

Two real Clackamas pages are committed under tests/fixtures/ so (i) and (ii) always run.
(i) and (iii) over the whole corpus need the raw snapshots, which are gitignored (hash-only
policy). Point RAW_SNAPSHOT_DIR at a checkout that holds them; where they are absent these
tests are skipped. Never restore them by re-fetching: that moves every baseline.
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

ROOT = pathlib.Path(__file__).resolve().parent.parent
FIXTURES = ROOT / "tests" / "fixtures" / "clackamas"
# RAW_SNAPSHOT_DIR lets the corpus-wide checks run against raw HTML kept outside the worktree.
SNAPSHOTS = pathlib.Path(os.environ.get("RAW_SNAPSHOT_DIR", ROOT / "_meta" / "snapshots"))

FOOTER_PAGE = FIXTURES / "code-foreward.2026-07-31.html"
EVENTS_PAGE = FIXTURES / "land-use-zdo1001.2026-07-31.html"

CONFIG = config_mod.load(ROOT / "_meta" / "corpus.yml")
PATTERNS = CONFIG.volatile_patterns
FOOTER_RE = next((p for p in PATTERNS if b"ELECTED OFFICIALS" in p.pattern), None)
EVENTS_RE = next((p for p in PATTERNS if b"Related Events" in p.pattern), None)


def _raw(path: pathlib.Path) -> bytes:
    return path.read_bytes()


def _text(raw: bytes) -> str:
    return re.sub(r"\s+", " ", html_to_text(raw)).strip()


def _snapshots(prefix: str | None = None, *, other: bool = False) -> list[pathlib.Path]:
    files = sorted([*SNAPSHOTS.glob("*.html"), *SNAPSHOTS.glob("*.xml")])
    if prefix is None:
        return files
    return [f for f in files if f.name.startswith(prefix) != other]


def test_the_corpus_declares_exactly_the_two_clackamas_patterns() -> None:
    assert FOOTER_RE is not None and EVENTS_RE is not None
    # The third pattern is the Cloudflare token (#139), pinned in test_marion_cdn_token_pattern.py.
    assert len(PATTERNS) == 3
    assert [p for p in PATTERNS if p not in (FOOTER_RE, EVENTS_RE)] == [
        p for p in PATTERNS if b"cdn-cgi" in p.pattern]


def test_footer_pattern_removes_exactly_the_elected_officials_list() -> None:
    raw = _raw(FOOTER_PAGE)
    hits = FOOTER_RE.findall(raw)
    assert len(hits) == 1
    removed = hits[0].decode()
    assert removed.startswith("<h4>ELECTED OFFICIALS</h4>")
    assert removed.endswith("Treasurer Brian Nava</a></p></div>")
    assert "Sheriff Angela Brandenburg" in removed
    # Nothing outside the block went: the rest of the footer is still there.
    kept = _text(normalize_volatile(raw, PATTERNS))
    assert "Sheriff" not in kept and "Brandenburg" not in kept
    assert "Public Records Request" in kept and "Accessibility Statement" in kept
    assert len(raw) - len(normalize_volatile(raw, PATTERNS)) == len(hits[0])


def test_a_new_sheriff_does_not_change_the_hash() -> None:
    raw = _raw(FOOTER_PAGE)
    changed = raw.replace(b"Sheriff Angela Brandenburg", b"Sheriff James Rhodes")
    assert changed != raw
    assert content_hash(raw, "html") != content_hash(changed, "html")
    assert content_hash(raw, "html", PATTERNS) == content_hash(changed, "html", PATTERNS)


def test_events_pattern_removes_exactly_the_related_events_widget() -> None:
    raw = _raw(EVENTS_PAGE)
    hits = EVENTS_RE.findall(raw)
    assert len(hits) == 1
    removed = hits[0].decode()
    assert removed.startswith('<h3><a href="/events?dept=')
    # The block runs through the "more events" link that closes the widget (#128 follow-up).
    assert removed.endswith('<a href="/events/486">more events</a></div>')
    assert removed.count("<table") == 1
    assert len(removed) == 4395
    kept = _text(normalize_volatile(raw, PATTERNS))
    assert "Related Events" not in kept and "Hearings Officer" not in kept
    # The code text around it is untouched.
    assert _text(raw).count("Hearings Officer") > kept.count("Hearings Officer")
    assert "more events" not in kept
    assert len(raw) - len(normalize_volatile(raw, PATTERNS)) == len(hits[0]) + sum(
        len(h) for h in FOOTER_RE.findall(raw))


def test_a_new_hearing_calendar_does_not_change_the_hash() -> None:
    raw = _raw(EVENTS_PAGE)
    changed = raw.replace(b"Z0437-25 and Z0438-25 - Aug. 4, 2026",
                          b"Z0347-26 - Dec. 10, 2026")
    assert changed != raw
    assert content_hash(raw, "html") != content_hash(changed, "html")
    assert content_hash(raw, "html", PATTERNS) == content_hash(changed, "html", PATTERNS)


def test_a_page_whose_calendar_has_emptied_hashes_like_the_page_that_had_one() -> None:
    """Once no hearing is listed, the county drops the whole Related Events block, link
    included. The page with the block removed must hash like the page with it (found on fresh
    zdo512 and zdo1004, 2026-12-11: the link text alone read as a change)."""
    raw = _raw(EVENTS_PAGE)
    block = EVENTS_RE.search(raw).group(0)
    emptied = raw.replace(block, b"")
    assert emptied != raw and b"more events" not in emptied
    assert content_hash(raw, "html") != content_hash(emptied, "html")
    assert content_hash(raw, "html", PATTERNS) == content_hash(emptied, "html", PATTERNS)


def test_a_different_link_after_the_widget_is_not_removed() -> None:
    raw = _raw(EVENTS_PAGE)
    block = EVENTS_RE.search(raw).group(0)
    other = block.replace(b'<a href="/events/486">more events</a>', b'<a href="/news/1">more news</a>')
    page = raw.replace(block, other)
    assert b"more news" in normalize_volatile(page, PATTERNS)


def test_an_amended_section_still_changes_the_hash() -> None:
    # The point of narrow patterns: real code text stays visible to change detection.
    raw = _raw(EVENTS_PAGE)
    marker = re.search(rb"<p>([A-Za-z][^<]{60,})</p>", raw)
    assert marker, "fixture has no body paragraph to amend"
    changed = raw.replace(marker.group(0),
                          marker.group(0).replace(b"</p>", b" Amended by Ord. 99-2026.</p>"), 1)
    assert changed != raw
    assert content_hash(raw, "html", PATTERNS) != content_hash(changed, "html", PATTERNS)


# --- Bounding: a page that lacks the closing markup must not lose code text ------------------
# Review of #128, finding 5. The patterns are forward-only, so they cannot reach back into the
# code body, but a widget missing its `</table>` or a block missing its `</section>` used to let
# the tempered dot run on into the next `field-content` div or `<table>` inside the code
# `<article>`. `<article` / `</article>` now stop it. Each case lists text that must survive.
LAW_DIV = b'<div class="field-content"><p>Section 1.01 Text of law.</p></div>'
LAW_TABLE = b"<table><tr><td>Sec 2 law text</td></tr></table>"
EVENTS_H = b'<h3><a href="/events?dept=1">Related Events</a></h3>'


def _adversarial() -> dict[str, tuple[bytes, list[str], str]]:
    """name -> (page, text that must survive, which pattern it targets: 'footer' or 'events')."""
    return {
        "A footer, no field-content div before </section>": (
            b"<section><h4>ELECTED OFFICIALS</h4><p>names</p></section><article>"
            + LAW_DIV + b"</article>", ["Section 1.01 Text of law."], "footer"),
        "B footer, </section> missing, code field-content div after": (
            b"<div><h4>ELECTED OFFICIALS</h4><p>names</p></div><article>"
            + LAW_DIV + b"</article>", ["Section 1.01 Text of law."], "footer"),
        "C events, no </table>, code table later in the same section": (
            b"<section>" + EVENTS_H + b"<p>No events</p><article>" + LAW_TABLE
            + b"</article></section>", ["Sec 2 law text"], "events"),
        "D events, no </table> and no </section>": (
            b"<div>" + EVENTS_H + b"<p>No events</p></div><article>" + LAW_TABLE
            + b"</article>", ["Sec 2 law text"], "events"),
        "G events, complete widget, a second table follows in the same section": (
            b"<section>" + EVENTS_H + b"<table><tr><td>event</td></tr></table>"
            b"<p>Keep this paragraph.</p>" + LAW_TABLE + b"</section>",
            ["Keep this paragraph.", "Sec 2 law text"], "events"),
        "H footer, complete block, a second field-content div follows in the same section": (
            b'<section><h4>ELECTED OFFICIALS</h4><div class="field-content"><p>names</p></div>'
            b'<p>Keep this paragraph.</p>' + LAW_DIV + b"</section>",
            ["Keep this paragraph.", "Section 1.01 Text of law."], "footer"),
    }


def _survivors_intact(pattern: re.Pattern, kind: str) -> bool:
    for page, keep, target in _adversarial().values():
        if target != kind:
            continue
        text = _text(normalize_volatile(page, [pattern]))
        if not all(k in text for k in keep):
            return False
    return True


def test_a_block_missing_its_closing_markup_cannot_swallow_code_text() -> None:
    for name, (page, keep, kind) in _adversarial().items():
        text = _text(normalize_volatile(page, PATTERNS))
        for k in keep:
            assert k in text, f"{name} ({kind}): lost {k!r}"


def test_complete_blocks_are_still_removed_in_the_adversarial_shapes() -> None:
    names, tail = (b"<h4>ELECTED OFFICIALS</h4>" b'<div class="field-content"><p>Sheriff X</p></div>'), b"</section>"
    assert b"Sheriff X" not in normalize_volatile(b"<section>" + names + tail, PATTERNS)
    widget = EVENTS_H + b"<table><tr><td>Hearing Y</td></tr></table>"
    assert b"Hearing Y" not in normalize_volatile(b"<section>" + widget + tail, PATTERNS)


@pytest.mark.parametrize("kind", ["footer", "events"])
def test_the_real_pattern_passes_and_untempered_or_greedy_mutants_fail(kind: str) -> None:
    """The bounding is only pinned if a pattern that lost it would fail these pages."""
    real = FOOTER_RE if kind == "footer" else EVENTS_RE
    src = real.pattern.decode()
    token = r"(?:(?!</section>|</?article).)"
    assert token in src, "the tempered token is gone: the pattern is no longer bounded"
    assert _survivors_intact(real, kind)
    untempered = re.compile(src.replace(token, ".").encode(), re.S)
    greedy = re.compile(src.replace("*?", "*").encode(), re.S)
    assert "*?" in src and untempered.pattern != real.pattern
    assert not _survivors_intact(untempered, kind), "untempered mutant would pass"
    assert not _survivors_intact(greedy, kind), "greedy mutant would pass"


_SKIP_REASON = ("raw HTML/XML snapshots are gitignored; set RAW_SNAPSHOT_DIR to a checkout "
                "that holds them (do not re-fetch to restore them)")
needs_raw = pytest.mark.skipif(len(_snapshots("clackamas-")) != 102, reason=_SKIP_REASON)
needs_all_raw = pytest.mark.skipif(
    len(_snapshots("clackamas-")) != 102 or len(_snapshots("clackamas-", other=True)) != 91,
    reason=_SKIP_REASON + "; the 91 non-Clackamas files are needed too")


@needs_raw
def test_every_clackamas_page_has_the_footer_and_91_have_the_events_widget() -> None:
    pages = _snapshots("clackamas-")
    assert sum(len(FOOTER_RE.findall(_raw(p))) == 1 for p in pages) == 102
    assert sum(len(EVENTS_RE.findall(_raw(p))) == 1 for p in pages) == 91
    assert {len(EVENTS_RE.search(_raw(p)).group(0)) for p in pages if EVENTS_RE.search(_raw(p))} == {4395}
    assert not any(b"more events" in normalize_volatile(_raw(p), PATTERNS) for p in pages)
    assert sum(bool(EVENTS_RE.search(_raw(p))) for p in pages
               if "Related Events" not in _raw(p).decode()) == 0


@needs_all_raw
def test_no_other_county_html_or_xml_source_matches_either_pattern() -> None:
    others = _snapshots("clackamas-", other=True)
    matched = [p.name for p in others
               if any(pat.search(_raw(p)) for pat in (FOOTER_RE, EVENTS_RE))]
    assert matched == []


def test_patterns_come_from_the_manifest_not_a_second_copy() -> None:
    declared = yaml.safe_load((ROOT / "_meta" / "corpus.yml").read_text())["volatile_patterns"]
    assert [p.pattern.decode() for p in PATTERNS] == declared
