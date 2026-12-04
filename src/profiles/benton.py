"""Benton County — Municode, the second county to use that route.

98,899 people, 11th largest, home rule charter, Board of Commissioners.

Reuses `discover_municode` and the Municode JSON extractor written for Washington. That is
the point of the profile-per-county shape: the second Municode county is configuration —
a client id and a product id — rather than code.

ONE CODE BOOK, NOT TWO. Washington publishes its Code of Ordinances and its Community
Development Code as separate Municode products; Benton has a single Code of Ordinances with
land use inside it as a Development Code chapter. So `land-use` is not a separate product
here and is not claimed twice — the land-use text arrives as part of `code`, which is how
Benton itself organises it. Inventing a second family to look symmetrical with Washington
would misdescribe the county.

Verified 2026-07-31: clientId 17689 live, Code of Ordinances updated 2026-07-10 with a
1,552-node table of contents. Honest User-Agent, HTTP 200 on api.municode.com.

AS OF 2026-12-02 that 200 no longer holds (OregonAI/oregon-counties#128): see `crawl.basis`
below for the evidence, and for how little it establishes.
"""
from src.profiles.washington import extract  # noqa: F401  — same payload shape, same parser

PROFILE = {
    "slug": "benton",
    "name": "Benton",
    "discovery": "municode-api",
    "site": "https://www.bentoncountyor.gov",
    "crawl": {
        "decision": "proceed",
        "checked": "2026-12-03",
        "basis": (
            "Same determination as Washington County, and for the same reason: "
            "library.municode.com names ClaudeBot and sets Content-Signal: ai-train=no, and "
            "under the Phase 12 decision that directive is not treated as binding for the "
            "text of county law, which Benton authors and Municode hosts. No evasion is "
            "involved — api.municode.com served HTTP 200 to the honest, self-identifying "
            "agent on 2026-07-31, and the JS-shell host that carries the directive is not "
            "fetched. "
            "AS OF 2026-12-02 THAT 200 IS NOT THE CURRENT STATE. Evidence, and only this: in "
            "the 2026-12-02 scheduled drift run (GitHub Actions run 46878032771) every "
            "api.municode.com source in the corpus (128: Benton 52, Union 46, Washington 30) "
            "failed with HTTP 403, and on 2026-12-03 the #127 investigation's probe of one "
            "Benton CodesContent URL (the same challenge came back for one Union URL sent with "
            "a Chrome-style User-Agent) got a Cloudflare managed challenge (HTTP 403, "
            "cf-mitigated: challenge, a \"Just a moment...\" page). Not established: when the challenge "
            "began, whether it is specific to our agent, or who set it. access-failures.json, the run record kept in this repo, lists all 52 of these sources as failing in every scheduled run since 2026-11-01 (2 consecutive runs); it does not record the error kind of the earlier runs, so no cause is claimed for them. This is evidence about the vendor's front door, not about the county's law. Decision "
            "stays 'proceed'; vendor contact and policy are the owner's call "
            "(OregonAI/oregon-counties#127)."),
        "hosts": [
            {"host": "library.municode.com",
             "robots_url": "https://library.municode.com/robots.txt",
             "ai_block": True,
             "content_signal": "search=yes, ai-train=no, use=reference",
             "notes": "Human-facing JS shell carrying the AI block. NOT fetched by this "
                      "profile."},
            {"host": "api.municode.com", "robots_url": None, "ai_block": False,
             "content_signal": None,
             "notes": "Open JSON API, no robots.txt served. Answered the honest agent HTTP 200 through "
                      "2026-07-31; in the 2026-12-02 run (Actions run 46878032771) and in the #127 probes "
                      "of 2026-12-03 it answers a Cloudflare managed challenge (HTTP 403) instead. See "
                      "crawl.basis."},
        ],
    },
    "upstream_signal": (
        "Jobs/latest/<productId> names the current supplement and its publish date, so the "
        "supplement number is a real change signal rather than a re-hash."),
    "families": {
        "code": {
            "discovery": "municode-api",
            "client_id": 17689,
            "format": "json",
            "skip_re": r"SUPPLEMENT HISTORY",
        },
        "land-use": {
            "skip": (
                "Benton publishes ONE code book, with land use inside it as a Development "
                "Code chapter, so its land-use text arrives as part of `code`. Claiming a "
                "separate land-use family here — to look symmetrical with Washington, which "
                "genuinely has two Municode products — would either duplicate documents or "
                "describe a division Benton does not make."),
        },
        "orders": {
            "skip": (
                "Board orders are in a CivicClerk portal (bentoncoor.portal.civicclerk.com), "
                "a per-meeting agenda system rather than an index of adopted instruments. "
                "Reachable, not blocked; deferred."),
        },
        "policies": {
            "skip": (
                "The survey located administrative documents under da.bentoncountyor.gov "
                "(District Attorney), which is one office's document store rather than "
                "county-wide administrative policy. Recording it as the county's policy set "
                "would overstate what it is; a proper look is deferred."),
        },
    },
}
