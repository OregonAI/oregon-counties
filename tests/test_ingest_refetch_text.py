"""A `--refetch` must rewrite the committed `.txt`, or the document and its provenance disagree.

Found 2026-12-03 re-ingesting clackamas-code-title2 (#128): `fetch.snapshot` writes the raw
bytes to disk itself, so by the time `record_snapshot` looks, the raw file already equals
what was fetched and it reports `fresh=False` -- and then leaves an existing `.txt` alone.
The document body carried the new text while `_meta/snapshots/<id>.txt` (what `source_sha256`
is computed from) kept the old one.
"""
from __future__ import annotations

import dataclasses
import pathlib

import yaml

from corpus_toolkit import config as config_mod
from src import ingest_counties as ic

ROOT = pathlib.Path(__file__).resolve().parent.parent

OLD = b"<html><body><main><p>" + b"Section 2.05.050 Classification Plan. " * 20 + b"</p></main></body></html>"
NEW = b"<html><body><main><p>" + b"Section 2.05.050 Trainee Classifications. " * 20 + b"</p></main></body></html>"


def test_refetch_rewrites_the_snapshot_text(tmp_path, monkeypatch) -> None:
    sources, snaps, counties = tmp_path / "sources", tmp_path / "snaps", tmp_path / "counties"
    sources.mkdir(), snaps.mkdir()
    sid = "clackamas-code-title2"
    (sources / "clackamas.yml").write_text(yaml.safe_dump({
        "crawl": {"decision": "proceed"},
        "sources": [{"id": sid, "url": "https://example.invalid/code/title2", "family": "code",
                     "format": "html", "sha256": "", "title": "Title2"}]}))
    (snaps / f"{sid}.html").write_bytes(OLD)
    (snaps / f"{sid}.txt").write_text("OLD TEXT " * 40, encoding="utf-8")

    def fake_snapshot(url, dest, refetch=False):      # same contract as Fetcher.snapshot
        pathlib.Path(dest).write_bytes(NEW)
        return NEW, True

    monkeypatch.setattr(ic, "SOURCES", sources)
    monkeypatch.setattr(ic, "SNAPSHOTS", snaps)
    monkeypatch.setattr(ic, "COUNTIES", counties)
    monkeypatch.setattr(ic.fetch, "snapshot", fake_snapshot)
    cfg = dataclasses.replace(config_mod.load(ROOT / "_meta" / "corpus.yml"),
                              snapshot_dir=snaps, source_manifest_path=sources)

    assert ic.ingest_county("clackamas", cfg, refetch=True) == 0

    txt = (snaps / f"{sid}.txt").read_text(encoding="utf-8")
    assert "Trainee Classifications" in txt and "OLD TEXT" not in txt
