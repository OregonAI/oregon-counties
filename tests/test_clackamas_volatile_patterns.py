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
policy); they run after `python3 src/ingest_counties.py --only <county> --refetch` and are
skipped, loudly, where the raw files are absent.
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
    assert len(PATTERNS) == 2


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
    assert removed.endswith("</tbody>\n</table>")
    assert removed.count("<table") == 1
    kept = _text(normalize_volatile(raw, PATTERNS))
    assert "Related Events" not in kept and "Hearings Officer" not in kept
    # The code text around it is untouched.
    assert _text(raw).count("Hearings Officer") > kept.count("Hearings Officer")
    assert "more events" in kept
    assert len(raw) - len(normalize_volatile(raw, PATTERNS)) == len(hits[0]) + sum(
        len(h) for h in FOOTER_RE.findall(raw))


def test_a_new_hearing_calendar_does_not_change_the_hash() -> None:
    raw = _raw(EVENTS_PAGE)
    changed = raw.replace(b"Z0437-25 and Z0438-25 - Aug. 4, 2026",
                          b"Z0347-26 - Dec. 10, 2026")
    assert changed != raw
    assert content_hash(raw, "html") != content_hash(changed, "html")
    assert content_hash(raw, "html", PATTERNS) == content_hash(changed, "html", PATTERNS)


def test_an_amended_section_still_changes_the_hash() -> None:
    # The point of narrow patterns: real code text stays visible to change detection.
    raw = _raw(EVENTS_PAGE)
    marker = re.search(rb"<p>([A-Za-z][^<]{60,})</p>", raw)
    assert marker, "fixture has no body paragraph to amend"
    changed = raw.replace(marker.group(0),
                          marker.group(0).replace(b"</p>", b" Amended by Ord. 99-2026.</p>"), 1)
    assert changed != raw
    assert content_hash(raw, "html", PATTERNS) != content_hash(changed, "html", PATTERNS)


needs_raw = pytest.mark.skipif(
    len(_snapshots("clackamas-")) != 102,
    reason="raw Clackamas HTML snapshots are gitignored; run "
           "`python3 src/ingest_counties.py --only clackamas --refetch` to restore them")


@needs_raw
def test_every_clackamas_page_has_the_footer_and_91_have_the_events_widget() -> None:
    pages = _snapshots("clackamas-")
    assert sum(len(FOOTER_RE.findall(_raw(p))) == 1 for p in pages) == 102
    assert sum(len(EVENTS_RE.findall(_raw(p))) == 1 for p in pages) == 91
    assert sum(bool(EVENTS_RE.search(_raw(p))) for p in pages
               if "Related Events" not in _raw(p).decode()) == 0


@needs_raw
def test_no_other_county_html_or_xml_source_matches_either_pattern() -> None:
    others = _snapshots("clackamas-", other=True)
    assert others, "no non-Clackamas HTML/XML snapshots present to test against"
    matched = [p.name for p in others
               if any(pat.search(_raw(p)) for pat in (FOOTER_RE, EVENTS_RE))]
    assert matched == []


def test_patterns_come_from_the_manifest_not_a_second_copy() -> None:
    declared = yaml.safe_load((ROOT / "_meta" / "corpus.yml").read_text())["volatile_patterns"]
    assert [p.pattern.decode() for p in PATTERNS] == declared
