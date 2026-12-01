# Canonical card metrics artifact (schema v1)

The canonical artifact is the shared data contract for the native macOS app and Hugo website. Both clients must render these values; neither client recalculates them.

## Contract rules

- Root `schemaVersion` is an integer. Version 1 is the only version accepted by this validator. Unknown versions fail closed.
- Root `artifactType` is `urzas-oculus-card-metrics`.
- `set.code` is the uppercase set code. `cards` is sorted by `printingID`.
- A card's `printingID` is the Scryfall printing UUID and the only join key. `oracleID` is secondary identity metadata; it must never collapse distinct printings.
- `predictive` and `observed` are independent root sections. Either may be absent. A card may have one source's card-level data without the other.
- Predictive scores remain the original five independent ordinal dimensions and archetype fits. Values are not probabilities, pick grades, or an aggregate score.
- Observed values preserve the empirical exporter metrics and their nulls. Rates are fractions in [0, 1]; counts cannot be negative. Copy-weighted GIH is not an independent game sample.
- Original source manifests are retained in their corresponding sections. Predictive run ID/cutoff/model version and observed snapshot ID/scope are never substituted for each other.
- Canonical serialization uses sorted JSON keys and sorted card records. The SHA-256 reported by the CLI is calculated over the exact output bytes.

## Root shape

```json
{
  "schemaVersion": 1,
  "artifactType": "urzas-oculus-card-metrics",
  "set": { "code": "HOB", "name": "The Hobbit", "cardCount": 1 },
  "generatedAt": "2026-11-24T12:03:00Z",
  "predictive": {
    "runID": "<immutable-predictive-run-id>",
    "modelVersion": "predictive-rules-0.1.0",
    "cutoff": "<source cutoff>",
    "generatedAt": "<run generation time>",
    "manifest": {}
  },
  "observed": {
    "snapshotID": "<17Lands snapshot id>",
    "source": "17lands-public-datasets",
    "scope": {},
    "generatedAt": "<export generation time>",
    "manifest": {}
  },
  "cards": [
    {
      "printingID": "<Scryfall printing UUID>",
      "oracleID": "<Oracle UUID>",
      "name": "Example Card",
      "predictive": {},
      "observed": {}
    }
  ],
  "readiness": {
    "predictive": "available",
    "observed": "available",
    "notes": []
  },
  "limitations": []
}
```

The example is illustrative; the validator preserves full source manifest and card metric payloads rather than accepting empty objects as valid source data.

## Generate and validate

Predictive-only:

```bash
swift run CombinedMetricsTool \
  --set TRK --generated-at 2026-11-24T12:03:00Z \
  --predictive-manifest /path/to/manifest.json \
  --predictions /path/to/predictions.json \
  --output /tmp/trk-metrics.json
```

Observed-only:

```bash
swift run CombinedMetricsTool \
  --set HOB --generated-at 2026-11-24T12:03:00Z \
  --observed /path/to/hob-empirical.json \
  --output /tmp/hob-metrics.json
```

Combined:

```bash
swift run CombinedMetricsTool \
  --set HOB --set-name "The Hobbit" \
  --generated-at 2026-11-24T12:03:00Z \
  --predictive-manifest /path/to/predictive/manifest.json \
  --predictions /path/to/predictive/predictions.json \
  --observed /path/to/hob-empirical.json \
  --output /tmp/hob-metrics.json
```

The tool validates source schema versions, set identity, prediction counts, duplicate printing IDs, predictive 1–5 dimensions, observed rate bounds, and non-negative counts. It emits the canonical bytes and prints their SHA-256 to standard error.

## Compatibility and migration

Schema v1 is immutable. A future incompatible contract must increment `schemaVersion` and ship an explicit migration or a parallel consumer implementation. Version 1 readers must reject unknown versions; they must not silently ignore or reinterpret fields to make a newer artifact appear compatible. Adding optional, non-semantic fields may be considered backward-compatible only after both clients' decoding behavior is tested.

## Deliberate exclusions

PR #106 defines and validates the contract only. Publication, current pointers, app/Hugo integration, website explanation, and operational coverage dashboards belong to PR #107. This schema does not assert that an observed artifact exists for every set, that the 17Lands source population is complete, or that predictive dimensions are calibrated.
