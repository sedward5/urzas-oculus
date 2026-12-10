# Roadmap and implementation status

## Next methodology milestone: archetype-specific synergy

- [x] Create executable schema v2 policies for all 45 archetypes across HOB, ECL, TDM, TRK, SOS, and TLA.
- [x] Add a portable JSON selector grammar and deterministic Python reference evaluator; run it against all 1,610 acquired Scryfall cards.
- [x] Audit every selector, remove unmatched speculative rules, preserve match samples, and report archetypes with enablers but no explicit payoffs.
- [x] Explore Scryfall watermark distributions; keep watermark evidence diagnostic-only with zero scoring effect.
- [x] Add reminder-text stripping, global best-mode modal aggregation, cost annotations, Ops prompt, schema tests, and the reviewed-catalog policy references.
- [ ] Human-review all six policy artifacts, including match samples, role weights, modal behavior, and watermark interpretations; change `review_status` only after approval.
- [ ] After approval, design Scoring Model 0.2.0 to consume the deterministic policies and calibrate weights against 17Lands without treating the current policy score as validated production output.

See [Archetype synergy specifications](ARCHETYPE_SYNERGY.md). Policy artifacts are not live scoring rules and do not modify published predictions.

## Follow-up after metrics pipeline epic (#103–#107)

- [x] **PR #108 — CI efficiency for AI-assisted development (merged)** — concurrency cancellation, path-aware validation, SwiftPM caching, main-only packaging, and targeted CodeQL are implemented. The seven-path maintainer validation matrix and three-PR performance measurement remain open follow-up tasks. See [CI efficiency policy](CI_EFFICIENCY.md).
  - [x] **Run cancellation and deduplication:** add concurrency groups keyed by workflow and PR/ref; cancel queued and in-progress runs for superseded commits where safe; ensure the newest commit always receives required validation; avoid duplicate push/PR triggers for the same change.
  - [x] **Batching-aware workflow design:** document one coherent push after a related batch, with concurrency cancellation as the safety net rather than treating every intermediate SHA as a required release candidate.
  - [x] **Change-aware checks:** use path filters and lightweight change detection to select Python, Swift, predictive data/artifact, app packaging, and Hugo checks. Documentation-only changes do not start macOS build/test or predictive generation. Workflow changes trigger broad validation.
  - [x] **CodeQL separation:** run security-extended Swift, Python, and Actions scans on relevant main-branch pushes, weekly, and manually. full Swift/Python PR scans are removed; workflow-definition PRs retain an Actions-only scan. The current branch configuration has no required status-check contexts; revisit if CodeQL becomes a required PR gate.
  - [x] **Caching and job cost:** cache SwiftPM build output with package, Swift-version, and source-aware keys plus restore fallbacks. Keep packaging, DMG verification, and UI screenshots on the main-branch app release path.
  - [x] **Required validation remains:** preserve Swift tests/build, Python tests, deterministic predictive artifact generation, and Hugo validation when relevant. Path filters select applicable checks; the detector always runs and skipped scopes are documented.
  - [ ] **Measurement:** capture post-change workflow runs per PR, jobs per commit/prompt session, canceled/superseded run counts, queue time, runner minutes, cache hits, and time-to-green. Compare equivalent changes and document trade-offs.
  - [ ] **Maintainer review:** test rapid consecutive commits to one PR, a docs-only change, a Python-only change, a Swift-only change, a predictive-data change, a website-only change, and a workflow/security change. Confirm old runs cancel, newest applicable checks complete, and no relevant check is skipped.

## Ops provenance and next-action clarity

- [x] Read retained Wizards guide evidence directly from each set's acquisition manifest, show acquired official guide evidence without requiring a separate review-state workflow, and show the exact official article URL.
- [x] Replace the broken Wizards search route with a durable external search fallback.
- [x] Give every set one prioritized, truthful next action in the inventory, including explicit warnings when a set has acquired archives but is not yet supported by canonical metrics publication.
- [x] Add a deterministic **Build Set Page** workflow that consumes acquired guide evidence and reviewed set taxonomy, generates a preliminary Hugo page, validates the site, and opens a review PR.
- [x] Make Ops recommend and directly link to **Build Set Page** when source data exists but the archetype page is missing; refresh Ops as part of page generation so the next task advances after merge.
- [ ] Expand the builder's explicit reviewed taxonomy to additional set structures (including multi-color and overlapping themes) before treating it as a universal set-page generator.
- [x] Add a deterministic **Build Set Page** workflow that consumes acquired guide evidence and reviewed set taxonomy, generates a preliminary Hugo page, validates the site, and opens a review PR.
- [x] Make Ops recommend and directly link to **Build Set Page** when source data exists but the archetype page is missing; refresh Ops as part of page generation so the next task advances after merge.
- [ ] Expand the builder's explicit reviewed taxonomy to additional set structures (including multi-color and overlapping themes) before treating it as a universal set-page generator.

## Set identity and visual polish
- [x] Add restrained gold set-symbol accents to set cards without background artwork or card-art overlays.
- [x] Source each symbol URL from Scryfall's discovered set metadata and carry it into the public operations inventory; newly discovered sets do not require a hand-maintained icon map.
- [x] Reuse the same symbol data subtly in the private-by-link `/ops` inventory, with a neutral fallback when metadata is absent.
- [ ] Verify current set symbols load and render in gold on desktop/mobile; confirm missing or unavailable symbols leave the card layout intact.

## Set navigation and Card Explorer presentation (UX milestone)
- [x] Consolidate the top navigation into one **Sets** entry; list supported formats by release date, newest first.
- [x] Give every set a clear pair of destinations: **Archetype Notes** and **Card Explorer**.
- [x] Keep card identity and rules text together, then place compact Oculus and 17Lands metric columns across the bottom of each card.
- [x] Replace verbose source headings with accessible source icons and hover/focus tooltips; remove redundant per-card publication-status labels.
- [x] Add independent, source-specific pick grades and sorting. The grades are relative within a set and do not combine Oculus with 17Lands.
- [ ] Validate grade behavior and card readability at desktop and mobile widths; review the grade ordering against representative cards in all four sets.
- [ ] Validate full Hugo build and rendered set pages in CI.

The Card Explorer grades are presentation-layer indices, not changes to the canonical metrics artifact. Oculus Pick Index uses baseline power (50%), role value (30%), and synergy potential (20%); it deliberately excludes context sensitivity and archetype fit because those depend on the player's evolving draft. 17Lands Pick Index ranks regularized GIH win rate within the set's published scope. Both map within-set percentile ranks to A+ through D. They are independent, retrospective/predictive evidence views—not pack-context recommendations.

Last reviewed: 2026-12-03

This page distinguishes implemented foundations from an integrated, user-ready feature. Code and tests existing does not mean a feature is connected to the macOS workflow or validated with real users.

## Card Explorer and scoring presentation (published; PR #119 verified rendered metrics)
- [x] Add set-specific card catalog routes for supported datasets (TRK, ECL, TDM, HOB), with search, color/type/rarity/mana-value filters, and sorting by name, mana value, rarity, predictive baseline, 17L regularized GIH, raw GIH, and sample size.
- [x] Add Card Explorer navigation and guide-to-explorer links.
- [x] Extend shared card-preview and card-image shortcodes with optional score labels; preserve mobile-accessible click/expand preview.
- [x] Build the score artifact read path into explorer and existing card scoring partials.
- [x] Publish canonical predictive and available empirical score artifacts for TRK, HOB, ECL, and TDM.
- [x] Validate the Hugo build and rendered Card Explorer score lookups for all four sets in CI (PR #119).

Last reviewed: 2026-12-03

This page distinguishes implemented foundations from an integrated, user-ready feature. Code and tests existing does not mean a feature is connected to the macOS workflow or validated with real users.

## Next delivery milestone: metrics generation and publication (PRs #103–#107)

PRs #103–#107 are merged. The #105 HOB PremierDraft export/reconciliation remains an explicit maintainer validation task carried into the #107 publication walkthrough. The metrics pipeline implementation and app/website integration are merged. Canonical artifacts have been published for all four supported sets, and PR #119 verified their rendered Card Explorer lookups. The remaining #105/#107 maintainer task is the HOB PremierDraft source/archive/coverage reconciliation. PR #108's CI efficiency implementation is merged; follow-up measurement and workflow validation remain open. See [Metrics Pipeline Delivery Plan](METRICS_PIPELINE_DELIVERY_PLAN.md) and [CI efficiency policy](CI_EFFICIENCY.md). Each milestone retains a resumable maintainer test plan; CI completion does not replace hands-on review.

| PR | Scope | Maintainer review focus |
|---|---|---|
| #103 | Scryfall-to-CardRecord adapter, deterministic normalized inputs, and this roadmap | Multi-face identity, optional fields, duplicate rejection, stable output hash, CLI acceptance |
| #104 | Immutable predictive runs for TRK, HOB, ECL, and TDM | Cutoffs, reviewed relationships only, independent dimensions, deterministic payload hashes |
| #105 | Empirical 17Lands artifact export — merged | Source scope, sample counts, missingness, copy-weighting, eligibility caveats |
| #106 | Canonical combined schema and validator — merged | Printing identity, source separation, deterministic serialization, invalid-artifact rejection |
| #107 | Automated publication, native app/Hugo integration, complete docs and website content — merged | Run publication; reconcile HOB PremierDraft archives/coverage; verify app/site byte identity and rendering |

**Post-merge validation for #107:** run the publication workflow, review predictive-only TRK and observed historical sets, complete the HOB PremierDraft source/archive/coverage reconciliation, and verify the app resource bytes match the website artifact. The implementation, documentation, and public content changes are merged; successful automation alone does not establish adequate samples or complete the maintainer review.

## CI operations follow-up (PR #120)

- [ ] Add a single operator runbook covering automatic checks, scheduled data maintenance, and manual acquisition/analysis workflows.
- [ ] Retire the completed one-time replay-quality audit from the Actions menu while retaining its script for local rechecks.
- [ ] Validate that the remaining workflows have clear ownership, triggers, and safe manual-run instructions.

## Current milestone: Phase 0 real-world capture validation

The macOS app is distributed through automated GitHub Releases as a DMG and ZIP. Builds are ad-hoc signed, not Developer ID signed or notarized; macOS may warn on first launch. See [distribution](DISTRIBUTION.md). The immediate action is maintainer-led testing of the installed app during a representative Arena draft. See [the project-state handoff](PROJECT_STATE.md) for accumulated data findings and durable product decisions.

**In progress.** The ScreenCaptureKit prototype is merged. The next step is a representative Arena draft recording from the target Mac.

- [x] Enumerate visible, shareable windows.
- [x] Suggest likely iPhone Mirroring windows using an advisory heuristic.
- [x] Allow manual target selection.
- [x] Capture a still frame of the selected window.
- [x] Capture a bounded three-second sequence (up to 4 fps, maximum 20 frames).
- [ ] Confirm window identification on the target Mac.
- [ ] Review recording with pack changes and scrolling.
- [ ] Confirm frames contain only the selected window and preserve card text/detail.
- [ ] Record dimensions, frame cadence, repeated/dropped frames, and permission behavior.
- [ ] Decide whether capture is suitable for OCR and whether continuous capture is needed.

**Exit decision:** begin recognition only after reviewing actual captured frames. Compilation and unit tests do not establish real-world capture quality.

## Implemented foundations

### Local card and dataset storage
- [x] SQLite reference store and dataset snapshot/provenance model.
- [x] Scryfall default-cards importer with streaming JSONL ingestion.
- [x] Distinct Scryfall printing, Oracle, and Arena identifiers.
- [x] 17Lands public dataset catalog discovery and archive metadata.
- [x] Official gzip CSV downloading and streaming parsing.
- [x] Game-level metric aggregation, including copy-weighted facets and overall baseline.
- [x] Draft-level ALSA/ATA aggregation, including pack-wheel handling and secondary picks.
- [x] Dataset freshness and recommendation-readiness evaluation.

### Metric verification
- [x] Independent Python reference implementation and Swift/Python comparison tooling.
- [x] HOB PremierDraft archive validation workflow and successful validation artifact.
- [x] Manual review of physical pack return, last-seen behavior, ALSA averaging, secondary picks, duplicate copies, and incomplete pack handling.
- [x] Replay schema audit script and manually triggerable workflow.
- [x] Reviewed HOB replay audit: all 323,114 game keys matched replay keys one-to-one.
- [x] Run replay-backed deck/sideboard/opening-hand consistency audit (323,114 game keys matched one-to-one; no deck/sideboard count mismatches or opening-hand counts exceeding main-deck counts).
- [ ] Establish a defensible whole-game eligibility rule consistent with 17Lands definitions.

**Important limitation:** the game importer currently aggregates rows with valid win outcomes; it does not exclude inconsistent games as a whole. The public wide CSV has no documented game-valid/deck-linked flag. Do not claim exact 17Lands parity. Replay key matching does not itself establish upstream eligibility. See [metric semantics](17lands-metric-semantics.md).

### Draft domain foundation
- [x] Append-only event model.
- [x] Pack observations and player pick events.
- [x] Corrections as new events referencing original picks.
- [x] Event validation and deterministic replay tests.
- [ ] Persistence and session recovery.
- [ ] Recognition and UI integration.
- [ ] Real-draft usability testing.

### Recommendation foundation
- [x] Shared platform-independent Swift evaluator.
- [x] Dataset readiness and snapshot compatibility checks.
- [x] Regularized standalone GIH WR baseline using a same-scope overall baseline.
- [x] Explicit exclusions for missing or incompatible candidate data.
- [x] Deterministic results with scoring configuration, engine/schema versions, and explanations.
- [ ] Review/tune prior weight against held-out data.
- [ ] Integrate recognized pack candidates and draft state into the app.
- [x] Document prediction model v1: five independent dimensions, multi-label roles, evidence/confidence, rate assessment, immutable predictions, and later calibration.
- [x] Add deterministic structural role suggestions in the shared Swift core and a local batch CLI.
- [x] Implement the first experimental feature-rule predictor (`predictive-rules-0.1.0`) with five independent dimensions and no aggregate grade.
- [x] Preserve top-level and multi-face creature stats as normalized Scryfall features; rarity is excluded from scoring.
- [x] Expose per-set prediction output through `CardEvaluationTool --predictions`, with optional explicit reviewed relationship input.
- [x] Add separate predictive-dimension and empirical-17Lands presentation to the macOS cockpit mockup and Hugo archetype cards. The website renders only when a published score artifact exists.
- [ ] Review feature rules and ordinal anchors against TRK; record false positives, false negatives, and low-confidence cases.
- [x] Add reviewed relationship-catalog ingestion to the shared Swift predictive artifact generator; match only reviewed relationships by Scryfall printing ID.
- [x] Add immutable, cutoff-aware prediction-run artifacts, source manifests/hashes, stable run IDs, and canonical prediction output (PR #104; merged and CI-validated).
- [ ] Generate a pre-release TRK prediction using only inputs available at a declared cutoff.
- [ ] Generate retrospective HOB, ECL, and TDM runs with historical cutoffs.
- [ ] Compare pick behavior, play rate, and game performance separately, including coverage, sample counts, missingness, and outliers.
- [ ] Establish held-out model-version regression tests across historical sets; report gains and regressions.
- [ ] Integrate pool synergy, set speed, curve, and deck-needs factors only after explicit input contracts and tests.

The 17Lands evaluator remains a separate empirical baseline; its regularized GIH score requires compatible observed data and is unavailable pre-release. The predictive engine is an experimental deterministic rules model, not a trained statistical model and not yet validated against Limited outcomes. It emits independent ordinal dimensions, not a combined pick grade. See [PREDICTION_SCORING_MODEL.md](PREDICTION_SCORING_MODEL.md). GIH observations are copy-weighted, not independent game samples.

## Product UX design

- [x] Define draft cockpit product direction: current pack, evolving deck, and strategic context.
- [x] Define pre-draft set/event selection, data readiness, and optional archetype briefing.
- [x] Define progressive pack observation, unresolved-card states, explicit pick confirmation, and pack history/wheel behavior.
- [x] Define deck summary and future archetype/splash guidance expectations.
- [ ] Validate the proposed workspace hierarchy against real capture dimensions and a complete recorded draft.
- [ ] Implement the draft-session shell and state projections after Phase 0 capture validation.
- [ ] Usability-test card scanning, pick confirmation, pack history, and deck visibility.

The accepted product UX direction is documented in [DRAFT_COCKPIT_UX.md](DRAFT_COCKPIT_UX.md). Design definition is complete; implementation is not. The static mockup now has improved partial-scan/unresolved-card presentation, and macOS CI can capture a deterministic screenshot artifact for visual review. This does not change the Phase 0 capture-validation gate.

## Analysis and production plan

The bounded data-analysis sequence and production checkpoint are documented in [ANALYSIS_AND_PRODUCTION_PLAN.md](ANALYSIS_AND_PRODUCTION_PLAN.md).

The reviewed published archetype catalog records HOB, ECL, and TDM taxonomies from official Wizards overview images. HOB has five two-color archetypes; ECL has five featured two-color typal archetypes plus five overlapping two-color mechanical themes; TDM has five three-color clans plus five overlapping two-color themes. The reviewed card catalog contains 62 source-backed relationships (HOB 26, ECL 19, TDM 17), all enriched with Scryfall identity and display metadata. These are reviewed design-intent relationships, not empirical pick or performance claims, and do not currently affect recommendations. The HOB PremierDraft set-speed baseline is recorded in [ANALYSIS_AND_PRODUCTION_PLAN.md](ANALYSIS_AND_PRODUCTION_PLAN.md) from successful workflow run [44861481947](https://github.com/sedward5/urzas-oculus/actions/runs/44861481947). The historical user win-rate bucket terminology and missing-value count are corrected. A first reproducible two-color archetype-proxy audit is implemented in `scripts/analyze_17lands_archetypes.py`, with manual workflow `17lands-archetype-audit.yml`. Run it for HOB PremierDraft and review its artifact before drawing conclusions. Lane inference remains a separate follow-on analysis. These are cockpit enhancements, not reasons to hold the first useful production release indefinitely.

## Next phases

### Phase 1 — Recognition prototype
After capture review: define pack/card regions; run local Vision OCR while preserving text, coordinates, and confidence; resolve card candidates using local Scryfall metadata; and expose ambiguous results for correction.

Exit criteria: representative pack contents can be collected across scrolling, uncertainty is visible, and recognition never changes authoritative draft history by itself.

### Phase 2 — Draft tracking workflow
Persist append-only events and recover sessions; connect recognition observations to pack events; capture player selections separately; support correction and replay; derive the drafted pool from event history; and test complete drafts against reviewed recordings.

The core event model exists; persistence and end-to-end integration do not.

### Phase 3 — Data readiness and recommendation integration
Resolve or bound the 17Lands game-eligibility gap; validate current upstream archive shapes and freshness; connect exact card IDs from draft state to local records; make readiness failures understandable; and test reproducible recommendations from recorded draft state and pinned snapshots.

### Phase 4 — Integrated draft companion
Integrate capture, recognition, draft tracking, data readiness, and recommendations. Validate with real drafts before calling it release-ready.

### Phase 5 — Public data views
The Hugo site is deployed at [urzas-oculus.pages.dev](https://urzas-oculus.pages.dev/). It currently introduces the project. Later it may present versioned static statistics or recommendation artifacts generated by the shared Swift evaluator. The website must not duplicate scoring logic.

## Future platform expansion

iPhone Mirroring is the initial capture target. Native macOS Arena capture is a possible later capture source, not a separate product. Keep recognition, draft events, data, and scoring independent of capture-source details. Desktop layout profiles and capture-source abstraction require their own implementation and validation.

## Release readiness

Do not describe Oculus as a complete draft companion until capture is validated with representative real drafts; OCR/card recognition works across pack scrolling and has a correction path; draft history persists and reconstructs the correct pool; recommendations consume the current pack and compatible local snapshots; readiness and metric limitations are visible; a complete draft has been tested by a real user; and documentation matches shipped behavior.


## Predictive model and operations console (new priority)

- [x] Publish a static, unlinked `/ops` inventory with set acquisition, archetype image, Wizards guide, public 17Lands freshness, prediction artifact, and GitHub Actions status.
- [x] Add immutable, cutoff-aware prediction-run artifacts and deterministic canonical output in shared Swift core; CI generates run-scoped bundles for all four supported sets (PR #104; validation pending).
- [x] Implement the first experimental algorithmic card feature model in shared Swift core; normal runs do not require manual per-card ordinal ratings.
- [ ] Generate a cutoff-valid pre-release prediction for TRK and retrospective predictions for HOB/ECL/TDM.
- [ ] Add comparison reports for pick behavior, play rate, and game performance separately, including sample sizes and coverage.
- [ ] Surface outliers and review annotations without allowing LLM/human analysis to mutate frozen predictions.
- [ ] Establish model-version regression tests across historical sets and held-out observations.
- [x] Add separate predictive and empirical score display surfaces to the macOS cockpit mockup and website; production artifact publication and live app wiring remain open.

The `/ops` inventory is implemented as a static, read-only page; its processed-data status is driven by explicit per-event manifests, separate from ephemeral raw archive inputs. The closed learning loop is a primary product direction. 17Lands is the observation/evaluation layer, not a source of pre-release prediction features. Model changes are deterministic, versioned, and replayable. See [PROJECT_STEERING.md](PROJECT_STEERING.md) and [PREDICTION_SCORING_MODEL.md](PREDICTION_SCORING_MODEL.md).


## Ops canonical predictive status

- [x] Derive predictive-baseline availability from the canonical per-set metrics artifact used by Card Explorer, not only the legacy `predictions/` directory.
- [x] Treat predictive-only publication as available when no 17Lands observed archive exists (TRK).
- [ ] Verify the Ops work queue against all four canonical set artifacts after publication.


## Predictive scoring role-detection foundation (PR in review)

- [x] Expand the global detection registry with typed functional role detectors for removal, card advantage, ramp, fixing, evasion, finisher, sweeper, and recursion.
- [x] Allow multiple global detectors to establish the same role without inflating distinct-role value.
- [x] Evaluate role detections in the shared Swift scoring engine and preserve matched detector evidence in predictive artifacts.
- [x] Keep archetype relationship roles separate from functional Limited roles; retain existing reviewed archetype mappings and review flags.
- [x] Include global role detections in the generated detection catalog before archetype associations exist.
- [x] Update internal steering and ADRs; defer public methodology changes to the next scoring-methodology release.
- [ ] Review role detector coverage and false positives across acquired set card catalogs.
- [ ] Validate generated 0.2.0 predictive artifacts and compare role-value deltas across TRK, HOB, ECL, TDM, SOS, and TLA.
