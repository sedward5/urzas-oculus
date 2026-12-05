# Draft-environment expansion

Use **Expand Draft Environment (Scryfall + Predictive)** after the primary set's 17Lands acquisition/publication when reconciliation reveals companion Scryfall set codes (for example, a Mystical Archive or Special Guests sheet).

## What this lightweight step does

1. Takes a primary draft set code and explicit additional set codes confirmed by maintainer review.
2. Acquires only the additional Scryfall card catalogs. It makes no 17Lands requests and does not download or import game/draft archives.
3. Generates deterministic predictive runs for only the additional set codes.
4. Publishes canonical predictive metrics for those additional sets. If a companion already has a canonical artifact with observed metrics, the workflow preserves its embedded observed source snapshot while refreshing predictive metrics.
5. Writes `website/static/data/draft-environments/{PRIMARY}/current.json`, linking the primary set to its additional set codes while preserving each code's own Scryfall identity and provenance.
6. Rebuilds the website lookup index and ops inventory and validates the Hugo output.

The primary set's existing canonical artifact is not rebuilt. Its 17Lands observed snapshot is not downloaded or recalculated. This is deliberately a per-companion incremental operation, not `Publish Canonical Card Metrics: all`.

## Run it

1. Open Actions → **Expand Draft Environment (Scryfall + Predictive)** → Run workflow.
2. Enter the primary set code (for example, `SOS`).
3. Enter the additional codes separated by spaces or commas (for SOS, `SOA SPG`).
4. Review the generated PR. Confirm the environment manifest lists only the intended draft components and that each companion has a predictive run with its own set code and Scryfall source hash.

Run this after any in-flight canonical publication PR has merged. The generated website lookup index and ops inventory are shared derived files, so this ordering avoids unnecessary PR conflicts.

## Boundaries

- Membership is explicit input, not inferred from cross-set name matches.
- Existing Scryfall acquisitions are reused and never overwritten by this workflow.
- Each companion remains a separate set for card identity, predictive provenance, and canonical metrics. This avoids falsely relabeling SOA/SPG printings as SOS.
- The step does not create 17Lands observed metrics for companion sets. If 17Lands later publishes independent archives for one, the normal publication workflow can process that code.
- Reviewed archetype relationships are not copied from the primary set. Without reviewed relationships, the predictive model still emits its ordinary baseline feature assessments, with no invented archetype assignments.
