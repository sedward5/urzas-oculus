#!/usr/bin/env python3
"""Compare a generated predictive run with the frozen, same-input 17Lands metrics.

This is post-hoc evaluation only. The prediction generator never reads these observations.
"""
from __future__ import annotations

import argparse
import json
import math
from pathlib import Path
from typing import Any


def number(value: Any) -> float | None:
    if value is None or isinstance(value, bool):
        return None
    try:
        result = float(value)
    except (TypeError, ValueError):
        return None
    return result if math.isfinite(result) else None


def index_value(score: dict[str, Any] | None) -> float | None:
    if not score:
        return None
    values = [
        number((score.get("baselinePower") or {}).get("value")),
        number((score.get("roleValue") or {}).get("value")),
        number((score.get("synergyPotential") or {}).get("value")),
    ]
    if any(value is None for value in values):
        return None
    return 0.50 * values[0] + 0.30 * values[1] + 0.20 * values[2]


def midrank_percentiles(values: list[float]) -> list[float]:
    if not values:
        return []
    ordered = sorted(enumerate(values), key=lambda item: item[1])
    result = [0.0] * len(values)
    size = len(values)
    cursor = 0
    while cursor < size:
        end = cursor + 1
        while end < size and ordered[end][1] == ordered[cursor][1]:
            end += 1
        midrank = ((cursor + 1) + end) / 2
        percentile = 50.0 if size == 1 else ((midrank - 1) / (size - 1)) * 100
        for index in range(cursor, end):
            result[ordered[index][0]] = percentile
        cursor = end
    return result


def spearman(left: list[float], right: list[float]) -> float | None:
    if len(left) != len(right) or len(left) < 2:
        return None
    x = midrank_percentiles(left)
    y = midrank_percentiles(right)
    mean_x = sum(x) / len(x)
    mean_y = sum(y) / len(y)
    covariance = sum((a - mean_x) * (b - mean_y) for a, b in zip(x, y))
    variance_x = sum((a - mean_x) ** 2 for a in x)
    variance_y = sum((b - mean_y) ** 2 for b in y)
    if variance_x == 0 or variance_y == 0:
        return None
    return covariance / math.sqrt(variance_x * variance_y)


def summarize(rows: list[dict[str, Any]], version: str) -> dict[str, Any]:
    if not rows:
        return {"paired_cards": 0, "spearman": None, "within_5_count": 0,
                "within_5_rate": None, "within_10_count": 0, "within_10_rate": None,
                "mean_absolute_rank_gap": None, "closest_agreements": [],
                "largest_overratings": [], "largest_underratings": []}
    index_key = f"index_{version}"
    oculus = midrank_percentiles([row[index_key] for row in rows])
    gih = midrank_percentiles([row["gih"] for row in rows])
    ranked = []
    for row, oculus_rank, gih_rank in zip(rows, oculus, gih):
        ranked.append({
            "card": row["card_name"],
            "printing_id": row["printing_id"],
            "oculus_index": round(row[index_key], 3),
            "raw_gih_win_rate": row["gih"],
            "games_in_hand_count": row["games_in_hand_count"],
            "oculus_percentile": round(oculus_rank, 2),
            "seventeenlands_percentile": round(gih_rank, 2),
            "rank_gap_percentile_points": round(oculus_rank - gih_rank, 2),
            "dimensions": row.get(f"dimensions_{version}", {}),
            "archetype_fits_v0_2": row.get("archetype_fits_v0_2", []) if version == "v0_2" else [],
            "role_detections_v0_2": row.get("role_detections_v0_2", []) if version == "v0_2" else [],
            "detection_matches_v0_2": row.get("detection_matches_v0_2", []) if version == "v0_2" else [],
        })
    absolute = [abs(row["rank_gap_percentile_points"]) for row in ranked]
    within_5 = sum(gap <= 5 for gap in absolute)
    within_10 = sum(gap <= 10 for gap in absolute)
    eligible = [row for row in ranked if row["games_in_hand_count"] >= 3000]
    closest = sorted(eligible, key=lambda row: abs(row["rank_gap_percentile_points"]))[:5]
    overrated = sorted(eligible, key=lambda row: row["rank_gap_percentile_points"], reverse=True)[:5]
    underrated = sorted(eligible, key=lambda row: row["rank_gap_percentile_points"])[:5]
    return {
        "paired_cards": len(rows),
        "spearman": round(spearman([row[index_key] for row in rows], [row["gih"] for row in rows]), 4)
            if spearman([row[index_key] for row in rows], [row["gih"] for row in rows]) is not None else None,
        "within_5_count": within_5,
        "within_5_rate": round(within_5 / len(rows), 4),
        "within_10_count": within_10,
        "within_10_rate": round(within_10 / len(rows), 4),
        "mean_absolute_rank_gap": round(sum(absolute) / len(absolute), 2),
        "closest_agreements": closest,
        "largest_overratings": overrated,
        "largest_underratings": underrated,
    }


def compare_set(run_root: Path, metrics_root: Path, policy_root: Path, set_code: str) -> tuple[dict[str, Any] | None, list[dict[str, Any]]]:
    metrics_path = metrics_root / set_code / "current.json"
    run_set_dir = run_root / set_code
    if not metrics_path.is_file() or not run_set_dir.is_dir():
        return None, []
    run_dirs = sorted(path for path in run_set_dir.iterdir() if path.is_dir())
    if len(run_dirs) != 1:
        raise ValueError(f"{set_code}: expected exactly one generated run, found {len(run_dirs)}")
    run_dir = run_dirs[0]
    manifest = json.loads((run_dir / "manifest.json").read_text(encoding="utf-8"))
    predictions = json.loads((run_dir / "predictions.json").read_text(encoding="utf-8"))
    metrics = json.loads(metrics_path.read_text(encoding="utf-8"))
    has_paired_observations = any(
        number(((card.get("observed") or {}).get("rawGIHWinRate"))) is not None
        and (number(((card.get("observed") or {}).get("gamesInHandCount"))) or 0) > 0
        for card in metrics.get("cards", [])
    )
    if not has_paired_observations:
        return None, []
    baseline_manifest = ((metrics.get("predictive") or {}).get("manifest") or {})
    source_hash = manifest.get("sourceCardSHA256")
    if not source_hash or source_hash != baseline_manifest.get("sourceCardSHA256"):
        raise ValueError(f"{set_code}: v0.2 and baseline artifacts do not share the same Scryfall source hash")
    baseline_version = baseline_manifest.get("modelVersion") or (metrics.get("predictive") or {}).get("modelVersion")
    model_version = manifest.get("modelVersion")
    if not baseline_version or not model_version:
        raise ValueError(f"{set_code}: model version missing from predictive manifests")
    observed_by_id = {
        card.get("printingID"): card
        for card in metrics.get("cards", [])
        if card.get("printingID")
    }
    policy_path = policy_root / f"{set_code}.json"
    review_status = "unreviewed"
    if policy_path.is_file():
        review_status = json.loads(policy_path.read_text(encoding="utf-8")).get("review_status", "unreviewed")
    rows = []
    for prediction in predictions:
        printing_id = prediction.get("id")
        card = observed_by_id.get(printing_id)
        if not card:
            continue
        observed = card.get("observed") or {}
        gih = number(observed.get("rawGIHWinRate"))
        count = number(observed.get("gamesInHandCount"))
        baseline_index = index_value(card.get("predictive"))
        model_index = index_value(prediction)
        if gih is None or count is None or count <= 0 or baseline_index is None or model_index is None:
            continue
        rows.append({
            "card_name": prediction.get("cardName") or card.get("name") or observed.get("cardName") or printing_id,
            "printing_id": printing_id,
            "gih": gih,
            "games_in_hand_count": int(count),
            "index_v0_1": baseline_index,
            "index_v0_2": model_index,
            "dimensions_v0_1": {
                key: number(((card.get("predictive") or {}).get(key) or {}).get("value"))
                for key in ("baselinePower", "roleValue", "synergyPotential", "contextSensitivity")
            },
            "dimensions_v0_2": {
                key: number((prediction.get(key) or {}).get("value"))
                for key in ("baselinePower", "roleValue", "synergyPotential", "contextSensitivity")
            },
            "archetype_fits_v0_2": prediction.get("archetypeFits") or [],
            "role_detections_v0_2": prediction.get("roleDetections") or [],
            "detection_matches_v0_2": prediction.get("detectionMatches") or [],
        })
    result = {
        "set_code": set_code,
        "review_status": review_status,
        "model_version": model_version,
        "baseline_model_version": baseline_version,
        "source_card_sha256": source_hash,
        "observed_snapshot_id": (metrics.get("observed") or {}).get("snapshotID"),
        "v0_1": summarize(rows, "v0_1"),
        "v0_2": summarize(rows, "v0_2"),
    }
    return result, rows


def group_summary(results: dict[str, dict[str, Any]], rows_by_set: dict[str, list[dict[str, Any]]], status: str | None) -> dict[str, Any]:
    selected = [code for code, result in results.items() if status is None or result["review_status"] == status]
    combined = [row for code in selected for row in rows_by_set[code]]
    output = {"sets": selected}
    for version in ("v0_1", "v0_2"):
        summaries = [results[code][version] for code in selected if results[code][version]["paired_cards"]]
        count = sum(item["paired_cards"] for item in summaries)
        within_5 = sum(item["within_5_count"] for item in summaries)
        within_10 = sum(item["within_10_count"] for item in summaries)
        weighted_corr = [
            (item["spearman"], item["paired_cards"])
            for item in summaries if item["spearman"] is not None
        ]
        output[version] = {
            "paired_cards": count,
            "within_5_count": within_5,
            "within_5_rate": round(within_5 / count, 4) if count else None,
            "within_10_count": within_10,
            "within_10_rate": round(within_10 / count, 4) if count else None,
            "mean_absolute_rank_gap": round(
                sum(item["mean_absolute_rank_gap"] * item["paired_cards"] for item in summaries) / count, 2
            ) if count else None,
            "weighted_mean_set_spearman": round(
                sum(value * weight for value, weight in weighted_corr) / sum(weight for _, weight in weighted_corr), 4
            ) if weighted_corr else None,
        }
    output["change_v0_2_minus_v0_1"] = {
        "within_5_rate": round(output["v0_2"]["within_5_rate"] - output["v0_1"]["within_5_rate"], 4)
            if output["v0_1"]["within_5_rate"] is not None and output["v0_2"]["within_5_rate"] is not None else None,
        "within_10_rate": round(output["v0_2"]["within_10_rate"] - output["v0_1"]["within_10_rate"], 4)
            if output["v0_1"]["within_10_rate"] is not None and output["v0_2"]["within_10_rate"] is not None else None,
        "mean_absolute_rank_gap": round(output["v0_2"]["mean_absolute_rank_gap"] - output["v0_1"]["mean_absolute_rank_gap"], 2)
            if output["v0_1"]["mean_absolute_rank_gap"] is not None and output["v0_2"]["mean_absolute_rank_gap"] is not None else None,
        "weighted_mean_set_spearman": round(output["v0_2"]["weighted_mean_set_spearman"] - output["v0_1"]["weighted_mean_set_spearman"], 4)
            if output["v0_1"]["weighted_mean_set_spearman"] is not None and output["v0_2"]["weighted_mean_set_spearman"] is not None else None,
    }
    return output


def build_report(run_root: Path, metrics_root: Path, policy_root: Path, set_codes: list[str]) -> dict[str, Any]:
    results: dict[str, dict[str, Any]] = {}
    rows_by_set: dict[str, list[dict[str, Any]]] = {}
    for set_code in sorted({code.upper() for code in set_codes}):
        result, rows = compare_set(run_root, metrics_root, policy_root, set_code)
        if result is not None and result["v0_1"]["paired_cards"]:
            results[set_code] = result
            rows_by_set[set_code] = rows
    if not results:
        raise ValueError("No paired predictive and 17Lands cards were available for comparison")
    return {
        "analysis_version": 1,
        "method": "Within-set midrank percentiles; positive gap means Oculus ranks the card higher than 17Lands.",
        "primary_observation": "rawGIHWinRate",
        "minimum_example_games_in_hand_count": 3000,
        "sets": results,
        "groups": {
            "all_paired_sets": group_summary(results, rows_by_set, None),
            "fully_reviewed_sets": group_summary(results, rows_by_set, "reviewed"),
            "preliminary_sets": group_summary(results, rows_by_set, "needs_review"),
        },
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run-root", type=Path, required=True)
    parser.add_argument("--metrics-root", type=Path, default=Path("website/static/data/metrics"))
    parser.add_argument("--policy-root", type=Path, default=Path("website/data/archetype-synergy"))
    parser.add_argument("--set-codes", required=True, help="Whitespace-separated acquired set codes")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    report = build_report(args.run_root, args.metrics_root, args.policy_root, args.set_codes.split())
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps({
        "output": str(args.output),
        "sets": list(report["sets"]),
        "reviewed": report["groups"]["fully_reviewed_sets"]["sets"],
        "all_paired": report["groups"]["all_paired_sets"]["v0_2"],
        "reviewed_change": report["groups"]["fully_reviewed_sets"]["change_v0_2_minus_v0_1"],
    }, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
