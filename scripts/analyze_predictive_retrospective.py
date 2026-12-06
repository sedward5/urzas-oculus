#!/usr/bin/env python3
"""Build a flattened, auditable comparison from the published combined metrics.

The canonical inputs remain website/static/data/metrics/<SET>/current.json.
This script does not fetch data or alter model outputs. It preserves unlinked
17Lands observations as separate rows and computes ranks only for cards with
both predictive and observed GIH values in the same set.
"""

from __future__ import annotations

import argparse
import csv
import json
import math
from pathlib import Path
from typing import Any

SETS = ("HOB", "ECL", "TDM", "SOS", "TLA")

FIELDS = [
    "set_code", "set_name", "card_name", "printing_id", "oracle_id",
    "comparison_status", "record_source", "predictive_model_version",
    "predictive_cutoff", "baseline_power", "role_value", "synergy_potential",
    "context_sensitivity", "oculus_index", "oculus_paired_percentile",
    "seventeenlands_paired_percentile", "rank_gap_percentile_points",
    "roles", "archetype_fit_ids", "baseline_feature_ids", "role_feature_ids",
    "synergy_feature_ids", "context_feature_ids",
    "seventeenlands_regularized_gih_win_rate",
    "seventeenlands_raw_gih_win_rate", "games_in_hand_count",
    "games_played_count", "play_rate", "average_taken_at", "pick_count",
    "average_last_seen", "seen_count", "observed_snapshot_id",
    "observed_generated_at", "event_type", "format", "user_group",
    "prior_weight", "set_game_count", "set_baseline_win_rate",
    "observed_card_metric_count", "observed_printing_ids_linked",
    "observed_printing_ids_unlinked", "game_archive_sha256",
    "draft_archive_sha256",
]


def number(value: Any) -> float | None:
    if isinstance(value, bool) or value is None:
        return None
    try:
        result = float(value)
    except (TypeError, ValueError):
        return None
    return result if math.isfinite(result) else None


def dimension(predictive: dict[str, Any] | None, key: str) -> Any:
    if not predictive:
        return None
    item = predictive.get(key) or {}
    return item.get("value")


def feature_ids(predictive: dict[str, Any] | None, key: str) -> str:
    if not predictive:
        return ""
    return "|".join((predictive.get(key) or {}).get("featureIDs") or [])


def midrank_percentiles(values: list[float]) -> list[float]:
    """Return 0..100 ascending percentiles, sharing midpoint ranks for ties."""
    if not values:
        return []
    ordered = sorted(enumerate(values), key=lambda pair: pair[1])
    result = [0.0] * len(values)
    size = len(values)
    cursor = 0
    while cursor < size:
        end = cursor + 1
        while end < size and ordered[end][1] == ordered[cursor][1]:
            end += 1
        # Ranks are one-based. A tie occupies ranks cursor+1 through end.
        midrank = ((cursor + 1) + end) / 2
        percentile = 50.0 if size == 1 else ((midrank - 1) / (size - 1)) * 100
        for index in range(cursor, end):
            result[ordered[index][0]] = percentile
        cursor = end
    return result


def compact(value: Any, digits: int = 8) -> str:
    if value is None:
        return ""
    parsed = number(value)
    if parsed is None:
        return ""
    return f"{parsed:.{digits}f}".rstrip("0").rstrip(".")


def build_set_rows(root: Path, set_code: str) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    path = root / "website" / "static" / "data" / "metrics" / set_code / "current.json"
    artifact = json.loads(path.read_text(encoding="utf-8"))
    observed_section = artifact.get("observed") or {}
    observed_root = observed_section.get("manifest") or {}
    observed_manifest = observed_root.get("manifest") or {}
    scope = observed_root.get("scope") or {}
    coverage = observed_manifest.get("coverage") or {}
    baseline = observed_manifest.get("baseline") or {}
    archive = observed_manifest.get("archive") or {}
    predictive_section = artifact.get("predictive") or {}
    predictive_manifest = predictive_section.get("manifest") or {}

    raw_metrics = observed_root.get("metrics") or []
    observed_by_id = {
        metric.get("scryfallID"): metric
        for metric in raw_metrics
        if metric.get("scryfallID")
    }

    cards = artifact.get("cards") or []
    source_rows: list[dict[str, Any]] = []
    paired: list[dict[str, Any]] = []

    for card in cards:
        predictive = card.get("predictive")
        printing_id = card.get("printingID") or ""
        observed = card.get("observed") or observed_by_id.get(printing_id)
        gih = number((observed or {}).get("regularizedGIHWinRate"))
        gih_count = number((observed or {}).get("gamesInHandCount"))
        index = None
        if predictive:
            base = number(dimension(predictive, "baselinePower"))
            role = number(dimension(predictive, "roleValue"))
            synergy = number(dimension(predictive, "synergyPotential"))
            if base is not None and role is not None and synergy is not None:
                index = 0.50 * base + 0.30 * role + 0.20 * synergy

        if predictive and observed and gih is not None and (gih_count or 0) > 0:
            status = "paired"
        elif predictive and observed:
            status = "observed_without_gih"
        elif predictive:
            status = "predictive_only"
        elif observed:
            status = "observed_only_printing_id"
        else:
            status = "identity_only"

        row = {
            "set_code": set_code,
            "set_name": (artifact.get("set") or {}).get("name") or "",
            "card_name": card.get("name") or (observed or {}).get("cardName") or "",
            "printing_id": printing_id,
            "oracle_id": card.get("oracleID") or (predictive or {}).get("oracleID") or "",
            "comparison_status": status,
            "record_source": "combined_card_artifact",
            "predictive": predictive,
            "observed": observed,
            "oculus_index_value": index,
            "oculus_percentile": None,
            "gih_percentile": None,
            "rank_gap": None,
            "provenance": {
                "model_version": (predictive or {}).get("modelVersion") or predictive_section.get("modelVersion") or "",
                "cutoff": predictive_section.get("cutoff") or "",
                "snapshot_id": observed_section.get("snapshotID") or "",
                "observed_generated_at": observed_section.get("generatedAt") or "",
                "scope": scope,
                "prior_weight": (observed_root.get("regularization") or {}).get("priorWeight"),
                "baseline": baseline,
                "coverage": coverage,
                "archive": archive,
                "metric_count": len(raw_metrics),
            },
        }
        source_rows.append(row)
        if status == "paired" and index is not None and gih is not None:
            paired.append(row)

    # The combined artifact intentionally joins by printing ID. Preserve every
    # observed metric that still lacks an ID as a separate, explicitly unlinked row.
    linked_names = {row["card_name"] for row in source_rows if row["comparison_status"] == "paired"}
    for metric in raw_metrics:
        if metric.get("scryfallID"):
            continue
        source_rows.append({
            "set_code": set_code,
            "set_name": (artifact.get("set") or {}).get("name") or "",
            "card_name": metric.get("cardName") or "",
            "printing_id": "",
            "oracle_id": "",
            "comparison_status": "observed_unlinked",
            "record_source": "observed_manifest_unlinked_metric",
            "predictive": None,
            "observed": metric,
            "oculus_index_value": None,
            "oculus_percentile": None,
            "gih_percentile": None,
            "rank_gap": None,
            "provenance": {
                "model_version": predictive_section.get("modelVersion") or "",
                "cutoff": predictive_section.get("cutoff") or "",
                "snapshot_id": observed_section.get("snapshotID") or "",
                "observed_generated_at": observed_section.get("generatedAt") or "",
                "scope": scope,
                "prior_weight": (observed_root.get("regularization") or {}).get("priorWeight"),
                "baseline": baseline,
                "coverage": coverage,
                "archive": archive,
                "metric_count": len(raw_metrics),
            },
        })

    if paired:
        oculus_percentiles = midrank_percentiles([row["oculus_index_value"] for row in paired])
        gih_percentiles = midrank_percentiles([
            number(row["observed"].get("regularizedGIHWinRate")) or 0.0 for row in paired
        ])
        for row, oculus_pct, gih_pct in zip(paired, oculus_percentiles, gih_percentiles):
            row["oculus_percentile"] = oculus_pct
            row["gih_percentile"] = gih_pct
            # Positive means Oculus ranks the card higher than 17Lands.
            row["rank_gap"] = oculus_pct - gih_pct

    return source_rows, {
        "set_code": set_code,
        "predictive_card_count": sum(1 for row in source_rows if row["predictive"]),
        "paired_card_count": len(paired),
        "unlinked_observed_count": sum(1 for row in source_rows if row["comparison_status"] == "observed_unlinked"),
    }


def flatten(row: dict[str, Any]) -> dict[str, Any]:
    predictive = row.get("predictive") or {}
    observed = row.get("observed") or {}
    provenance = row.get("provenance") or {}
    scope = provenance.get("scope") or {}
    baseline = provenance.get("baseline") or {}
    coverage = provenance.get("coverage") or {}
    archive = provenance.get("archive") or {}
    game_archive = archive.get("game") or {}
    draft_archive = archive.get("draft") or {}
    fits = predictive.get("archetypeFits") or []
    return {
        "set_code": row["set_code"],
        "set_name": row["set_name"],
        "card_name": row["card_name"],
        "printing_id": row["printing_id"],
        "oracle_id": row["oracle_id"],
        "comparison_status": row["comparison_status"],
        "record_source": row["record_source"],
        "predictive_model_version": provenance.get("model_version") or "",
        "predictive_cutoff": provenance.get("cutoff") or "",
        "baseline_power": dimension(predictive, "baselinePower"),
        "role_value": dimension(predictive, "roleValue"),
        "synergy_potential": dimension(predictive, "synergyPotential"),
        "context_sensitivity": dimension(predictive, "contextSensitivity"),
        "oculus_index": compact(row.get("oculus_index_value"), 1),
        "oculus_paired_percentile": compact(row.get("oculus_percentile"), 2),
        "seventeenlands_paired_percentile": compact(row.get("gih_percentile"), 2),
        "rank_gap_percentile_points": compact(row.get("rank_gap"), 2),
        "roles": "|".join(predictive.get("roles") or []),
        "archetype_fit_ids": "|".join(fit.get("archetypeID", "") for fit in fits),
        "baseline_feature_ids": feature_ids(predictive, "baselinePower"),
        "role_feature_ids": feature_ids(predictive, "roleValue"),
        "synergy_feature_ids": feature_ids(predictive, "synergyPotential"),
        "context_feature_ids": feature_ids(predictive, "contextSensitivity"),
        "seventeenlands_regularized_gih_win_rate": compact(observed.get("regularizedGIHWinRate")),
        "seventeenlands_raw_gih_win_rate": compact(observed.get("rawGIHWinRate")),
        "games_in_hand_count": observed.get("gamesInHandCount", ""),
        "games_played_count": observed.get("gamesPlayedCount", ""),
        "play_rate": compact(observed.get("playRate")),
        "average_taken_at": compact(observed.get("averageTakenAt")),
        "pick_count": observed.get("pickCount", ""),
        "average_last_seen": compact(observed.get("averageLastSeen")),
        "seen_count": observed.get("seenCount", ""),
        "observed_snapshot_id": provenance.get("snapshot_id") or "",
        "observed_generated_at": provenance.get("observed_generated_at") or "",
        "event_type": scope.get("eventType") or "",
        "format": scope.get("format") or "",
        "user_group": scope.get("userGroup") or "",
        "prior_weight": provenance.get("prior_weight", ""),
        "set_game_count": baseline.get("gameCount", ""),
        "set_baseline_win_rate": compact(baseline.get("winRate")),
        "observed_card_metric_count": provenance.get("metric_count", ""),
        "observed_printing_ids_linked": coverage.get("printingIDsLinked", ""),
        "observed_printing_ids_unlinked": coverage.get("printingIDsUnlinked", ""),
        "game_archive_sha256": game_archive.get("sha256", ""),
        "draft_archive_sha256": draft_archive.get("sha256", ""),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo-root", type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument(
        "--output",
        type=Path,
        default=Path("website/static/data/analysis/predictive-retrospective-2026-12.csv"),
    )
    args = parser.parse_args()

    all_rows: list[dict[str, Any]] = []
    summaries = []
    for set_code in SETS:
        rows, summary = build_set_rows(args.repo_root, set_code)
        all_rows.extend(rows)
        summaries.append(summary)

    all_rows.sort(key=lambda row: (
        row["set_code"], row["card_name"].casefold(),
        row["comparison_status"], row["printing_id"]
    ))
    output = args.output if args.output.is_absolute() else args.repo_root / args.output
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=FIELDS, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(flatten(row) for row in all_rows)

    print(f"Wrote {len(all_rows)} rows to {output}")
    for summary in summaries:
        print(
            f"{summary['set_code']}: {summary['paired_card_count']} paired, "
            f"{summary['predictive_card_count']} predictive, "
            f"{summary['unlinked_observed_count']} unlinked observed"
        )


if __name__ == "__main__":
    main()
