# CI/CD workflow runbook

This page answers two questions: **what runs automatically**, and **which workflow should I start manually?** You should not need to guess from the Actions tab.

## The short version

- **Normal code change:** open a pull request. Do not manually start macOS CI, Website CI, or CodeQL.
- **Rapid follow-up commits:** keep pushing to the same PR. Concurrency cancels superseded runs; only the newest SHA's applicable checks count.
- **Website or Card Explorer change:** Website CI starts automatically when relevant paths change.
- **App release:** happens automatically after an app/package-affecting change merges to `main` and macOS CI passes. Do not manually package or publish a release.
- **Metrics refresh:** manually run **Publish Canonical Card Metrics** after the relevant source archives and card inputs are present. Review and merge its generated data PR.
- **Draft-environment expansion:** after observed metrics are reconciled, review any same-release companion set-code candidates in Ops. Only run **Expand Draft Environment (Scryfall + Predictive)** after confirming membership; it acquires companion Scryfall catalogs and predictive artifacts without reprocessing 17Lands.
- **New set/source data:** run **Acquire Set Data (Recommended)** and merge its source-data PR. Check Ops for the set's independent archetype-review and detection-review statuses. Complete **Integrate Archetype Synergy** only when either review is pending; otherwise proceed to **Build Set Page**. The page builder does not infer card relationships.

### Archetype and detection review status

Ops tracks separate milestones:
- **Archetype review:** the set's archetype names, color identities, and strategy definitions have been reviewed.
- **Detection review:** the deterministic, per-archetype synergy policy and its selectors have been reviewed and pass policy validation.
- **Source provenance:** records whether the archetype definitions came from an official Wizards guide or another source. Provenance does not determine review completion.
- **Curated card relationships:** an optional, separate catalog of source-backed signposts, enablers, payoffs, and supporting cards. Its absence does not make archetype or detection review incomplete.
- **17Lands availability:** external Draft + Game archive availability. A set can be fully reviewed while waiting for this data; the wait does not reopen either review milestone.

### Integrate Archetype Synergy (required only when review is pending)

When Ops reports archetype or detection review as pending, create or update `website/data/archetype-synergy/{SET}.json` with schema_version 2 and one executable `scoring_policy` per published archetype. Each signal must use the portable selector grammar in [Archetype synergy specifications](ARCHETYPE_SYNERGY.md): exact Scryfall fields, supported operators, a role, points, and rationale. Run the policy against every acquired Scryfall card and include a validation audit with positive matches for every retained selector. Strip parenthetical reminder text; keep costs as zero-delta annotations; follow the Oracle choice instruction for modal cards (Choose One, Choose Two, or Choose One or More) and select the strongest legal mode combination. Explore watermark distributions and sample cards, but require `watermark_policy.scoring_effect: 0`. Record honest role coverage, including archetypes with enablers but no explicit payoffs. The Ops prompt describes the required generation process. New policies start as `needs_review`; Ops reports review completion separately from source provenance, optional card relationships, page publication, and 17Lands availability.

## Automatic validation and security

| Workflow | When it runs | What it does | Maintainer action |
|---|---|---|---|
| **macOS CI** (`ci.yml`) | Pull requests and pushes to `main`; path-aware | Detects changes; runs Python tests, Swift tests/build, and/or predictive artifact generation as applicable. On `main`, app changes also package/verify the DMG and ZIP and publish a GitHub Release. | None for routine work. Review the job matrix and ensure the newest PR SHA completed every applicable check. |
| **Website CI** (`website-ci.yml`) | PRs touching website sources, site-generation helpers, or reviewed catalog inputs; manual dispatch | Syncs reviewed catalogs, generates archetype pages and card-score index, builds Hugo, then verifies rendered metrics for TRK/HOB/ECL/TDM and verifies the SOS Card Explorer route/catalog; once SOS metrics are published, CI requires complete score coverage. | None for normal PRs. Use manual dispatch only to diagnose or re-run a site build outside a PR. |
| **CodeQL** (`codeql.yml`) | Relevant pushes to `main`, weekly schedule, manual dispatch; workflow-definition PRs get Actions-only scan | Swift, Python, and GitHub Actions security analysis, selected by changed language. Scheduled/manual scans cover all configured languages. | Usually none. A source-code scan may report after merge; the workflow PR Actions scan is pre-merge. |
| **Cloudflare Pages** | Git integration on matching branch changes | Builds preview deployments and deploys production from `main`. | Check preview for visual/site behavior. Build Watch Paths are configured in Cloudflare, not this repository; see [CI efficiency policy](CI_EFFICIENCY.md). |

**Important:** a cancelled run is not a passing run. Check that the newest commit SHA has completed all checks required for the files changed. CodeQL is not currently a required PR status gate.

## Scheduled data maintenance

| Workflow | Schedule | Purpose | When to run manually |
|---|---|---|---|
| **Discover Limited Sets and Refresh Ops Inventory** (`discover-limited-sets.yml`) | Mondays, 10:23 UTC | Refreshes the Limited-set catalog and opens/updates an inventory PR. | When you want an immediate discovery refresh instead of waiting for the weekly run. |
| **Acquire Set Data (Recommended)** (`acquire-set-data-bundle.yml`) | Mondays, 11:23 UTC; also manual | Acquires the selected set's Scryfall metadata, available public 17Lands archive provenance, and optional Wizards guide evidence; opens/updates a source-data PR. The scheduled run uses its default TRK/PremierDraft inputs. | For a new set, a different set/event, or a specific Wizards guide URL. Select the set and event explicitly; do not assume the scheduled TRK run covers other sets. |
| **17Lands Archive Validation** (`17lands-archive-validation.yml`) | Mondays, 09:17 UTC; also manual | Downloads the selected public game/draft archives and compares independent Python reference calculations with the Swift archive probe. | After changing archive parsing/aggregation, or when investigating an archive discrepancy. Select the affected set/event. |

Scheduled times are UTC. These are data-maintenance/diagnostic tasks, not part of every PR's CI. Ops displays the last discovery timestamp and median successful workflow runtimes from recent GitHub Actions history. Draft data is generally expected around 14 days after release and Game data around 21 days; discovery probes both archives for sets with initial-analysis inputs and distinguishes verified availability from timing-based expectation.

## Manual data workflows

| Workflow | Use it when | Inputs / output |
|---|---|---|
| **Build Set Page** (`build-set-page.yml`) | Source acquisition and the Integrate Archetype Synergy PR are merged; the set has Scryfall cards, official Wizards guide evidence, reviewed archetype/card catalogs, explicit builder taxonomy, and a reviewed per-set synergy policy. | Enter the set code. The workflow refuses to run unless the synergy artifact is marked reviewed and its archetype names exactly match the reviewed catalog. It then generates the page, builds Hugo, refreshes Ops, and opens/updates a page PR. Review the page before merging. It never invents card-role relationships. |
| **Publish Canonical Card Metrics** (`publish-card-metrics.yml`) | You want to regenerate the canonical predictive + available observed metrics consumed by the app and Card Explorer. Run after source card files and archive manifests are ready. | Enter a set code or `all`, and choose an event type. The workflow discovers eligible sets from committed acquisition manifests and Scryfall card files; no per-set selector list or workflow edit is needed. `all` means every acquired set. A set with a Card Explorer route is validated after publication; a set without one can still publish metrics and have its route added later. It builds the Hugo lookup and opens/updates a publication PR. Review sample sizes, provenance, and predictive-vs-observed coverage before merging. A green workflow does not prove samples are adequate. |
| **Expand Draft Environment (Scryfall + Predictive)** (`expand-draft-environment.yml`) | Reconciliation identifies likely companion Scryfall set codes (for example, a bonus sheet or Special Guests) that should be represented in a draft environment. | Enter the primary code and the additional codes you have confirmed. The workflow reuses existing catalogs, acquires only missing Scryfall catalogs, generates predictive artifacts only for companion codes, preserves any existing observed snapshots, and writes an explicit environment manifest. It does not download or reprocess 17Lands archives or merge different printings into the primary set. |
| **Scryfall Card Catalog Enrichment** (`scryfall-card-enrichment.yml`) | Reviewed cards need current Scryfall identity/display metadata. | Choose `All` or a supported set. Produces an enrichment candidate artifact; it does not promote it. |
| **Promote Scryfall Card Enrichment** (`promote-scryfall-enrichment.yml`) | After enrichment succeeds and you have reviewed the candidate. | Supply the successful enrichment run ID. Promotes the candidate onto the selected branch and syncs the app/site catalogs. Review the resulting diff. |
| **Published Archetype Catalog Acquisition** (`published-archetype-catalog.yml`) | You want to capture official Wizards archetype-guide evidence for HOB, ECL, or TDM. | Select the set; inspect the uploaded candidate/source-evidence artifact before manually incorporating reviewed content. |
| **17Lands Archetype Performance Audit** (`17lands-archetype-audit.yml`) | You need descriptive archetype performance analysis for a set/event. | Select set and event; download the report artifact. This is analysis, not a metric publication step. |
| **17Lands Set Speed Audit** (`17lands-set-speed-audit.yml`) | You need format pace/turn-distribution analysis for a set/event. | Select set and event; download the report artifact. This is analysis, not a metric publication step. |

## Recommended end-to-end sequences

### Refresh metrics for existing sets

1. Confirm the required Scryfall card file and set manifest exist under `website/static/data/sets/{SET}/`.
2. Confirm the matching 17Lands game and draft archive manifest exists under `website/static/data/17lands/{SET}/{EVENT}/` if observed metrics are expected. Predictive-only output is valid when a complete archive pair is unavailable.
3. Run **Publish Canonical Card Metrics** with the intended set(s) and event.
4. Inspect the generated PR: set identity, card-printing coverage, predictive/observed distinction, sample sizes, and provenance.
5. Merge only after review. Website CI validates Card Explorer rendering on the publication PR.

### Add or refresh a set's source data

1. Run **Discover Limited Sets** if the set is not in the current inventory.
2. Run **Acquire Set Data (Recommended)** for the exact set and event; add the official Wizards guide URL when known.
3. Review and merge the source-data PR. Confirm Ops reports the guide as acquired when evidence was included.
4. Run **Build Set Page**. It creates a preliminary Hugo page from structured guide evidence and an explicit reviewed color taxonomy, then opens a PR and refreshes the Ops next action.
5. Review the generated names, colors, and strategy summaries against the official guide. Card relationships remain empty until independently reviewed; the builder never assigns signposts, enablers, payoffs, or supporting roles.
6. Run **Publish Canonical Card Metrics** with the acquired set code (or `all`). Eligibility is discovered from the set manifest and Scryfall card file; adding a set does not require editing a workflow selector, predictive-source allowlist, or score-index allowlist.
7. Review the Ops reconciliation section. It reports unmatched/ambiguous card names and exact Scryfall printings from sets released within seven days. These are deterministic candidates, not proof of draft membership. If a candidate is confirmed, run **Expand Draft Environment** with the primary and companion codes; if no gaps or candidates remain, expansion is not needed.

### Update reviewed card metadata

1. Run **Scryfall Card Catalog Enrichment**.
2. Review the artifact and its set coverage.
3. Run **Promote Scryfall Card Enrichment** with that exact source run ID.
4. Review the catalog diff and resulting PR/commit. Site validation runs automatically when relevant files change.

## What was retired

The **17Lands Replay Data Quality Audit** workflow was a one-time evidence-gathering task. Its HOB PremierDraft review matched 323,114 game keys one-to-one and found no deck/sideboard count mismatches or opening-hand counts exceeding main-deck counts. That result is documented in [Project State](PROJECT_STATE.md).

The Actions workflow entry is retired to keep the operator list focused. The underlying `scripts/inspect_17lands_replay_quality.py` script remains in the repository for a deliberate local recheck; it does not run in routine CI.

## Local checks

From the repository root:

```sh
# Swift package tests
swift test

# Python helper tests
python3 -m unittest discover -s scripts -p 'test_*.py'

# Hugo build and rendered Card Explorer validation
python3 scripts/sync_reviewed_card_catalog.py
python3 scripts/generate_website_archetype_pages.py
python3 scripts/build_card_scores_index.py
(cd website && hugo --minify --panicOnWarning --destination public)
python3 scripts/validate_card_explorer_output.py --public-dir website/public
```

The Hugo commands require Hugo Extended 0.147.9. For the full path-aware validation matrix, cache policy, and outstanding maintainer checks, see [CI efficiency policy](CI_EFFICIENCY.md).


Ops predictive-baseline status is derived from the `predictive` section of `website/static/data/metrics/<SET>/current.json`, the canonical artifact consumed by Card Explorer. The legacy `website/static/data/predictions/` directory is not authoritative for publication status. A predictive-only artifact (such as TRK) is still a valid baseline; missing 17Lands observations must not be reported as a missing predictive baseline.
