# Changelog — Oregon Counties — Code, Ordinances, Policy and Land Use

Keep a Changelog format; ISO dates. Change types: Added, Source-Updated,
Superseded, Repealed, Removed, Verified, Fixed, Security.
Repo-curation dates only — official effective dates live in frontmatter.

## [Unreleased] — Build the embeddings index in the image build (#146)

### Added
- 2026-12-13 — The `Dockerfile` builds the semantic (vector) index in the image build (#146, corpus-toolkit#256).
  Stage 1 fetches the pinned static CPU model (`corpus-fetch-semantic-model`, checked against
  `_meta/semantic-model.manifest.json`) and builds the index (`corpus-build-semantic-index`); the serving image
  copies only `/embeddings` and sets `CORPUS_EMBEDDINGS_DIR`/`CORPUS_SEMANTIC_DIR`, so it holds the index for
  exactly its own content and no model, and the build fails if the index and the corpus disagree on document count.
  `_meta/corpus.yml` names `semantic_backend` (`model2vec`), `semantic_model` (`minishlab/potion-retrieval-32M`)
  and `semantic_model_revision` (a commit). Stage 1's toolkit install is derived from `requirements.txt`, still the
  only pin site. Queries need `CORPUS_SEMANTIC_ENCODER_URL` at run time (the index is no longer built on a GPU host
  and mounted). `tests/test_image.py` pins the Dockerfile text, the config keys and the manifest. Run natively on
  the checkout: 3,341 documents, 59,084 chunks, 512 dimensions, 47 MB on disk, built in about 20 seconds. Search
  quality has not been measured against the old index: this corpus has no retrieval eval yet (#146 step 1).

## [Unreleased] — #139: Marion's Cloudflare token, and an offline re-baseline of nine baselines

THIS ENTRY IS ONE COMMIT THE OWNER CAN DROP: the pattern in `_meta/corpus.yml`, its tests,
`src/rebaseline_cdn_token.py` and the nine `sha256` lines it moved belong together.

### Fixed
- 2026-12-11 — A third `volatile_patterns` entry, `(?<=/cdn-cgi/content\?id=)[^"\s<>]+`, removes
  the per-fetch token of the hidden `<a href=".../cdn-cgi/content?id=TOKEN">` that Cloudflare adds
  to pages served through it. Nine Marion pages (`marion-code-marioncountynt`, `...01`, `04`, `06`,
  `07`, `12`, `13`, `14` and `marion-land-use-marioncompnt`) extract to under the detector's
  200-character text floor, so the detector hashes their raw bytes, token included, and they read
  as changed on every run. Measured from the held raw files, one per source: 24 Marion and 14 Lake
  sources carry the token (one each, 113 or 114 characters from `A-Za-z0-9._-`; the issue's "about
  30" was low); no other county does (Crook and Clatsop carry only the unrelated
  `cdn-cgi/challenge-platform` script path, which the pattern does not match). The nine are
  exactly the Marion sources under the floor; the other 15 Marion pages and all 14 Lake pages
  extract to 253 or more characters (Marion, lowest 253) and 1,196 or more (Lake), so their hash is of text and never saw the token (the
  pattern changes none of those 29 hashes). The only other varying-looking string in the nine,
  the Cloudflare Insights beacon version and token, is identical within each county (each county has its own beacon token; both share one version
  path) across the 24 held Marion and 14 Lake pages. All held pages come from one fetch, so that
  says nothing about whether it changes between fetches; it was left alone, and is the next
  suspect if the nine still flag after the next drift run. The pattern keeps the `/cdn-cgi/content?id=` prefix and removes only
  the token, so a page that gains or loses the anchor still differs. Breadth: 4,327 bytes, 0.04% of
  held HTML/XML bytes, under the toolkit's 10% warning. Tests: `tests/test_marion_cdn_token_pattern.py`
  (two fetches differing only by token hash alike; a constructed edit still changes the hash; a
  different `cdn-cgi` path is kept; over the held files exactly Marion and Lake match and exactly the
  nine hashes move).
- 2026-12-11 — Nine baselines in `_meta/sources/marion.yml` recomputed OFFLINE by
  `src/rebaseline_cdn_token.py` from the held raw bytes, as #136 and #128 did: each new value is
  `content_hash(held raw, format, patterns, watch)`. A source moves only if its baseline was the
  hash of its held raw without the token pattern; all nine were. Nothing was fetched and no change
  detector or refresh mode was run. Tests: `tests/test_rebaseline_cdn_token.py`,
  `tests/test_baselines_describe_held_bytes.py`. The next drift run is what confirms the nine stop
  reading as changed.

## [Unreleased] — #128: the "more events" link and an offline re-baseline of 90 land-use baselines

THIS ENTRY IS ONE COMMIT THE OWNER CAN DROP: the extended pattern in `_meta/corpus.yml`, its tests,
`src/rebaseline_more_events.py` and the 90 `sha256` lines it moved belong together. Drop it whole
and nothing else in #128 depends on it.

### Fixed
- 2026-12-11 — The Clackamas "Related Events" pattern now also removes the `more events` link that
  closes the widget (`(?:\s*</div>\s*<div class="more-link[^"]*"><a href="/events/[^"]*">more
  events</a></div>)?` after `</table>`). The county drops the whole block, link included, once no
  hearing is listed, so the link left behind made every such page read as changed (fresh zdo512
  and zdo1004 on 2026-12-11). Measured on the 193 held HTML/XML snapshots: 91 of 91 pages that
  carry the widget match, 4,395 bytes each (4,291 before; the extension is the same 104 bytes on
  every page, `/events/486`); 0 of the other 91 files, 0 of the 11 Clackamas pages without the
  widget; no "more events" text is left in any held page. Breadth, per pattern as the toolkit
  measures it: 3.78% of all held HTML/XML bytes, 5.95% if a run fetches the Clackamas group alone;
  `VOLATILE_BREADTH_WARN` is 10%. The tail is a fixed literal that starts after `</table>`, so it
  cannot reach code text. Tests: the pin moves 4,291 to 4,395, plus an emptied-calendar test and a
  test that a different link after the widget is kept (`tests/test_clackamas_volatile_patterns.py`).
- 2026-12-11 — 90 land-use baselines in `_meta/sources/clackamas.yml` recomputed OFFLINE by
  `src/rebaseline_more_events.py` from the raw bytes held from 2026-07-31 (as #136 did): each new
  value is `content_hash(held raw, format, new patterns, watch)`. The script moves a source only if
  its current baseline equals the hash of its held raw under the OLD patterns; any other source is
  left alone and listed. One was left alone: `clackamas-land-use-zdo512`, whose baseline is the
  tooling's from the 2026-12-11 re-ingest (its fresh page has no calendar, so the old and new
  patterns hash it the same). Nothing was fetched, no change detector or refresh mode was run, and
  `tests/test_baselines_describe_held_bytes.py` passes. Tests: `tests/test_rebaseline_more_events.py`.

## [Unreleased] — #128 re-check: six 404s against the counties' listings

Refs #128; it does not close it. The commit subject of 0d259ec says "four 404s"; it notes five
sources (two seed addresses, three notes only) out of the six that returned 404.

### Source-Updated
- 2026-12-11 — One seed address changed where the county's own listing gives the new one:
  `jackson-code-ch1034` (Jackson codified-ordinances listing links it as
  `Ch1034_Updated 11.2026.pdf?t=202611171707550`). It was not fetched in 0d259ec, so the document
  and baseline stayed those of 2026-07-31; a PDF is hashed by its text, so a drift run reads it as
  changed only if the text differs.
- 2026-12-11 — `jackson-code-ch1034` re-ingested through `src/ingest_counties.py` (one GET to the
  new address, 200 PDF): the document's `source_url` now agrees with the manifest. Word-level diff
  against the 2026-07-31 text: 4,318 words held, 2,843 now, 94 hunks (1,979 words removed, 504
  added). Version facts as printed: the chapter now carries "Repealed by Ord. 2026-5. Passed
  9-9-26." (the "Updated 11.2026" file); the definitions list is renumbered. New baseline
  `c19b8432…` written by the tooling.
- 2026-12-11 — `clackamas-code-title9` re-ingested through `src/ingest_counties.py` (one GET,
  200): the held text was the pre-amendment July text. Word-level diff against it: 10,862 words
  held, 11,101 now, 73 hunks (105 removed, 344 added). Version fact as printed: "Amended by Ord.
  09-2026, 10/1/26" now ends the history line of the section just before 9.01.120. Several hunks are words run together by the
  live page's markup ("ordershall", "becompleted") and are mirrored as extracted, not as read.
  New baseline `c87ec403…` written by the tooling.
- 2026-12-11 — `clackamas-code-appendixb` re-ingested through `src/ingest_counties.py` (one GET,
  200). Word-level diff against the held July text: 3,079 words held, 3,085 now, 3 hunks (2
  removed, 8 added): "(daily penalty for continuing violation)" and "Daily" added to the penalty
  table, and the name "Angela Brandenburg" replaced by "James Rhodes", as published. No ordinance
  number or date changes. New baseline `fdf7fa58…` written by the tooling.
- 2026-12-11 — `clackamas-land-use-zdo512` re-ingested through `src/ingest_counties.py` (one GET,
  200). Word-level diff against the held July text: 1,636 words held, 1,675 now, 35 hunks (127
  removed, 166 added): the use table changes (for example "Crisis Stabilization Centers, as defined
  in ORS 430.626, subject to Section 849" and "Emergency Shelter, subject to Section 848" added,
  footnote numbers renumbered). Version facts as printed: the history line now also lists
  "ZDO-293, 09/08/2026"; the older entries are the same ordinances with zero-padded dates.
  This is the Clackamas source whose real change the "more events" re-baseline below must not
  absorb, so it was re-ingested first and its baseline `8b5721a3…` is the tooling's.
- 2026-12-11 — Not changed, notes added: `klamath-land-use-2734` (the Land Development Code
  listing did not link id 2734 on the read date and showed a restructured code: a "Table of
  Contents" at 64159, a "Complete Code" at 64164 and per-zone Articles, none held; observation
  only, no claim of withdrawal or relocation; the first version of this commit had moved the url
  to 64159 on a label match, corrected below), `klamath-policies-701-cba-2026-2029` (the Policies
  listing now links it at id 63844; moving the url needs a re-ingest, which
  `tests/test_klamath_local_701.py` pins) and the two Umatilla Development Code editions (the
  county's Code of Ordinances page lists only an October 21, 2026 file; "later edition" is
  inferred from the file name). Nothing was withdrawn or marked.

### Verified
- 2026-12-11 — Already done by #130, re-verified and unchanged: `clackamas-code-title2` (a fresh
  fetch hashes to its recorded baseline, so a re-ingest changes nothing), the five Multnomah Pride
  proclamations (each answers 200 `application/pdf` and matches its baseline) and the Lake and
  Municode challenge notes.

## [Unreleased] — Run the test suite in CI (#131)

### Added
- 2026-12-10 — `ci.yml` gains a `tests` job: `pip install -r requirements.txt pytest==9.1.1` (so
  pypdf stays the one version `requirements.txt` pins), then `pytest tests -q -rs`, then
  `src/check_test_run.py`, which fails when zero tests passed (tests minus skipped, errored and
  failed), when the results file reports errors or failures, or when more than 3 skipped. The job
  installs poppler-utils first (three tests run `pdftotext`). Until now no workflow ran `tests/`. Three tests need the gitignored raw snapshots and skip in CI with a
  reason (no raw page is committed as a fixture); AGENTS.md lists them and how to run them
  locally. Tests: `tests/test_ci_runs_tests.py`. No document, snapshot or manifest change.

## [Unreleased] — Drop the _refused_as_text_hash sidestep

### Fixed
- 2026-12-10 — `_refused_as_text_hash` removed from `src/ingest_counties.py`; `_record` passes the
  previous hash straight to `record_snapshot`. It sidestepped corpus-toolkit v1.40.0's refusal of a
  baseline equal to the plain sha256 or the text's `source_sha256`; v1.40.1 (corpus-toolkit#246)
  withdrew that refusal and only a malformed hash raises. Over the 3,431 sources with a manifest
  `sha256` and a held raw file, none has a baseline that differs from `content_hash` yet equals the
  plain or text hash, so no committed baseline or document changes. One case the removal exposed
  is fixed in the same change: a run that fetches nothing where the sniff corrects the held
  file's format (HTML held at `<id>.pdf`) hashed the held bytes under the manifest format, so
  the source read as fresh; the previous hash is now rebuilt under the corrected format and
  `retrieved` is carried. Where the committed `.txt` differs from the text extracted now, the
  source is recorded as fresh so body, `.txt`, hash and date describe one text (the old code
  kept the stale `.txt`). No committed source reaches this case. Tests:
  `tests/test_ingest_previous_content_hash.py`. No document, snapshot or manifest change.

## [Unreleased] — Pin pypdf and re-baseline the seeded baselines (#136)

### Fixed
- 2026-12-09 — `pypdf` is pinned to 6.14.2 in `requirements.txt`, the version every committed
  PDF-derived text was extracted with (installed on the ingest machine 2026-07-26, before the
  2026-07-31 ingest). From the held raw PDFs, 6.14.2 reproduces all 310 sampled non-OCR documents'
  `source_sha256` and 7.2.0 reproduces 65; the other 73 sampled are OCR-derived and not from
  pypdf. Guardrail 6 in `src/check_guardrails.py` fails when `requirements.txt` does not pin
  pypdf with `==` or the installed pypdf differs from the pin. CI runs it after
  `pip install -r requirements.txt`; `tests/` is not run by `ci.yml`.
  Tests: `tests/test_pypdf_pin.py`.
- 2026-12-09 — 128 manifest `sha256` baselines now equal `content_hash` of the raw bytes held from
  the 2026-07-31 ingest (same format, `volatile_patterns` and `watch` as the detector): Clackamas
  101, Crook 11, Marion 9 (no documents), Washington 4, Multnomah 3. Each was written by the
  2026-08-25 detector seed from the live page of that day. For Clackamas, Crook, Washington and
  Multnomah that is a later version of the source than the text mirrored here. Data only: no
  document, `.txt` or `retrieved` changed. Where the live source differs from the 2026-07-31
  bytes, the next drift run now reports it as changed, which is true.
  The nine Marion baselines are a different case and are NOT corrected by this: they are
  raw-byte hashes of short pages (2-3 KB, under the detector's 200-character text floor) that
  carry a per-fetch Cloudflare token (`/cdn-cgi/content?id=...`), not a later version of the
  source. They read changed on every drift run whatever the baseline is. The fix is a
  `volatile_patterns` entry, measured per the `corpus.yml` rule; a follow-up issue, not this PR.
  `clackamas-code-title2` is left as is (its baseline was written by the 2026-12-03 ingest, newer
  than the held raw). Not touched: the three Wallowa baselines written at relocation 2026-10-01
  (no raw, no document; clearing them would re-seed from the live page and hide the change vol III
  showed on 2026-12-02), one Klamath and five Multnomah baselines with no raw held, and the seven
  empty ones.
  Tests: `tests/test_baselines_describe_held_bytes.py` (needs `RAW_SNAPSHOT_DIR`).
- 2026-12-09 — Probably stale, found by the re-baseline and NOT fixed here: Multnomah
  `multnomah-code-chapter-21-health`. The held 2026-07-31 PDF hashes to `12decb15`, but the old
  seed `43fec693` matched the live PDF on 2026-12-02, and the live PDF differed from the mirror by
  2026-08-25. So the mirrored text is probably out of date. The next drift run reports it as
  changed; a re-ingest is needed (this PR does not do it).

## [Unreleased] — Ingest adopts previous_content_hash

### Fixed
- 2026-12-05 — `src/ingest_counties.py` passes `record_snapshot(previous_content_hash=)`
  (corpus-toolkit v1.40.0, MIGRATION Shape B). This corpus keeps no raw files, so a fresh checkout
  had none on disk and every ingest read as new bytes: `retrieved` advanced and the `.txt` was
  rewritten for pages that had not changed. The previous value is the Fetcher's hash of a raw file
  if one is on disk, else the source's manifest `sha256` (the `content_hash` ingest stores), and
  `retrieved` follows `record_snapshot`'s `fresh`. Identical bytes, and markup the detector hash
  ignores, move nothing.
- 2026-12-05 — A change the detector hash ignores but the extractor sees (the Clackamas footer
  `volatile_patterns` block, a baseline the detector seeded from a newer page than the committed
  text, an extractor that gives different text from the same bytes) moves the document body. The
  `.txt`, `source_sha256` and `retrieved` now move with it: when the toolkit keeps a committed
  `.txt` whose text (whitespace aside) differs from the text being written, ingest drops it and
  records again, and `retrieved` advances. Body, `.txt`, `source_sha256` and `retrieved` always
  describe one text.
- 2026-12-05 — The toolkit refuses a previous hash that equals the `source_sha256` of the text
  being recorded when the detector hash moved and the text did not. For some sources a genuine
  `content_hash` equals that text hash, so ingest decides before the call whether the stored value
  would be refused and, if so, does not pass it: the source falls back to the fetch (as before)
  and the text is rewritten, unchanged. Every other `ValueError`, such as a malformed manifest
  hash, fails the source. The same fallback covers Clackamas sources whose baseline the detector
  seeded on 2026-08-25 (before the 2026-12-03 patterns) while the page is unchanged, and the old
  `.txt` clean-up stays for a source with no recorded baseline. The false positive is a toolkit
  defect to be filed upstream. No document text changed and nothing was fetched.
  Tests: `tests/test_ingest_previous_content_hash.py` (HTML and PDF, through `ingest_county`).
  Open for the owner, not in this change: baselines that do not describe the bytes the corpus
  holds (re-baselining offline from the held raw files), and pinning `pypdf` (a different version
  extracts different text from the same PDFs).

## [Unreleased] — Follow-ups from #127 (oregon-counties#128)

### Source-Updated
- 2026-12-03 — `clackamas-code-title2` re-ingested (one GET to clackamas.us). Re-measured against
  the 2026-07-31 snapshot, word by word: 286 hunks, 5,867 words removed, 100 added. It is more
  than the "Ord. 08-2026" the #127 report named. 28 Chapter 2.05 section numbers that the old
  text carried no longer appear (2.05.050.2-.11 and .13, 2.05.060.2-.7, 2.05.140.5-.8, 2.05.200.8,
  2.05.230.1-.6) and none was added; surviving sections were reworded or renumbered (for example
  2.05.140.2 "Voluntary Demotion" has new text); the chapter's history lines gained "Amended by Ord.
  08-2026, 7/23/26" (the county writes 08/2026, 08-2026, 07/23/26 and 7/23/26 in different places),
  and a later chapter gained "Amended by Ord. 09-2026, 10/1/2026". The only
  change outside the ordinance text is the footer sheriff name. `retrieved` is 2026-12-03; baseline
  moved by ingest.
- 2026-12-03 — Multnomah's five Pride proclamations (June 2020-2024, empty `sha256` since 2026-10-01)
  now serve HTTP 200 `application/pdf` at their own multco.us `/file/.../download` links; page 1 of
  each carries the matching proclamation (2020-058, 2021-043, 2022-068, 2023-066, 2024-066).
  Ingested (5 new documents, 3,336 -> 3,341) and each note rewritten with the date and its history
  (404 on 2026-10-01 and 2026-11-01, 429 on 2026-12-02). Never withdrawn; the cause of the October
  404s is not known.
- 2026-12-03 — Lake (14 sources) and the Municode profiles (Benton, Union, Washington, 128
  sources): `crawl.basis`, host notes and profile docstrings no longer say the hosts serve HTTP 200.
  Evidence recorded, and only this: the 2026-12-02 drift run (Actions run 46878032771) failed all of
  them with 403, and the #127 probes on 2026-12-03 got a Cloudflare managed challenge (403,
  `cf-mitigated: challenge`) from lake.county.codes and from one Benton and one Union URL
  (Washington was not probed that day). `crawl.checked` is 2026-12-03, decision stays `proceed`;
  `tests/test_challenged_hosts_notes.py` pins it.

### Added
- 2026-12-03 — `volatile_patterns` in `_meta/corpus.yml`: two byte patterns for Clackamas page
  furniture, the footer "ELECTED OFFICIALS" list and the "Related Events" calendar. Re-measured on
  the 193 raw HTML/XML snapshots of 2026-07-31: footer matches 102 of 102 Clackamas pages (848
  bytes each), events 91 of 91 pages carrying the widget (4,291 bytes each), 0 of the 91
  non-Clackamas HTML/XML files (67 distinct sources; Marion's 24 are kept in both `.xml` and
  `.html`). Share of fetched HTML/XML bytes 0.82% and 3.69%, under the toolkit's 10% warning.
  Pinned in `tests/test_clackamas_volatile_patterns.py`. Both tempered dots also stop at `<article`
  and `</article>`, so a widget missing its `</table>` or a block missing its `</section>` cannot
  swallow the code text that follows (tests use adversarial pages and fail an untempered or greedy
  pattern); the bytes removed on the 193 snapshots are identical to before the tightening.
  The baselines of the other 101 Clackamas
  sources were NOT moved, and an offline re-seed from the held 2026-07-31 raw files is not possible:
  re-hashing each held raw file WITHOUT the patterns with the toolkit's own `content_hash` gives a
  value equal to the recorded baseline for 0 of 101 (WITH the patterns, also 0 of 101; Title 2's
  new raw, WITH the patterns, reproduces its recorded baseline). The held bytes are therefore not
  proven to be the bytes the 2026-08-25 seed hashed, so nothing was written. Until the baselines
  are refreshed from live content (`--record-baseline=refresh`, the owner's call: it also accepts
  any real amendment) every one of the 101 stays `changed` in the drift report, with its existing
  since-date and a patterned "now" hash.

### Fixed
- 2026-12-03 — `src/ingest_counties.py`: a `--refetch` left the committed `_meta/snapshots/<id>.txt`
  at the old text while the document body took the new one (the fetcher writes the raw bytes
  first, so the toolkit saw them as unchanged). Found re-ingesting `clackamas-code-title2`; the
  stale `.txt` now goes before `record_snapshot` runs. Re-measured whether any earlier
  `--refetch` left the same disagreement: for every one of the 3,341 documents (none a stub, all with a committed `.txt`) the frontmatter `source_sha256` equals
  the sha256 of the whitespace-normalized committed `.txt`, the comparison the provenance
  validator makes. None disagrees.

## [Unreleased] — Yamhill and Curry recovered

### Superseded
- 2026-10-01 — `klamath-policies-local-701-collective-bargaining-agreement-2023-2026`
  (oregon-counties#120) 404s at its recorded DocumentCenter id (35590). Unlike the
  classification-tables case in #118, this is not a relocation: the county's own Policies &
  Union Contracts listing no longer carries the 2023-2026 term at all, only its successor,
  `701-CBA-2026-2029` (id 63817, confirmed `application/pdf` 2026-10-01). Added as a new
  document, `klamath-policies-701-cba-2026-2029` (OCR-derived — image-only scan, two-engine
  agreement 0.985 words / 0.952 figures / 0.968 dictionary, promoted via `ocr_recover.py`),
  with `relationships.supersedes` naming the 2023-2026 agreement. The old document is kept,
  not deleted, and marked `status: superseded`; its baseline is untouched — the county
  stopped publishing that term, the text of it did not change. Added a dated `## Curator
  notes` line to the old document pointing readers at the successor by id, since the OCR
  banner's "verify at the source URL" is itself dead; also restored the old document's
  frontmatter to its original serialization (only `status` should have changed there).

### Source-Updated
- 2026-10-01 — Ten 404'd county sources (oregon-counties#85) triaged; relocated, removed, and
  could-not-determine, none withdrawn:
  - Wallowa 3 land-use/hazard-mitigation-plan volumes: the county's own comprehensive-plan-goals
    page still links the dead `vyhlif10466` CDN URLs for all three — not withdrawn, just stale
    on the county's own listing. Pointed at the current 2022-2027 edition of the same plan at
    the county's Natural Hazard Mitigation Plan page, but the old PDFs were never hashed or
    archived (no Wayback CDX captures), so byte-level identity with the new files cannot be
    shown — recorded as the current edition the county now publishes, not a confirmed move.
    The combined-plan entry's title/citation were corrected from an inferred "Volume I" to the
    county's own link text ("Wallowa County Multi-Jurisdictional Natural Hazard Mitigation Plan
    (2022-2027)"); it is one combined document, not a volume.
  - Klamath 1 (`2026-Classification-Tables---Non-Union`, found by a 2026-10-01 survey, not in
    the issue's original count of nine): DocumentCenter reassigned a new numeric id on
    re-upload. URL updated via the county's own Policies & Union Contracts listing, but its
    content also changed at the new id (not merely moved — out of scope for a 404 pass). The
    manifest's baseline sha256 is deliberately left at the OLD hash so drift detection reports
    it as changed and queues the re-ingest; re-ingesting the current table's text and updating
    the document's `source_url`/`source_sha256` is separate follow-up work.
  - Columbia 1: `columbia-orders-ordinances-2019-5-...` was a stale duplicate manifest entry
    for an ordinance already correctly tracked, with a working URL and a seeded baseline, under
    `columbia-orders-2019-5-...`. No document ever existed for the duplicate entry (sha256 was
    never seeded), so it is removed from the manifest (dedup, not a relocation) rather than
    "relocated" a second time; nothing in the corpus was deleted.
  - Multnomah 5 Pride Month proclamations (2020-2024): `multco.us`'s own `/file/.../download`
    link rotted for each (the Drupal file entity, not the catalogue record — the board-documents
    listing of record still names and dates every one). `multco.us`'s own news coverage of each
    links to a Granicus MetaViewer record of the same signed document, but
    `multnomah.granicus.com/robots.txt` serves a blanket `User-agent: * / Disallow: /`, and
    AGENTS.md's access exception (PLAN.md Phase 12) covers only ClaudeBot-specific directives on
    the text of county law — board proclamations aren't county law, and this isn't a
    ClaudeBot-specific directive. Recorded as could-not-determine rather than relocated; using
    the Granicus host needs an operator ruling first.
  - Wasco's 2 sources noted in the same survey are 403 (bot-blocked), not 404 — out of scope,
    tracked separately from this 404 pass.

### Notes
- 2026-10-01 — Re-measured #84: 29 ecode360.com sources are affected (clatsop 14, crook 15),
  not the 7 the issue title still says. Re-tested 2026-09-12, all 29 return a Cloudflare
  managed challenge (HTTP 403) to the honestly-identified fetcher, including the 22 that carry
  an August sha256 baseline — a baseline nobody can re-check is "could not check" wearing the
  clothes of "checked". Every ecode360 source in `_meta/sources/clatsop.yml` and `crook.yml`
  now carries a dated could-not-verify note; `crawl.decision` stays `proceed` (not
  `unavailable`, which is a group-wide stop that would also halt clatsop's 18 and crook's 3
  non-ecode360 sources this block does not touch — `src/ingest_counties.py`). No `sha256` was
  removed. This is a vendor (General Code) declining an honest crawler, never a county
  withdrawing anything it publishes, and never a 404. Verified Bots remains closed off
  permanently (home network, #116); General Code is not being contacted (considered, not
  chosen). Operator decision 2026-09-12 (route 3): ORS 192.311–192.478 records requests to
  Clatsop and Crook Counties, drafted for the operator to send (PR body).
- 2026-10-01 — Code review on #84: `src/profiles/clatsop.py` and `crook.py` still said
  `checked: 2026-08-01` and claimed ecode360.com "serves HTTP 200 to the honest agent" even
  after the YAML had moved on — `ingest_counties.py --discover` rebuilds `crawl` and the whole
  `sources` list straight from the profile (`run_discovery`), so the next rediscovery would
  have quietly brought back the false 200 claim and deleted all 29 per-source could-not-verify
  notes. Both profiles' `crawl.checked`/`crawl.basis`/host notes and docstrings now match the
  YAML word for word, and the `code` family carries a comment warning that rediscovery drops
  the per-source notes and they must be restored by hand (`tests/test_ecode360_notes.py`
  enforces it). Josephine's ecode360 host note and `src/ingest_counties.py`'s `discover_ecode360`
  docstring no longer say Clatsop and Crook "serve us fine" on that vendor — they now say both
  served HTTP 200 through August 2026 and have returned the same Cloudflare managed challenge
  since 2026-09-12. `test_crawl_basis_no_longer_claims_a_200_that_is_not_true` now asserts the
  present-tense 200 claim is actually gone, not just that a date string was added.

### Fixed
- 2026-11-18 — `ci` `links` job excludes `DRIFT.md` from lychee. The 2026-11-12 main run
  (43147664541) reported 21 errors, all in that generated report: 15 `multco.us/file/...` 404s on
  URLs truncated at the first `_` by markdown parsing (the full URLs serve `application/pdf`,
  re-fetched 2026-11-18, so no Multnomah document moved) and 6 `wascocountyor.gov` 302s.
  No corpus document changed.
- 2026-09-04 — `ingest_counties.py` re-ingesting an existing document dropped
  `relationships.references_external` back to `[]`, silently undoing
  `link_citations.py` work on every `--refetch` or re-run. The ingester now
  carries the existing document's `references_external` forward when the
  document already exists, and writes it back through `link_citations.rewrite`
  rather than through `write_document`'s YAML dump — the dump indents list
  items at the key's own indent, which `link_citations.py --check` does not
  recognise as current, so a re-ingest still failed the `generated` gate and a
  subsequent `link_citations.py` run duplicated the block instead of
  replacing it. A document whose existing frontmatter fails to parse is now
  re-ingested with an empty list (for `link_citations.py` to repopulate on its
  own next run) instead of counted as a failed source (#111).
- 2026-08-02 — `llms.txt` `## Contents` was still the template's empty stub — an
  advertised agent entry point serving an empty index (corpus-template#16).
  Filled with annotated entries for `counties/<slug>/`, the county registry,
  per-county source registries, the authority graph, and the mirrored ORS
  dispositions.

### Added
- **380 more scans recovered** (95% of 400 candidates): Yamhill 324, Curry 56. Corpus now
  **3,335 documents across 27 counties, 598 OCR-derived**, with 9,704 edges and 1,526
  documents citing state law.
- Yamhill 147 -> 497; its full 360-ordinance board record is now present rather than the 6%
  that happened to carry a text layer.
- Curry 2 -> 63; its entire county code, previously a complete blank.

### Notes
- Both families had been SKIPPED on the reasoning that publishing the readable minority would
  show an arbitrary, era-shaped slice of a countable set. That was correct when the choice
  was 6% or nothing; `ocr_recover.py` removed the trade-off, and the profiles now say so
  rather than carrying stale reasoning.
- 15 rejections (11 below the agreement bar, 4 under 100 words) and 6 fetch failures. Nothing
  was promoted that failed a gate.

## [Unreleased] — OCR recovery

### Added
- **188 image-only scans recovered into `## Full text`** under the two-engine rule, bringing
  the corpus to 2,929 documents (219 OCR-derived) across 27 counties and 8,658 edges.
- `src/ocr_recover.py` — ocrmypdf/tesseract plus PaddleOCR PP-OCRv6, run independently on the
  same scan. Gates: >=100 words, word agreement >=0.80, dictionary ratio >=0.80.
- `src/patterns.py` — draft-detection patterns shared by the discovery filter and the CI
  guardrail without either importing the other's dependencies.

### Notes
- Every OCR document carries an OCR-specific non-authoritative banner, `text_source: ocr`,
  both agreement rates and the dictionary ratio in `conversion_notes` ending `NOT
  human-verified`, and curator notes stating that agreement is evidence the words are on the
  page and **not** evidence they were read correctly.
- **Figure agreement is the weak point and is reported, never gated**: median 0.800 but
  16% of documents fall below 0.50. Dates, dollar amounts and ordinance numbers are the
  least trustworthy part of this text.
- 51 documents rejected (28 under 100 words, 23 below the agreement bar), 14 fetch failures,
  8 skipped. Nothing was promoted that failed a gate.

## [Unreleased] — tranche 2

### Added
- Six more counties by population: Yamhill 147, Polk 104, Benton 52, Umatilla 37, Coos 30,
  Klamath 22. Corpus now holds **1,621 documents across 12 counties**.
- 4,882 `references_external` edges into `executive-regulatory-frameworks`; 683 documents
  (42%) cite ORS or OAR.
- `index_url` + `index_re` discovery, for counties whose code page lists Title PAGES rather
  than documents (Polk). Without it Polk's code discovers one document and reports success.
- `explicit` families, for a family of one or two known documents where discovery would
  produce worse metadata than declaring it.
- `dedupe: name-highest-id`, for CivicPlus re-uploads that leave the same instrument linked
  twice under different DocumentCenter ids.
- HTTP 429 backoff honouring `Retry-After`. 429 means "slow down", not "refused", and
  treating it as a refusal both lost documents and misstated the host's position.

### Notes
- Marion, Linn, Douglas and Josephine moved to the END of the build order, recorded in
  `_meta/counties.yml` under `deferred:`. Each returns HTTP 403 (Cloudflare managed
  challenge) to an honestly-identified agent. ~588,000 people, 14% of Oregon.
- Yamhill's 360 adopted ordinances are **94% scanned images** (338 of 360 extract to zero
  characters). The family is skipped rather than partially ingested — publishing the 6% that
  carry text would show an arbitrary slice under a healthy-looking count. Needs OCR; not an
  absence at Yamhill.
- Umatilla's comprehensive plan URL, recorded live by the survey on 2026-07-31, now 404s —
  the migration hazard that county's profile warns about, arriving within a day.

## [Unreleased]

### Added
- Phase 12 first build: 1,229 documents across the 6 largest Oregon counties by population
  (Deschutes 784, Jackson 151, Clackamas 102, Multnomah 93, Lane 70, Washington 29).
- 3,131 `references_external` edges into `executive-regulatory-frameworks`; 469 documents
  (38%) cite ORS or OAR. Densest citations are the land-use regime — ORS 215.203, 197.732,
  OAR 660-012-0060 — confirming the seed's prediction rather than asserting it.
- Per-county profile modules (`src/profiles/<county>.py`), auto-discovered, one per county.
- `src/check_guardrails.py`: five CI-enforced rules, each negative-tested by deliberately
  breaking it.

### Notes
- Marion County is recorded `unavailable`: codepublishing.com returns HTTP 403 (Cloudflare
  managed challenge) to an honestly-identified agent. A fact about our access, not an
  absence at Marion County.
- Skipped families each carry their reason in `_meta/sources/<county>.yml`. Nothing is
  omitted silently.

## [Unreleased]
