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
import hashlib
import pathlib
import time

import httpx
import pytest
import yaml

from corpus_toolkit import config as config_mod
from corpus_toolkit.repo import content_hash, extract_fulltext, normalize_ws, parse_frontmatter
from corpus_toolkit.sources.fetch import Fetcher
from src import extract, ingest_counties as ic

ROOT = pathlib.Path(__file__).resolve().parent.parent
CFG = config_mod.load(ROOT / "_meta" / "corpus.yml")
SID, SLUG, URL = "clackamas-code-title2", "clackamas", "https://example.invalid/code/title2"
OLD_DATE = "2026-07-31"
TODAY = time.strftime("%Y-%m-%d")


def page(words: str, extra: bytes = b"") -> bytes:
    return (b"<html><body>" + extra + b"<main><p>" + (words.encode() + b" ") * 20
            + b"</p></main></body></html>")


OLD = page("Section 2.05.050 Classification Plan.")
NEW = page("Section 2.05.050 Trainee Classifications.")
OLD_WITH_COMMENT = page("Section 2.05.050 Classification Plan.", b"<!-- built 2026-12-05 -->")


class Env:
    def __init__(self, tmp_path, monkeypatch, sha: str, fmt: str = "html"):
        self.fmt = fmt
        self.sources, self.snaps = tmp_path / "sources", tmp_path / "snaps"
        self.counties = tmp_path / "counties"
        self.sources.mkdir(), self.snaps.mkdir()
        self.served = OLD
        self.requests = 0
        self.manifest = self.sources / f"{SLUG}.yml"
        self.manifest.write_text(yaml.safe_dump({
            "crawl": {"decision": "proceed"},
            "sources": [{"id": SID, "url": URL, "family": "code", "format": fmt,
                         "sha256": sha, "title": "Title2"}]}))
        self.cfg = dataclasses.replace(CFG, snapshot_dir=self.snaps,
                                       source_manifest_path=self.sources)

        def handler(request):
            self.requests += 1
            return httpx.Response(200, content=self.served, headers={
                "content-type": "application/pdf" if fmt == "pdf" else "text/html"})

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

    def assert_agree(self, retrieved: str) -> None:
        """The document body, the committed `.txt`, `source_sha256` and `retrieved` describe one
        text. Expected values are independent of the code under test: the body is read back out
        of the document, the hash is taken over the `.txt` by hashlib."""
        _, body = parse_frontmatter(self.doc)
        txt = normalize_ws(self.txt.read_text(encoding="utf-8"))
        assert normalize_ws(extract_fulltext(body)) == txt
        assert self.fm()["source_sha256"] == hashlib.sha256(txt.encode("utf-8")).hexdigest()
        assert self.fm()["retrieved"] == retrieved

    def ingest(self, refetch: bool = True, profile=None) -> int:
        return ic.ingest_county(SLUG, self.cfg, refetch=refetch, profile=profile)

    def as_checked_out(self, retrieved: str = OLD_DATE) -> None:
        """The state of a fresh clone: document, `.txt` and manifest hash committed, no raw file."""
        (self.snaps / f"{SID}.{self.fmt}").unlink(missing_ok=True)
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
    what the text-hash baseline tests below are about.)"""
    assert env.sha() == content_hash(OLD, "html", CFG.volatile_patterns)


def minimal_pdf(lines: list[str]) -> bytes:
    """A one-page text PDF, written by hand so no PDF library is needed to make it."""
    esc = lambda t: t.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")  # noqa: E731
    stream = "BT /F1 12 Tf 14 TL 40 760 Td " + " T* ".join(f"({esc(x)}) Tj" for x in lines) + " ET"
    objs = ["<< /Type /Catalog /Pages 2 0 R >>", "<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
            "<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Contents 4 0 R "
            "/Resources << /Font << /F1 5 0 R >> >> >>",
            f"<< /Length {len(stream)} >>\nstream\n{stream}\nendstream",
            "<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>"]
    out, offsets = b"%PDF-1.4\n", []
    for n, body in enumerate(objs, 1):
        offsets.append(len(out))
        out += f"{n} 0 obj\n{body}\nendobj\n".encode()
    xref = len(out)
    out += f"xref\n0 {len(objs) + 1}\n0000000000 65535 f \n".encode()
    out += b"".join(f"{o:010d} 00000 n \n".encode() for o in offsets)
    return out + f"trailer\n<< /Size {len(objs) + 1} /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF\n".encode()


PDF_OLD = minimal_pdf([f"Section 2.05.050 Classification Plan number {n}." for n in range(1, 12)])
PDF_NEW = minimal_pdf([f"Section 2.05.050 Trainee Classifications number {n}." for n in range(1, 12)])


def test_identical_bytes_with_no_raw_file_move_nothing(env) -> None:
    before = (env.doc.read_bytes(), env.txt.read_bytes(), env.manifest.read_bytes())
    assert env.ingest() == 0
    assert env.requests == 2                       # it did fetch; nothing came of it
    assert (env.doc.read_bytes(), env.txt.read_bytes(), env.manifest.read_bytes()) == before
    env.assert_agree(OLD_DATE)


def test_changed_bytes_with_no_raw_file_advance_and_replace_the_text(env) -> None:
    env.served = NEW
    assert env.ingest() == 0
    fm = env.fm()
    assert fm["retrieved"] == TODAY != OLD_DATE
    assert "Trainee Classifications" in env.txt.read_text() and "Classification Plan" not in env.txt.read_text()
    assert "Trainee Classifications" in env.doc.read_text()
    assert env.sha() == content_hash(NEW, "html", CFG.volatile_patterns)
    from corpus_toolkit.sources.snapshots import hash_snapshot
    assert fm["source_sha256"] == hash_snapshot(SID, "html", env.snaps)
    env.assert_agree(TODAY)


def test_markup_only_change_the_detector_ignores_is_not_a_new_retrieval(env) -> None:
    env.served = OLD_WITH_COMMENT
    assert OLD_WITH_COMMENT != OLD
    assert content_hash(OLD_WITH_COMMENT, "html", CFG.volatile_patterns) == env.sha()
    before = (env.doc.read_bytes(), env.txt.read_bytes(), env.manifest.read_bytes())
    assert env.ingest() == 0
    assert (env.doc.read_bytes(), env.txt.read_bytes(), env.manifest.read_bytes()) == before
    env.assert_agree(OLD_DATE)


def test_clackamas_footer_change_moves_the_body_so_it_moves_the_text_and_retrieved(
        tmp_path, monkeypatch) -> None:
    """The volatile_patterns added 2026-12-03 make the detector ignore the footer, but the
    footer is in the extracted text: the body changes, so the `.txt`, `source_sha256` and
    `retrieved` must change with it (the review of this change reproduced them staying old)."""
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
    e.assert_agree(OLD_DATE)
    e.served = changed
    assert e.ingest() == 0
    assert "New Sheriff" in e.doc.read_text()
    assert "New Sheriff" in e.txt.read_text()
    e.assert_agree(TODAY)


def test_baseline_seeded_from_a_newer_page_than_the_committed_text(tmp_path, monkeypatch) -> None:
    """The detector seeded the baseline after the ingest, from a page that had since changed.
    The page now equals the baseline, so the detector hash reads unchanged, but the committed
    text is older than the page: text and hashes are rewritten together."""
    e = Env(tmp_path, monkeypatch, sha="")
    e.served = OLD
    assert e.ingest() == 0
    e.as_checked_out()
    e.manifest.write_text(e.manifest.read_text().replace(
        e.sha(), content_hash(NEW, "html", CFG.volatile_patterns)))
    e.served = NEW
    assert e.ingest() == 0
    assert "Trainee Classifications" in e.txt.read_text()
    assert e.sha() == content_hash(NEW, "html", CFG.volatile_patterns)
    e.assert_agree(TODAY)


def test_extractor_drift_on_identical_bytes_rewrites_text_and_hashes_together(env) -> None:
    """Same bytes, same detector hash, but the extractor now returns different text."""
    drifted = ("Section 2.05.050 Classification Plan, as the extractor now reads it. " * 10).strip()
    profile = {"_module": type("M", (), {
        "extract": staticmethod(lambda raw, fmt, src: (drifted, {"chars": len(drifted)}))})}
    assert env.ingest(profile=profile) == 0
    assert env.txt.read_text() == drifted
    env.assert_agree(TODAY)


def test_whitespace_only_extractor_difference_is_not_a_change(env) -> None:
    """The text hash ignores whitespace runs, so a re-flow of the same words keeps the
    `.txt`, `source_sha256` and `retrieved`."""
    old = env.txt.read_text(encoding="utf-8")
    reflowed = old.replace(" ", "\n", 3)
    assert reflowed != old and normalize_ws(reflowed) == normalize_ws(old)
    profile = {"_module": type("M", (), {
        "extract": staticmethod(lambda raw, fmt, src: (reflowed, {"chars": len(reflowed)}))})}
    before = (env.txt.read_bytes(), env.manifest.read_bytes())
    assert env.ingest(profile=profile) == 0
    assert (env.txt.read_bytes(), env.manifest.read_bytes()) == before
    assert env.fm()["retrieved"] == OLD_DATE


@pytest.fixture
def pdf_env(tmp_path, monkeypatch):
    e = Env(tmp_path, monkeypatch, sha="", fmt="pdf")
    e.served = PDF_OLD
    assert e.ingest() == 0
    assert "Classification Plan number 3" in e.txt.read_text()    # the real extractor ran
    e.as_checked_out()
    return e


def test_pdf_identical_bytes_move_nothing(pdf_env) -> None:
    before = (pdf_env.doc.read_bytes(), pdf_env.txt.read_bytes(), pdf_env.manifest.read_bytes())
    assert pdf_env.ingest() == 0
    assert (pdf_env.doc.read_bytes(), pdf_env.txt.read_bytes(),
            pdf_env.manifest.read_bytes()) == before
    pdf_env.assert_agree(OLD_DATE)


def test_pdf_changed_bytes_advance_and_replace_the_text(pdf_env) -> None:
    pdf_env.served = PDF_NEW
    assert pdf_env.ingest() == 0
    assert "Trainee Classifications number 3" in pdf_env.txt.read_text()
    assert "Classification Plan" not in pdf_env.txt.read_text()
    pdf_env.assert_agree(TODAY)


def test_pdf_extractor_drift_on_identical_bytes_rewrites_text_and_hashes_together(
        pdf_env, monkeypatch) -> None:
    """Same PDF bytes, a different pypdf: the real path, with only the extractor's answer changed."""
    real = extract.extract_pdf

    def drifted(data):
        text, stats = real(data)
        return text.replace("Classification Plan", "Classification  Plan Revised"), stats

    monkeypatch.setattr(extract, "extract_pdf", drifted)
    assert pdf_env.ingest() == 0
    assert "Plan Revised" in pdf_env.txt.read_text()
    pdf_env.assert_agree(TODAY)


def test_first_fetch_is_a_retrieval(tmp_path, monkeypatch) -> None:
    e = Env(tmp_path, monkeypatch, sha="")
    assert e.ingest(refetch=False) == 0
    assert "Classification Plan" in e.txt.read_text()
    assert e.sha() == content_hash(OLD, "html", CFG.volatile_patterns)
    e.assert_agree(TODAY)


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
    e.assert_agree(TODAY)


STUB_TEXT = ("Section 2.05.050 Classification Plan. " * 20).strip()
STUB = {"_module": type("M", (), {"extract": staticmethod(
    lambda raw, fmt, src: (STUB_TEXT, {"chars": len(STUB_TEXT)}))})}


def stubbed_env(tmp_path, monkeypatch, baseline: str | None):
    """Ingested once from OLD with a fixed extracted text, checked out, then the manifest
    baseline replaced (by the text's own hash when `baseline` is None)."""
    e = Env(tmp_path, monkeypatch, sha="")
    e.served = OLD
    assert e.ingest(profile=STUB) == 0
    e.as_checked_out()
    e.manifest.write_text(e.manifest.read_text().replace(
        e.sha(), baseline if baseline is not None else e.fm()["source_sha256"]))
    return e


def test_baseline_that_equals_the_text_hash_is_read_as_a_change_when_the_detector_hash_moved(
        tmp_path, monkeypatch) -> None:
    """Some committed sources (137 on 2026-12-10, counted over the group files and documents) have
    a manifest `sha256` equal to the document's `source_sha256` (both hash the same text), so a genuine baseline can look like the text hash. Since
    corpus-toolkit v1.40.1 (#246) the toolkit takes it as the previous state: when the detector
    hash moved and the extracted text did not, the source reads as changed, retrieved advances,
    and the text is the same. Nothing raises and ingest passes the value straight through."""
    e = stubbed_env(tmp_path, monkeypatch, None)
    e.served = page("Section 2.05.050 Classification Plan.", b"<p>Menu Home Contact</p>")
    assert content_hash(e.served, "html", CFG.volatile_patterns) != e.fm()["source_sha256"]
    assert e.ingest(profile=STUB) == 0
    assert e.sha() == content_hash(e.served, "html", CFG.volatile_patterns)
    e.assert_agree(TODAY)


def test_baseline_that_equals_the_plain_sha256_is_read_as_a_change(tmp_path, monkeypatch) -> None:
    """The other value v1.40.0 refused: the plain sha256 of the bytes. It is not the detector
    hash of an HTML page, so the page reads as changed; it does not raise."""
    plain = hashlib.sha256(OLD).hexdigest()
    assert plain != content_hash(OLD, "html", CFG.volatile_patterns)
    e = stubbed_env(tmp_path, monkeypatch, plain)
    assert e.ingest(profile=STUB) == 0
    assert e.sha() == content_hash(OLD, "html", CFG.volatile_patterns)
    e.assert_agree(TODAY)


def test_baseline_that_equals_the_text_hash_and_still_matches_moves_nothing(
        tmp_path, monkeypatch) -> None:
    """The same coincidence with the detector hash unmoved is a genuine baseline: nothing moves."""
    e = stubbed_env(tmp_path, monkeypatch, content_hash(OLD, "html", CFG.volatile_patterns))
    before = (e.doc.read_bytes(), e.txt.read_bytes())
    assert e.ingest(profile=STUB) == 0
    assert (e.doc.read_bytes(), e.txt.read_bytes()) == before
    assert e.fm()["retrieved"] == OLD_DATE


@pytest.mark.parametrize("bad", ["ABCDEF" + "0" * 58, "not-a-hash", "0" * 63 + "g"])
def test_a_malformed_baseline_fails_the_source(tmp_path, monkeypatch, capsys, bad) -> None:
    """A malformed manifest hash is a real error and must fail the source, not be absorbed."""
    e = stubbed_env(tmp_path, monkeypatch, bad)
    before = (e.doc.read_bytes(), e.txt.read_bytes())
    capsys.readouterr()
    assert e.ingest(profile=STUB) == 1                    # the source failed
    err = capsys.readouterr().err
    assert "FAILED: ValueError" in err and "previous_content_hash" in err
    assert (e.doc.read_bytes(), e.txt.read_bytes()) == before


def test_cached_html_held_at_a_pdf_dest_is_not_a_retrieval(tmp_path, monkeypatch) -> None:
    """The manifest says pdf, the held raw at `<id>.pdf` is an HTML page, and nothing is fetched
    (`refetch=False`). The Fetcher hashes the held bytes under `dest`'s pdf format (pdftotext
    fails, so the plain sha256), but ingest records under the sniffed html format. The previous
    hash must describe the held bytes under the corrected format: the source is not fresh and
    `retrieved` is carried."""
    e = Env(tmp_path, monkeypatch, sha="", fmt="html")
    e.served = OLD
    assert e.ingest() == 0
    e.doc.write_text(e.doc.read_text().replace(e.fm()["retrieved"], OLD_DATE))
    e.manifest.write_text(e.manifest.read_text().replace("format: html", "format: pdf"))
    (e.snaps / f"{SID}.html").rename(e.snaps / f"{SID}.pdf")
    requests = e.requests
    assert e.ingest(refetch=False) == 0
    assert e.requests == requests
    assert e.fm()["retrieved"] == OLD_DATE
    assert e.sha() == content_hash(OLD, "html", CFG.volatile_patterns)
    e.assert_agree(OLD_DATE)
    assert "format: html" in e.manifest.read_text()


def test_cached_html_at_a_pdf_dest_with_a_stale_text_is_rewritten_as_one_text(
        tmp_path, monkeypatch) -> None:
    """Same held-raw case, but the committed `.txt` differs from the text extracted now. The
    detector says unchanged, so `_record` compares the kept `.txt` with the new text and, finding
    them different, records the source as fresh: body, `.txt`, hash and date describe one text.
    (Before v1.40.1's sidestep removal the old code kept the stale `.txt` and carried the date.)"""
    e = Env(tmp_path, monkeypatch, sha="", fmt="html")
    e.served = OLD
    assert e.ingest() == 0
    e.doc.write_text(e.doc.read_text().replace(e.fm()["retrieved"], OLD_DATE))
    e.manifest.write_text(e.manifest.read_text().replace("format: html", "format: pdf"))
    (e.snaps / f"{SID}.html").rename(e.snaps / f"{SID}.pdf")
    e.txt.write_text("An older text that no longer matches the page.", encoding="utf-8")
    assert e.ingest(refetch=False) == 0
    e.assert_agree(TODAY)
