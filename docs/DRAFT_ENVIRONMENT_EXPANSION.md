# Draft-environment expansion

Use **Expand Draft Environment (Scryfall + Predictive)** after the primary set's 17Lands acquisition/publication when deterministic reconciliation evidence suggests companion Scryfall set codes (for example, a bonus sheet or Special Guests). Ops now reports unmatched and ambiguous card-name counts per set and searches Scryfall for exact card/face-name printings released within seven days of the primary set. It ranks codes with multiple same-release matches more strongly, but never treats a candidate as confirmed membership.

## What this lightweight step does

1. Takes a primary draft set code and explicit additional set codes confirmed by maintainer review. Ops identifies candidates from exact-name/face-name printings and release-date proximity; the operator confirms actual draft-environment membership.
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
5. If Ops shows no unmatched/ambiguous records and no candidate codes, the expansion step is marked **Not needed**. If unmatched records remain but no same-release Scryfall candidate is found, Ops reports an unresolved card-name gap rather than guessing a companion code.

Run this after any in-flight canonical publication PR has merged. The generated website lookup index and ops inventory are shared derived files, so this ordering avoids unnecessary PR conflicts.

## Boundaries

- Membership is explicit input, not inferred from cross-set name matches. The discovery report is deterministic evidence only: exact names/face names, Scryfall release dates, and match counts. A human must confirm that a candidate set actually belonged to the draft environment.
- Candidate discovery searches Scryfall printings for unmatched/ambiguous 17Lands names in small batches. It only recommends codes with printings within seven days of the primary set release; two or more distinct matches within two days are labeled stronger evidence. Reprints from older sets are not treated as environment candidates.
- Ops reports reconciliation counts for every set with a report, including unmatched and ambiguous records, even when no companion candidate can be identified.
- Existing Scryfall acquisitions are reused and never overwritten by this workflow.
- Each companion remains a separate set for card identity, predictive provenance, and canonical metrics. This avoids falsely relabeling SOA/SPG printings as SOS.
- The step does not create 17Lands observed metrics for companion sets. If 17Lands later publishes independent archives for one, the normal publication workflow can process that code.
- Reviewed archetype relationships are not copied from the primary set. Without reviewed relationships, the predictive model still emits its ordinary baseline feature assessments, with no invented archetype assignments.


## 17Lands timing and discovery

The expected publication window is approximate: Draft data around 14 days after set release and Game data around 21 days. Both are generally expected by about three weeks. The weekly Discover workflow records its own timestamp, checks the public 17Lands listing, and performs small range/GZIP-header probes for Draft and Game archives on sets with acquired or reviewed initial-analysis inputs. Ops distinguishes:

- **Verified available:** both archive URLs responded with valid GZIP magic bytes during discovery
- **Partially available:** only one of the two archives verified
- **Listed but not probe-verified:** both are in the public listing, but no explicit probe was needed for this set
- **Likely available, unverified:** the 21-day expectation has passed, but the set was not probed
- **Not available after expected window:** both probes returned 404/410 after the expected window
- **Probe inconclusive:** the request failed or returned a non-GZIP response

These statuses describe availability, not sample adequacy. The metrics publication workflow still validates the retained archive hashes and full archive contents before importing observed metrics.
