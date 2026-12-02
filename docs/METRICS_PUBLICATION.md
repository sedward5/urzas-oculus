# Canonical metrics publication runbook

This runbook describes the end-to-end publication workflow added in PR #107. It is a maintainer operation, not a runtime dependency of a draft.

## What gets published

For each selected set, the workflow builds a schema-v1 canonical artifact using the shared Swift core. It preserves independent predictive and observed sections, joins only by Scryfall printing ID, and fails closed on invalid input.

- Immutable files: `website/static/data/metrics/{SET}/runs/{GITHUB_RUN_ID}-{ATTEMPT}.json`
- Stable current artifact: `website/static/data/metrics/{SET}/current.json`
- macOS offline copy: `Sources/UrzasOculusApp/Resources/Metrics/{SET}.json`
- Hugo lookup index: `website/data/card_scores.json`, derived directly from current canonical artifacts without changing metric values.
- Operations inventory: `website/static/data/ops/limited-sets.json`

Raw 17Lands archives and the temporary SQLite database are ephemeral workflow inputs. They are never committed or copied to the website.

## Run publication

1. Open **Actions → Publish Canonical Card Metrics → Run workflow**.
2. Select one set or `all`. Choose the desired event type (default `PremierDraft`).
3. The workflow generates the predictive run from the checked-in Scryfall source manifest and reviewed relationship catalog.
4. If a retained 17Lands archive manifest exists for that set/event, it downloads only the declared game and draft archives. Both SHA-256 and byte count must match the checked-in provenance manifest; gzip integrity is checked before import. If no compatible archive manifest exists, the artifact remains predictive-only.
5. The Scryfall adapter normalizes the pinned card file. The same shared Swift importers build a temporary SQLite snapshot from the verified game and draft CSV archives. `EmpiricalArtifactTool` exports the observed artifact from that snapshot.
6. `CombinedMetricsTool` builds and validates the canonical artifact. The workflow creates immutable run files and advances `current.json` in the same Git change.
7. The Hugo lookup index and operations inventory are rebuilt. The site is built before any publication commit is made.
8. If run from a feature branch, generated files are committed back to that branch (useful for the initial #107 maintainer walkthrough). If run from `main`, the workflow opens a separate publication PR. Review the artifact and sample coverage before merging.

A failed download, hash check, importer, schema validator, Hugo build, or test prevents the generated files from being committed. An existing current artifact is not advanced on failure.

## Reproducibility and source provenance

The archive manifest is the authority for source URL, SHA-256, and expected byte count. The workflow refuses a changed archive rather than silently using new data under an old manifest. The importer receives the exact downloaded files whose hashes were checked. The snapshot ID is derived from set, event, population, and both archive hashes.

The current retained 17Lands manifests do not consistently provide an upstream source-updated timestamp. In that case the artifact records import time and archive hashes, but does not invent a source publication date. A manifest's local `generated_at` is acquisition time, not necessarily the source's own last-updated time.

The observed exporter preserves raw and regularized GIH, game and draft facets, baseline, coverage, archive hashes, import timestamps, and limitations. The regularization prior weight is currently 40 and remains explicit in the artifact. GIH observations are copy-weighted, not independent games.

## Verify a publication

For every set in the run:

- [ ] Confirm the canonical artifact has `schemaVersion: 1` and the expected set code.
- [ ] Confirm predictive run ID, model version, and cutoff match the immutable predictive run.
- [ ] When observed data exists, confirm event, population, snapshot ID, baseline, coverage, archive hashes, and import timestamps.
- [ ] Confirm each archive hash and byte count match the retained source manifest.
- [ ] Inspect `metricsWithGIHSample`, `metricsWithDraftSample`, linked/unlinked printing counts, and card coverage. Workflow success is not evidence that samples are adequate.
- [ ] Confirm cards absent from one source remain absent for that source; no zero-filling or combined grade appears.
- [ ] Confirm immutable run JSON and `current.json` are byte-identical for the new publication.
- [ ] Confirm the app resource copy is byte-identical to the canonical website artifact.
- [ ] Confirm the Hugo lookup index preserves the canonical card payloads and the site renders the expected set pages.
- [ ] Review the per-set `/ops` status and next action.

## HOB PremierDraft maintainer validation carried forward from #105

The workflow now automates the HOB export using the exact source archives declared in the retained HOB PremierDraft manifest. Complete this explicit review before considering HOB observed publication verified:

- [ ] Check the downloaded game and draft SHA-256 values against the HOB manifest.
- [ ] Record the generated snapshot ID and confirm it is derived from those two hashes and the HOB/PremierDraft/all scope.
- [ ] Confirm the observed artifact contains both game and draft facets and uses the same snapshot ID for both components.
- [ ] Reconcile total game rows, baseline game count/wins/rate, draft rows/picks, card metric count, GIH sample counts, and linked/unlinked printing IDs against the independent HOB archive validation/audit outputs.
- [ ] Spot-check raw GIH and regularized GIH calculations using the same-scope overall baseline and prior weight 40.
- [ ] Confirm copy-weighted counts are labelled as observations, not independent games.
- [ ] Record any differences and their explanation in the PR review.

This is a maintainer reconciliation task; the automated exporter does not mark it complete merely because it ran.

## App and website consumption

The macOS app bundles the exact per-set canonical JSON artifact and reads it offline in the **Card Metrics** tab. This is an offline reference view; it does not fetch data during an active draft. A newly published artifact reaches users through a subsequent app build/release.

The Hugo site uses a build-time index keyed by Scryfall printing ID. It only maps canonical records for lookup; all scores, provenance, and metric values remain generated by the Swift pipeline. JavaScript sorts and displays values but does not recalculate them.

The Card Explorer and archetype pages explain predictive dimensions, confidence, observed scope, sample counts, cutoffs, and known limitations. Missing values stay unavailable.

## Recovery and rollback

- **Validation/download failure:** no publication commit is made. Fix the source manifest or pipeline and rerun; do not edit generated JSON manually.
- **Bad published artifact:** create a corrective publication from the last known-good immutable run, restore that artifact as `current.json`, update the matching app resource and rebuild the Hugo index/ops inventory. Keep the bad immutable run for audit and mark the reason in the corrective commit.
- **Current pointer regression:** restore the desired immutable run to `current.json`; do not delete historical run files.
- **App/site disagreement:** compare SHA-256 of the website current artifact and bundled app resource. They must match. Rebuild the app if the site artifact changed after its release.
- **Schema change:** do not rewrite schema-v1 history. Add a new schema version and explicit reader/migration support in both clients.

## Known limitations

- The predictor is an experimental deterministic feature-rule model, not a trained or calibrated Limited outcome model.
- Predictive dimensions are independent ordinal assessments, not probabilities or a combined pick grade.
- 17Lands GIH counts are copy-weighted.
- Whole-game eligibility parity with 17Lands is unresolved; do not claim exact parity.
- Some observed card metrics cannot be linked unambiguously to a Scryfall printing and therefore remain in source provenance but do not become printing-level joined records.
- A successful workflow validates provenance and schema, not statistical adequacy or representative coverage.
