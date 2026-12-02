# Metrics generation and publication delivery plan

**Delivery window:** PRs #103–#107  
**Status:** PRs #103–#106 are merged; PR #107 is in progress. PR #105 implementation and CI are complete. Its manual HOB PremierDraft export/reconciliation remains a maintainer validation task in #107's publication walkthrough. PR #108 CI optimization remains sequenced after #107. CI optimization is tracked separately as #108 after #107. Each PR is independently reviewable and should remain small enough to complete in a short work session.  
**Product goal:** Publish explainable, versioned card metrics from shared Oculus data and scoring logic. The native app and Hugo site consume the same artifacts; neither presentation layer reimplements scoring.

## Product and data contracts

Keep these evidence sources separate:

- **Predictive:** deterministic experimental rules using normalized Scryfall card features and explicitly reviewed archetype relationships. This is available before release. It is not a trained model, a probability, or a combined pick grade.
- **Observed:** 17Lands-derived measurements with explicit event/population/date scope, coverage, and sample counts. These are unavailable before compatible observations exist. Current aggregation must not be described as exact 17Lands parity because whole-game eligibility is unresolved.
- **Identity:** join records by Scryfall printing ID. Oracle ID is a secondary cross-printing identity, not a replacement for printing identity.
- **Missingness:** absent data stays absent. Never serialize an unavailable metric as zero.
- **Time:** every generated run records its source cutoff and immutable provenance. A retrospective run must not use information newer than its declared cutoff.
- **Presentation:** show modelled and observed values in distinct sections with clear labels and caveats. No aggregate score is introduced.

## PR sequence and maintainer review checklist

### PR #103 — Input adapter and roadmap (this PR)

**Purpose:** Establish a deterministic path from the reviewed Scryfall catalog to normalized `CardRecord` input accepted by `CardEvaluationTool`. This PR also records the full delivery plan and the review tasks below.

**Implementation scope**
- Add the `ScryfallCardAdapter` Swift executable and shared core adapter. It reads a pinned, single-set Scryfall card JSON array or JSONL input and emits a sorted `[CardRecord]` JSON file plus a separate manifest. It reuses the existing Scryfall DTO and core `CardRecord` model rather than defining a second card schema.
- Require one explicit set code; reject malformed lines, duplicate printing IDs, empty inputs, and any record whose set identity disagrees with the requested set.
- Preserve multi-face cards and relevant Scryfall identity/feature fields. Do not flatten away adventure, MDFC, transform, or other multi-face semantics.
- Keep reviewed archetype relationships as a separate explicit input. Never infer relationships from color identity or card text.
- Emit byte-stable, sorted card JSON and a separate concise manifest with schema version, set, SHA-256 of the exact source bytes, card count, source name, optional upstream `updated_at`, and adapter version. Source update timestamps remain in the upstream set-data manifest and are not fabricated by this adapter.
- Do not generate or publish scores in this PR.

**Maintainer test plan**
- [ ] Run adapter tests for a normal card, a multi-face/adventure card, a sparse card with omitted optional fields, and a non-integer mana value.
- [ ] Verify printing ID and Oracle ID remain distinct and intact; confirm cards are sorted by printing ID.
- [ ] Verify duplicate IDs and wrong-set records fail loudly.
- [ ] Run the adapter twice on identical input and compare output hashes byte-for-byte.
- [ ] Run `swift run ScryfallCardAdapter --input <set-cards.json --set TRK --output /tmp/trk-cards.json --manifest /tmp/trk-manifest.json --source-updated-at <upstream-updated_at>`.
- [ ] Run `swift run CardEvaluationTool --input /tmp/trk-cards.json --predictions` and confirm one prediction per input printing ID.
- [ ] Spot-check a sample against Scryfall source data, including at least one multi-face card.
- [ ] Confirm no 17Lands fields or inferred archetype relationships enter predictive input.

**Review checklist**
- [ ] Does the adapter reuse core decoding/types instead of maintaining a second card schema?
- [ ] Are source timestamps and hashes retained?
- [ ] Are failures actionable and missing optional values handled without inventing defaults?
- [ ] Are deterministic output and multi-face behavior covered by automated tests?

**Exit criteria:** normalized TRK input is reproducible, validated, and accepted by the existing prediction CLI. No score artifact is published yet.

### PR #104 — Predictive run artifacts

**Purpose:** Generate immutable, reproducible predictions for TRK, HOB, ECL, and TDM from pinned source snapshots. TRK is a prediction-only set at this stage; HOB, ECL, and TDM also receive only their explicitly reviewed archetype relationships.

**Implementation scope**
- Add a shared-core `PredictiveArtifactGenerator` and `PredictiveArtifactTool` executable. The tool consumes normalized `CardRecord` JSON, its #103 adapter manifest, the set acquisition manifest, and the reviewed relationship catalog.
- Match relationships only by Scryfall printing ID. Include only records with `review_status: reviewed`; reject duplicate reviewed identities, duplicate relationships, unknown printing IDs, and set mismatches. Missing relationship sets (currently TRK) produce valid predictions with no archetype fits.
- Record model version, adapter version, exact source-card hash, a canonical Scryfall-only snapshot descriptor hash, a canonical hash of the effective reviewed relationships (excluding unreviewed candidates and unrelated catalog metadata), source acquisition timestamp, declared cutoff, prediction payload hash, card/relationship counts, and limitations. The Scryfall descriptor excludes unrelated 17Lands manifest fields so empirical-data updates cannot change predictive run identity.
- Derive a stable run ID from the set, model/adapter versions, exact input hashes, relationship catalog hash, and cutoff. Keep the generation timestamp in the manifest but outside the run identity and prediction payload so repeated runs remain byte-reproducible.
- Require the declared cutoff to be at or after the set catalog's `generated_at` acquisition timestamp. Do not mislabel that acquisition timestamp as Scryfall's upstream `updated_at`.
- Explicitly document that a pinned source snapshot is reproducible but does not, by itself, reconstruct every fact that was publicly knowable at an earlier historical date. The relationship catalog is separately versioned by its exact hash.
- Generate per-set outputs under `runs/<SET>/<RUN_ID>/` in CI and upload the four-set bundle for maintainer inspection (90-day GitHub Actions artifact retention). Refuse to overwrite an existing run directory with different bytes.
- Do not publish website/app current pointers or integrate either consumer in this PR; permanent publication and consumer integration remain #107.

**Maintainer test plan**
- [ ] Run `swift test` and review predictive artifact generator tests.
- [ ] Confirm the CI artifact contains exactly four run directories: TRK, HOB, ECL, and TDM, each with `predictions.json` and `manifest.json`.
- [ ] Confirm each prediction count equals the normalized input card count and each printing ID appears exactly once.
- [ ] Generate TRK twice from the same pinned inputs; compare prediction payload bytes, payload hashes, and run IDs. Generation timestamps may differ.
- [ ] Verify the source snapshot timestamp is recorded as acquisition time and a cutoff earlier than that timestamp is rejected.
- [ ] Confirm TRK has no archetype fits unless reviewed relationships are added to the source catalog.
- [ ] Confirm changes to unreviewed candidates or unrelated 17Lands manifest metadata do not alter predictive payloads or run IDs.
- [ ] Confirm HOB/ECL/TDM archetype fits use only explicitly reviewed relationships; compare relationship counts against the source catalog.
- [ ] Confirm all five dimensions remain independent ordinal 1–5 values and no aggregate grade is emitted.
- [ ] Confirm no rarity, pick, win-rate, or 17Lands observation enters predictor inputs.
- [ ] Review representative cards across colors, rarities, types, multi-face layouts, and archetype roles.
- [ ] Record false positives, false negatives, and low-confidence cases for future model review.

**Review checklist**
- [ ] Can a reviewer reproduce a run from its manifests and exact input files?
- [ ] Is the model clearly labelled experimental and uncalibrated?
- [ ] Are missing dimensions and archetype fits represented as unavailable/absent rather than zero?
- [ ] Are historical artifacts immutable within their run ID, with generation time excluded from deterministic identity?
- [ ] Does the documentation avoid claiming a reconstructed historical knowledge state where source evidence does not support it?

**Exit criteria:** CI produces four inspectable per-set prediction bundles with manifests, stable run IDs, and deterministic payload hashes. Durable publication and app/website consumption are deferred to #107.

### PR #105 — Empirical 17Lands artifact export

**Purpose:** Export observed metrics from the existing verified ingestion and aggregation pipeline without mixing them into predictive scores.

**Implementation scope**
- Add `EmpiricalArtifactTool`, a deterministic JSON exporter over the existing `LocalDataStore`; do not reimplement 17Lands aggregation.
- Export only records belonging to one exact imported snapshot and scope (set, format/event type, user group, optional color filter). Require both game and draft components plus the matching unweighted game baseline from that same snapshot.
- Export raw GIH, regularized GIH, copy-weighted sample counts, GP/GP WR, OH/OH WR, GD/GD WR, GNS/GNS WR, IIH, play rate, ALSA, and ATA where present. Regularization uses the existing documented same-scope baseline and an explicit prior-weight argument.
- Include archive filename and caller-supplied SHA-256, upstream update time when known, local import time, snapshot ID, generation time, scope, baseline counts/rate, regularization configuration, and limitations.
- Preserve missing metrics as JSON null/absent values. Include printing identity when the imported card-name link is unambiguous; retain card name for unlinked/ambiguous records.
- Keep copy-weighted GIH semantics explicit; do not describe copy observations as independent game samples.
- Preserve the caveat that exact upstream whole-game eligibility parity is not established. Date-range fields are provenance labels only; do not claim them unless the acquisition manifest supports them.
- Do not manufacture empirical values for TRK or any set/event without compatible published observations.

**Export command template**

```bash
swift run EmpiricalArtifactTool \\
  --database /path/to/oculus.sqlite \\
  --set HOB --event PremierDraft --user-group all \\
  --snapshot <shared-game-and-draft-snapshot-id> \\
  --game-archive /path/to/game.csv.gz \\
  --draft-archive /path/to/draft.csv.gz \\
  --prior-weight 40 \\
  --output /tmp/hob-empirical.json
```

The exporter computes SHA-256 directly from both supplied archive files and reads import/source-update timestamps and record counts from the matching stored dataset components. The supplied archive files must be the exact files used to create that database snapshot; the current database schema does not independently persist archive hashes, so this relationship remains a maintainer verification step. Optional `--date-start`/`--date-end` values are descriptive scope labels and must only be supplied when supported by source metadata. The default display format is `Limited` and can be overridden with `--format`.

**Maintainer test plan**
- [ ] **Deferred maintainer validation for #107:** Generate an empirical artifact for a known imported set/event (HOB PremierDraft) using `EmpiricalArtifactTool`; record the exact database snapshot ID, both source archive filenames/hashes, source update times, import times, and prior weight.
- [ ] **Deferred maintainer validation for #107:** Reconcile card counts, metric values, regularized GIH, and sample counts against the source store, baseline, and existing audit outputs.
- [ ] Confirm export rejects missing game baseline, missing game/draft components, mixed snapshot identity, and empty/incompatible scope.
- [ ] Confirm repeated export from identical inputs is deterministic apart from `generatedAt`; compare canonical metric payloads and provenance.
- [ ] Verify scope fields distinguish format, event type, population/rank, and date range when those fields exist.
- [ ] Verify cards with no observations have absent metrics and are not represented as 0%.
- [ ] Verify incompatible or stale datasets are marked unavailable or caveated, not silently combined.
- [ ] Confirm GIH copy-weighting, prior weight, baseline scope, and eligibility caveats appear in the artifact and report.
- [ ] Confirm no empirical metric is used as an input to the predictive engine.

**Review checklist**
- [ ] Is every observed value traceable to an archive and aggregation version?
- [ ] Are sample count and scope adjacent to the displayed rate?
- [ ] Are missingness and exclusions visible?
- [ ] Does the documentation avoid claiming exact 17Lands parity?

**Exit criteria:** at least one empirical artifact can be reproduced and audited; unsupported sets remain explicitly unavailable.

### PR #106 — Canonical combined schema and validation (merged)

**Purpose:** Define one stable, versioned per-set artifact contract for both app and website while preserving predictive and observed evidence as independent sources.

**Implementation scope**
- Add a shared-core `CombinedMetricsValidator` and `CombinedMetricsTool` CLI. The tool accepts the #104 predictive manifest plus predictions and/or a #105 observed artifact; it emits one canonical sorted JSON document.
- Use schema version 1 and an explicit artifact type. Reject unsupported versions and malformed required fields; do not guess or silently migrate.
- Keep source-level provenance in separate `predictive` and `observed` sections. Retain predictive run ID, model version, cutoff and original manifest; retain observed snapshot ID, scope, generation time and original empirical artifact.
- Join per-card records only by Scryfall printing ID. Preserve Oracle ID as secondary identity; never merge distinct reprints by Oracle ID. Cards present in only one source remain present with the other section absent.
- Preserve all original predictive dimensions and observed metrics without calculating a combined grade. Missing values remain null/absent.
- Validate set identity, duplicate printing IDs, prediction counts, score dimensions (integer 1–5), observed rates (fractions 0–1), non-negative counts, and required provenance.
- Emit deterministic JSON using sorted keys and stable card ordering; provide a SHA-256 of the exact canonical bytes.
- Keep app/Hugo consumption and publication workflows out of this PR; those remain #107.

**Maintainer test plan**
- [ ] Validate predictive-only, observed-only, and combined fixtures.
- [ ] Verify cards unique to either source remain present and are not joined by Oracle ID.
- [ ] Verify missing observed metrics remain absent/null and are never converted to zero.
- [ ] Reject duplicate printing IDs in either source, set mismatches, invalid 1–5 predictive dimensions, observed rates outside 0–1, negative counts, prediction-count mismatch, and malformed manifests.
- [ ] Reject unsupported combined schema versions explicitly.
- [ ] Verify predictive run ID/cutoff and observed snapshot/scope remain distinct and traceable after serialization.
- [ ] Run canonical serialization twice and compare bytes and SHA-256.
- [ ] Run `swift test` and invoke `CombinedMetricsTool` without arguments to confirm its usage contract.
- [ ] Confirm no app or website integration/publication is introduced before #107.

**Review checklist**
- [ ] Is printing identity the only join key?
- [ ] Are predictive and observed provenance independently retained?
- [ ] Are partial source availability and missing metrics represented honestly?
- [ ] Are all score scales and rates validated without inventing defaults?
- [ ] Is the versioning policy explicit and fail-closed?

**Exit criteria:** one validated, deterministic artifact contract with shared-core validator, CLI, fixtures and documented compatibility policy.

### PR #107 — Automated publication, app/web integration, and milestone documentation (in progress)

**Purpose:** Complete the end-to-end metrics milestone. Generate, validate, publish, consume, and explain the artifacts.

**Implementation scope**
- Add a manually dispatched, reproducible GitHub Actions workflow that builds artifacts from pinned inputs and the shared Swift core. The workflow supports one set or all supported sets; it downloads only archives declared in retained manifests and verifies hashes and byte counts before importing.
- Separate generation from publication. Publish only after schema validation and deterministic checks pass.
- Preserve immutable historical runs and update a stable per-set `current.json` only after validation; commit the current pointer, immutable run, Hugo lookup index, operations inventory, and app resource copy together.
- Integrate the same canonical JSON bytes into the macOS app's offline Card Metrics tab and Hugo Card Explorer; presentation code must not calculate scores. A new app build is required to distribute a later refreshed bundle.
- Display predictive and observed metrics separately, with confidence, sample counts, scope, provenance, and caveats.
- Handle predictive-only, observed-only, combined, stale, and unavailable states.
- Add complete documentation updates: architecture, artifact schema, source provenance, cutoff semantics, generation/re-run instructions, publication/recovery procedure, known limitations, and maintainer checklist.
- Add complete website content updates explaining the milestone: what predictive scores mean, what 17Lands metrics mean, why they are separate, when each is available, how to interpret confidence/sample sizes, provenance/cutoffs, known caveats, and links to methodology/source documentation.
- Update the project landing page, Card Explorer help/intro, relevant archetype pages, and operations/status view where appropriate. Do not imply the experimental predictor is calibrated or that empirical data is available for every set.
- Make `/ops` a maintainer-facing, per-set coverage dashboard that answers whether each set needs a 17Lands public-data collection visit. Show predictive artifact status/version/cutoff; observed 17Lands availability and scope (format, event/population, date range); sample/coverage counts; last successful import and artifact generation; source freshness; and explicit readiness states such as missing, partial, stale, current, or not yet eligible. Distinguish 'no compatible public data exists' from 'data exists but has not been imported' and from 'data is imported but coverage/sample size is weak.' Include a clear next-action/collection-priority signal based on actual coverage gaps and set lifecycle—not an invented quality score. Link each status to the relevant run, source manifest, and import/audit details. A successful workflow must never be presented as proof that a set has adequate public data.

**Maintainer test plan**
- [ ] Run the workflow manually for all supported sets (or one set at a time); inspect all generated artifacts.
- [ ] Complete the carried-forward HOB PremierDraft manual validation: verify archive hashes, snapshot identity, both imported facets, baseline, card/sample coverage, linked/unlinked printing IDs, and spot-check regularized GIH against an independent calculation.
- [ ] Confirm failed validation prevents publication and leaves the current pointer unchanged.
- [ ] Confirm a successful run preserves the previous immutable artifact and advances only the intended current pointer.
- [ ] Download published artifacts and verify hashes against workflow outputs.
- [ ] Test predictive-only, observed-only, combined, stale, and unavailable states in both app and website.
- [ ] Confirm the app's bundled artifact is byte-identical to the website's immutable/current artifact; confirm the app view remains offline.
- [ ] Verify Card Explorer search/filter/sort still works when score data is absent or partial.
- [ ] Review all public copy for accurate distinction, scope, confidence, sample size, cutoff, and caveats.
- [ ] Verify the website does not duplicate scoring calculations and the Hugo lookup index preserves canonical values unchanged.
- [ ] Complete a maintainer walkthrough from source selection through publication and rollback/recovery.
- [ ] Review `/ops` across sets representing no public 17Lands data, data available but not imported, partial/low-coverage data, stale imports, and healthy current coverage; confirm each state gives the maintainer an accurate next action.
- [ ] Verify collection priority is traceable to visible coverage/freshness facts and never treats workflow success as evidence of adequate public data.

**Review checklist**
- [ ] Is publication atomic and gated by validation?
- [ ] Can a maintainer reproduce and recover a run without editing generated JSON by hand?
- [ ] Do app and website consume the same artifact version?
- [ ] Do docs and website describe the behavior actually shipped?
- [ ] Are all unavailable metrics visibly unavailable, never zero-filled?

**Exit criteria:** end-to-end automated publication works; native app and website consume the same versioned artifacts; public docs and website content explain the completed milestone and its limitations.

## Post-epic CI follow-up — PR #108

The CI optimization is deliberately sequenced after #107 so the metrics pipeline ships first. The target is to reduce the number of redundant workflow runs created by rapid AI-assisted commit sequences, not merely to make one run faster. See [the roadmap](ROADMAP.md) for the detailed implementation and acceptance checklist. Preserve required tests and security scanning; optimize scheduling, selection, caching, and workflow boundaries rather than weakening validation.

## How to work through this plan in short sessions

Each PR has a maintainer test plan that can be completed in separate sittings. Before starting a PR, read its scope and checklist. During implementation, check off only automated tests that the CI actually runs. After merge, return to the maintainer checklist and complete the hands-on review. Do not mark an exit criterion complete solely because CI passed.

**Session rule:** one PR at a time. If a session ends mid-PR, leave a short handoff comment with the current branch, last successful test, failing test (if any), and the next single action. The PR description should link back to this plan and identify which checklist items remain for the maintainer.
