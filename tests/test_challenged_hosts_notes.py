"""OregonAI/oregon-counties#128: Lake and the Municode profiles must not still claim a 200.

Evidence, and only this: the 2026-12-02 scheduled drift run (GitHub Actions run 46878032771)
failed every lake.county.codes and api.municode.com source with HTTP 403, and the #127
investigation's probes on 2026-12-03 got a Cloudflare managed challenge (403,
`cf-mitigated: challenge`) from lake.county.codes (/LCC/1, /LCC/2) and api.municode.com (one
Benton and one Union URL; Washington was not probed that day). The profiles and the manifest
`crawl:` blocks said the hosts "serve HTTP 200". Same shape as tests/test_ecode360_notes.py.
"""
from __future__ import annotations

import pathlib
import sys

import yaml

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from src.profiles import load_profiles  # noqa: E402

GROUPS = ("lake", "benton", "union", "washington")


def _yaml_crawl(group: str) -> dict:
    return yaml.safe_load((ROOT / "_meta" / "sources" / f"{group}.yml").read_text())["crawl"]


def _all_text(crawl: dict) -> str:
    return crawl["basis"] + " " + " ".join(h["notes"] for h in crawl["hosts"])


def test_manifest_crawl_block_is_the_profile_crawl_block() -> None:
    profiles = load_profiles()
    for g in GROUPS:
        assert _yaml_crawl(g) == profiles[g]["crawl"], g


def test_basis_records_the_challenge_with_its_evidence() -> None:
    for g in GROUPS:
        crawl = _yaml_crawl(g)
        basis = crawl["basis"]
        low = basis.lower()
        assert "cloudflare managed challenge" in low, g
        assert "46878032771" in basis and "2026-12-02" in basis, g
        assert "2026-12-03" in basis, g
        assert crawl["checked"] == "2026-12-03", g
        # A challenge is a fact about our access, never an absence or a withdrawal.
        assert "unavailable" not in low and "withdrawn" not in low, g
        assert crawl["decision"] == "proceed", g


def test_no_present_tense_200_claim_is_left() -> None:
    for g in GROUPS:
        low = _all_text(_yaml_crawl(g)).lower()
        for stale in ("serves our unchanged", "serves http 200", "serves the honest agent http 200",
                      "200 to the honest agent", "returns 200 to the honest agent"):
            assert stale not in low, (g, stale)


def test_the_municode_api_host_note_is_dated_not_current() -> None:
    for g in ("benton", "union", "washington"):
        host = next(h for h in _yaml_crawl(g)["hosts"] if h["host"] == "api.municode.com")
        assert "2026-12-02" in host["notes"] and "challenge" in host["notes"].lower(), g


def test_the_basis_makes_no_claim_about_whether_we_were_targeted() -> None:
    # The same sentence says "Not established: ... whether it is specific to our agent", so a
    # later "not about us" contradicts it (review of #128, finding 1).
    for g in GROUPS:
        assert "about us" not in _yaml_crawl(g)["basis"].lower(), g


def test_the_union_api_host_note_agrees_with_its_verification_date() -> None:
    # union.yml says it was verified 2026-08-01; the note copied Benton's 2026-07-31 (finding 2).
    crawl = _yaml_crawl("union")
    host = next(h for h in crawl["hosts"] if h["host"] == "api.municode.com")
    assert "2026-08-01" in crawl["basis"]
    assert "through 2026-08-01" in host["notes"] and "2026-07-31" not in host["notes"]


def test_basis_cites_the_recorded_first_failure_date_of_every_source() -> None:
    # access-failures.json is the repo's own record (read only here). The note states what it
    # records, since when, and cites the file; it claims no cause (finding 7).
    import json
    recorded = json.loads((ROOT / "access-failures.json").read_text())["sources"]
    for g in GROUPS:
        mine = [s for s in recorded if s["group"] == g]
        assert mine, g
        dates = {s["first_failed_at"] for s in mine}
        assert len(dates) == 1, (g, dates)
        basis = _yaml_crawl(g)["basis"]
        assert "access-failures.json" in basis, g
        assert dates.pop() in basis, g
        assert str(len(mine)) in basis, g
