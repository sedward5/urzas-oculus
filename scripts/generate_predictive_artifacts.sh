#!/usr/bin/env bash
set -euo pipefail

# Generate deterministic, source-pinned predictive runs for all supported sets.
# Outputs are run-scoped; this script never updates a mutable "current" pointer.
OUTPUT_ROOT="${1:-dist/predictive-artifacts}"
SET_CODES="${2:-TRK HOB ECL TDM SOS}"
RELATIONSHIPS="scripts/data/reviewed_cards.json"

card_source_fallback_for_set() {
  case "$1" in
    TRK) printf '%s' "website/static/data/sets/TRK/scryfall/trk-cards.json" ;;
    HOB) printf '%s' "website/static/data/sets/HOB/scryfall/hob-cards.json" ;;
    ECL) printf '%s' "website/static/data/sets/ECL/scryfall/ecl-cards.json" ;;
    TDM) printf '%s' "website/static/data/sets/TDM/scryfall/tdm-cards.json" ;;
    SOS) printf '%s' "website/static/data/sets/SOS/scryfall/sos-cards.json" ;;
    *) echo "Unsupported set: $1" >&2; return 1 ;;
  esac
}

for set_code in $SET_CODES; do
  card_source="$(python3 scripts/resolve_predictive_card_source.py "$set_code" "website/static/data/sets/$set_code/manifest.json" "$(card_source_fallback_for_set "$set_code")")"
  source_manifest="website/static/data/sets/$set_code/manifest.json"
  work_dir="$(mktemp -d)"
  trap 'rm -rf "$work_dir"' EXIT

  test -s "$card_source"
  test -s "$source_manifest"
  test -s "$RELATIONSHIPS"

  swift run ScryfallCardAdapter \
    --input "$card_source" \
    --set "$set_code" \
    --output "$work_dir/cards.json" \
    --manifest "$work_dir/adapter-manifest.json"

  source_set="$(jq -r '.set_code' "$source_manifest")"
  cutoff="$(jq -r '.generated_at' "$source_manifest")"
  test "$source_set" = "$set_code"
  test -n "$cutoff"
  test "$cutoff" != "null"

  swift run PredictiveArtifactTool \
    --cards "$work_dir/cards.json" \
    --adapter-manifest "$work_dir/adapter-manifest.json" \
    --source-manifest "$source_manifest" \
    --relationships "$RELATIONSHIPS" \
    --set "$set_code" \
    --cutoff "$cutoff" \
    --output "$work_dir/predictions.json" \
    --manifest "$work_dir/run-manifest.json"

  run_id="$(jq -r '.runID' "$work_dir/run-manifest.json")"
  destination="$OUTPUT_ROOT/runs/$set_code/$run_id"
  mkdir -p "$destination"

  # Refuse to silently replace an existing immutable run directory.
  if [[ -e "$destination/predictions.json" || -e "$destination/manifest.json" ]]; then
    test -s "$destination/predictions.json"
    test -s "$destination/manifest.json"
    cmp "$work_dir/predictions.json" "$destination/predictions.json"
    # Generation time is descriptive, not part of run identity. Preserve the
    # first manifest for an identical run; reject any substantive difference.
    jq -S 'del(.generatedAt)' "$work_dir/run-manifest.json" > "$work_dir/new-manifest-stable.json"
    jq -S 'del(.generatedAt)' "$destination/manifest.json" > "$work_dir/existing-manifest-stable.json"
    cmp "$work_dir/new-manifest-stable.json" "$work_dir/existing-manifest-stable.json"
  else
    cp "$work_dir/predictions.json" "$destination/predictions.json"
    cp "$work_dir/run-manifest.json" "$destination/manifest.json"
  fi

  echo "Generated $set_code run $run_id at $destination"
  rm -rf "$work_dir"
  trap - EXIT
done

echo "Predictive run artifacts written beneath $OUTPUT_ROOT/runs/"
