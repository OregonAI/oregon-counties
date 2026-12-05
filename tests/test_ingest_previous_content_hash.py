"""Ingest adopts `record_snapshot(previous_content_hash=)` (corpus-toolkit v1.40.0, #241).

This corpus keeps no raw files (snapshot_policy: hash-only): what it holds for a source is the
manifest `sha256` (the detector hash, `content_hash`) and the committed `<id>.txt`. Before the
argument existed, a checkout with no raw file made `fresh` True on every ingest, so `retrieved`
advanced and the text was rewritten for pages that had not changed.

Seam: `ingest_county`, the corpus's own entry point, over the REAL `Fetcher`, `record_snapshot`
and `write_document`. Only the network is replaced (httpx.MockTransport). Nothing here touches a
county host.
"""
from __future__ import annotations

import dataclasses
import pathlib
import time

import httpx
import pytest
import yaml

from corpus_toolkit import config as config_mod
from corpus_toolkit.repo import content_hash, parse_frontmatter
from corpus_toolkit.sources.fetch import Fetcher
from src import ingest_counties as ic

ROOT = pathlib.Path(__file__).resolve().parent.parent
CFG = config_mod.load(ROOT / "_meta" / "corpus.yml")
SID, SLUG, URL = "clackamas-code-title2", "clackamas", "https://example.invalid/code/title2"
OLD_DATE = "2026-07-31"


def page(words: str, extra: bytes = b"") -> bytes:
    return (b"<html><body>" + extra + b"<main><p>" + (words.encode() + b" ") * 20
            + b"</p></main></body></html>")


OLD = page("Section 2.05.050 Classification Plan.")
NEW = page("Section 2.05.050 Trainee Classifications.")
OLD_WITH_COMMENT = page("Section 2.05.050 Classification Plan.", b"<!-- built 2026-12-05 -->")


class Env:
    def __init__(self, tmp_path, monkeypatch, sha: str):
        self.sources, self.snaps = tmp_path / "sources", tmp_path / "snaps"
        self.counties = tmp_path / "counties"
        self.sources.mkdir(), self.snaps.mkdir()
        self.served = OLD
        self.requests = 0
        self.manifest = self.sources / f"{SLUG}.yml"
        self.manifest.write_text(yaml.safe_dump({
            "crawl": {"decision": "proceed"},
            "sources": [{"id": SID, "url": URL, "family": "code", "format": "html",
                         "sha256": sha, "title": "Title2"}]}))
        self.cfg = dataclasses.replace(CFG, snapshot_dir=self.snaps,
                                       source_manifest_path=self.sources)

        def handler(request):
            self.requests += 1
            return httpx.Response(200, content=self.served,
                                  headers={"content-type": "text/html"})

        fetcher = Fetcher(self.cfg, transport=httpx.MockTransport(handler), min_interval=0,
                          sleep=lambda s: None)
        monkeypatch.setattr(ic, "SOURCES", self.sources)
        monkeypatch.setattr(ic, "SNAPSHOTS", self.snaps)
        monkeypatch.setattr(ic, "COUNTIES", self.counties)
        monkeypatch.setattr(ic.fetch, "FETCHER", fetcher)

    @property
    def doc(self) -> pathlib.Path:
        return self.counties / f"{SLUG}-county" / "code" / f"{SID}.md"

    @property
    def txt(self) -> pathlib.Path:
        return self.snaps / f"{SID}.txt"

    def sha(self) -> str:
        return yaml.safe_load(self.manifest.read_text())["sources"][0]["sha256"]

    def fm(self) -> dict:
        return parse_frontmatter(self.doc)[0]

    def ingest(self, refetch: bool = True, profile=None) -> int:
        return ic.ingest_county(SLUG, self.cfg, refetch=refetch, profile=profile)

    def as_checked_out(self, retrieved: str = OLD_DATE) -> None:
        """The state of a fresh clone: document, `.txt` and manifest hash committed, no raw file."""
        for raw in self.snaps.glob(f"{SID}.html"):
            raw.unlink()
        self.doc.write_text(self.doc.read_text().replace(self.fm()["retrieved"], retrieved))


@pytest.fixture
def env(tmp_path, monkeypatch):
    """A source ingested once from OLD, then checked out clean (no raw file)."""
    e = Env(tmp_path, monkeypatch, sha="")
    e.served = OLD
    assert e.ingest() == 0
    e.as_checked_out()
    return e


def test_the_stored_baseline_is_the_detector_hash(env) -> None:
    """What ingest stores for a source is `content_hash` of the bytes under this corpus's
    volatile_patterns -- the kind `previous_content_hash` takes. (For an HTML page whose
    extracted text is the detector's own text it also equals `source_sha256`; that overlap is
    what `test_baseline_that_equals_the_text_hash_is_not_passed` is about.)"""
    assert env.sha() == content_hash(OLD, "html", CFG.volatile_patterns)


def test_identical_bytes_with_no_raw_file_move_nothing(env) -> None:
    before = (env.doc.read_bytes(), env.txt.read_bytes(), env.manifest.read_bytes())
    assert env.ingest() == 0
    assert env.requests == 2                       # it did fetch; nothing came of it
    assert env.fm()["retrieved"] == OLD_DATE
    assert (env.doc.read_bytes(), env.txt.read_bytes(), env.manifest.read_bytes()) == before


def test_changed_bytes_with_no_raw_file_advance_and_replace_the_text(env) -> None:
    env.served = NEW
    assert env.ingest() == 0
    fm = env.fm()
    assert fm["retrieved"] == time.strftime("%Y-%m-%d") != OLD_DATE
    assert "Trainee Classifications" in env.txt.read_text() and "Classification Plan" not in env.txt.read_text()
    assert "Trainee Classifications" in env.doc.read_text()
    assert env.sha() == content_hash(NEW, "html", CFG.volatile_patterns)
    from corpus_toolkit.sources.snapshots import hash_snapshot
    assert fm["source_sha256"] == hash_snapshot(SID, "html", env.snaps)


def test_markup_only_change_the_detector_ignores_is_not_a_new_retrieval(env) -> None:
    env.served = OLD_WITH_COMMENT
    assert OLD_WITH_COMMENT != OLD
    assert content_hash(OLD_WITH_COMMENT, "html", CFG.volatile_patterns) == env.sha()
    before = (env.doc.read_bytes(), env.txt.read_bytes(), env.manifest.read_bytes())
    assert env.ingest() == 0
    assert env.fm()["retrieved"] == OLD_DATE
    assert (env.doc.read_bytes(), env.txt.read_bytes(), env.manifest.read_bytes()) == before


def test_clackamas_footer_change_is_not_a_new_retrieval(tmp_path, monkeypatch) -> None:
    """The volatile_patterns added 2026-12-03 apply on the ingest path too."""
    fixture = (ROOT / "tests/fixtures/clackamas/code-foreward.2026-07-31.html").read_bytes()
    footer = next(p for p in CFG.volatile_patterns if b"ELECTED OFFICIALS" in p.pattern)
    block = footer.search(fixture).group(0)
    changed = fixture.replace(block, block.replace(b'<div class="field-content">',
                                                   b'<div class="field-content">New Sheriff '))
    assert changed != fixture and content_hash(changed, "html", CFG.volatile_patterns) == \
        content_hash(fixture, "html", CFG.volatile_patterns)
    e = Env(tmp_path, monkeypatch, sha="")
    e.served = fixture
    assert e.ingest() == 0
    e.as_checked_out()
    e.served = changed
    assert e.ingest() == 0
    assert e.fm()["retrieved"] == OLD_DATE


def test_first_fetch_is_a_retrieval(tmp_path, monkeypatch) -> None:
    e = Env(tmp_path, monkeypatch, sha="")
    assert e.ingest(refetch=False) == 0
    assert e.fm()["retrieved"] == time.strftime("%Y-%m-%d")
    assert "Classification Plan" in e.txt.read_text()
    assert e.sha() == content_hash(OLD, "html", CFG.volatile_patterns)


def test_no_recorded_baseline_still_replaces_a_stale_text(tmp_path, monkeypatch) -> None:
    """Seven sources have an empty `sha256`. With nothing to compare, the old clean-up stands."""
    e = Env(tmp_path, monkeypatch, sha="")
    e.served = OLD
    assert e.ingest() == 0
    e.as_checked_out()
    e.manifest.write_text(e.manifest.read_text().replace(e.sha(), "''"))
    assert e.sha() == ""
    e.served = NEW
    assert e.ingest() == 0
    assert "Trainee Classifications" in e.txt.read_text()
    assert e.fm()["retrieved"] == time.strftime("%Y-%m-%d")


def test_baseline_that_equals_the_text_hash_is_not_passed(tmp_path, monkeypatch) -> None:
    """126 committed sources have a manifest `sha256` equal to the document's `source_sha256`,
    so the kind cannot be told from the plain one. `record_snapshot` raises on that value when
    the detector hash moved and the extracted text did not; ingest must not pass it."""
    text = ("Section 2.05.050 Classification Plan. " * 20).strip()
    extract = lambda raw, fmt, src: (text, {"chars": len(text)})          # noqa: E731
    profile = {"_module": type("M", (), {"extract": staticmethod(extract)})}
    e = Env(tmp_path, monkeypatch, sha="")
    e.served = OLD
    assert e.ingest(profile=profile) == 0
    e.as_checked_out()
    text_hash = e.fm()["source_sha256"]
    e.manifest.write_text(e.manifest.read_text().replace(e.sha(), text_hash))
    e.served = page("Section 2.05.050 Classification Plan.", b"<p>Menu Home Contact</p>")
    assert content_hash(e.served, "html", CFG.volatile_patterns) != text_hash
    assert e.ingest(profile=profile) == 0                                   # no ValueError
