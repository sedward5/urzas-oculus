#!/usr/bin/env python3
"""Build lazy-loaded, per-format card detail payloads for the website HUD."""
from __future__ import annotations

import argparse
import copy
import json
import re
from pathlib import Path

try:
    from scripts.archetype_synergy_policy import evaluate_card, load_detection_registry, selector_matches
except ModuleNotFoundError:  # Direct script execution from the repository's scripts directory.
    from archetype_synergy_policy import evaluate_card, load_detection_registry, selector_matches

ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "website" / "static" / "data" / "card-details"
REGISTRY_PATH = ROOT / "website" / "data" / "global-synergy-detections.json"


def read_cards(path: Path) -> list[dict]:
    payload = json.loads(path.read_text(encoding="utf-8"))
    cards = payload if isinstance(payload, list) else payload.get("cards", payload.get("data", []))
    if not isinstance(cards, list):
        raise ValueError(f"{path}: expected a card array")
    return cards


def normalized_text(card: dict) -> str:
    values = [card.get("oracle_text") or ""]
    values.extend(face.get("oracle_text") or "" for face in card.get("card_faces") or [])
    cleaned = []
    for value in values:
        previous = None
        text = str(value)
        while previous != text:
            previous = text
            text = re.sub(r"\([^()]*\)", " ", text)
        cleaned.append(re.sub(r"[ \t]+", " ", text))
    return "\n".join(cleaned)


def card_image(card: dict) -> str:
    images = card.get("image_uris") or {}
    if images.get("large") or images.get("normal"):
        return images.get("large") or images.get("normal")
    for face in card.get("card_faces") or []:
        images = face.get("image_uris") or {}
        if images.get("large") or images.get("normal"):
            return images.get("large") or images.get("normal")
    return ""


def predictive_index(score: dict) -> float | None:
    p = score.get("predictive") or {}
    values = [p.get("baselinePower", {}).get("value"), p.get("roleValue", {}).get("value"), p.get("synergyPotential", {}).get("value")]
    if any(value is None for value in values):
        return None
    return float(values[0]) * .5 + float(values[1]) * .3 + float(values[2]) * .2


def observed_index(score: dict) -> float | None:
    value = (score.get("observed") or {}).get("regularizedGIHWinRate")
    return float(value) if value is not None else None


def percentile_ranks(entries: list[dict], field: str) -> dict[str, float]:
    values = sorted((float(item[field]), item["id"]) for item in entries if item.get(field) is not None)
    ranks: dict[str, float] = {}
    i = 0
    while i < len(values):
        end = i
        while end + 1 < len(values) and values[end + 1][0] == values[i][0]:
            end += 1
        percentile = 100.0 if len(values) == 1 else ((i + end) / 2) / (len(values) - 1) * 100
        for _, card_id in values[i:end + 1]:
            ranks[card_id] = percentile
        i = end + 1
    return ranks


def grade(percentile: float | None) -> str:
    if percentile is None:
        return "—"
    for threshold, label in [(97, "A+"), (90, "A"), (80, "A−"), (70, "B+"), (60, "B"), (50, "B−"), (40, "C+"), (30, "C"), (20, "C−")]:
        if percentile >= threshold:
            return label
    return "D"


def _load_environment(root: Path, code: str) -> dict:
    path = root / "website/static/data/draft-environments" / code / "current.json"
    if not path.is_file():
        return {}
    return json.loads(path.read_text(encoding="utf-8"))


def _score_map(root: Path, code: str, environment: dict) -> dict[str, dict]:
    result: dict[str, dict] = {}
    metric_root = root / "website/static/data/metrics"
    for card in read_cards(metric_root / code / "current.json") if (metric_root / code / "current.json").is_file() else []:
        result[card.get("printingID", "")] = card
    # Reconciled observed metrics are primary-format evidence only.
    reconciliation = root / "website/static/data/reconciliation" / code / "current.json"
    if reconciliation.is_file():
        for record in json.loads(reconciliation.read_text(encoding="utf-8")).get("records", []):
            if record.get("status") == "identity_resolved" and len(record.get("candidates") or []) == 1:
                candidate = record["candidates"][0]
                printing_id = record.get("resolvedScryfallID")
                if str(candidate.get("setCode", "")).upper() == code and printing_id and record.get("metrics"):
                    current = result.setdefault(printing_id, {"printingID": printing_id})
                    if not current.get("observed"):
                        current["observed"] = record["metrics"]
    # Companion cards get their own predictive artifact and only primary-environment observations.
    companion_observed = {}
    env_metrics = root / "website/data/card_scores_environment.json"
    if env_metrics.is_file():
        companion_observed = (json.loads(env_metrics.read_text(encoding="utf-8")).get("sets", {}).get(code, {}).get("environmentReconciledObserved") or {})
    for companion in environment.get("sets", []):
        companion_code = str(companion.get("code", "")).upper()
        if not companion_code or companion_code == code:
            continue
        path = metric_root / companion_code / "current.json"
        if path.is_file():
            for card in read_cards(path):
                card_id = card.get("printingID", "")
                entry = dict(card)
                entry["observed"] = companion_observed.get(card_id)
                result[card_id] = entry
    return result


def _card_detection_matches(card: dict, policy: dict, registry: dict, predictive: dict | None = None) -> list[dict]:
    matches: list[dict] = []
    by_id = registry.get("detections", {})
    full_text = normalized_text(card)
    evaluation = evaluate_card(card, policy, registry) if policy else {"archetypes": []}
    archetypes_by_id = {item["archetype_id"]: item for item in evaluation.get("archetypes", [])}
    for archetype in (policy or {}).get("archetypes", []):
        evaluated = archetypes_by_id.get(archetype.get("archetype_id"), {})
        for annotation in evaluated.get("cost_annotations", []):
            matches.append({
                "id": annotation.get("id", "cost-annotation"),
                "name": annotation.get("tag", "Cost / context note").replace("_", " ").title(),
                "type": "cost_annotation",
                "category": "annotation",
                "archetype": archetype.get("name"),
                "points": 0,
                "scoreDelta": 0,
                "impact": "Annotation only; no direct score effect",
                "rationale": annotation.get("note", ""),
            })
        scoring = archetype.get("scoring_policy") or {}
        signals = {signal.get("id"): signal for signal in scoring.get("signals", [])}
        matched_ids = {signal_id for ids in (evaluated.get("matched_signals") or {}).values() for signal_id in ids}
        for signal_id in sorted(matched_ids):
            signal = signals.get(signal_id, {})
            detector_id = signal.get("detection_ref")
            detector = by_id.get(detector_id, {})
            without = copy.deepcopy(policy)
            for candidate in without.get("archetypes", []):
                if candidate.get("archetype_id") == archetype.get("archetype_id"):
                    remaining = [s for s in candidate["scoring_policy"].get("signals", []) if s.get("id") != signal_id]
                    if not remaining:
                        # The policy contract requires at least one signal. Keep a
                        # deterministic, impossible-to-match placeholder for the
                        # counterfactual baseline evaluation.
                        remaining = [{
                            "id": "__hud_counterfactual_baseline__",
                            "role": "support",
                            "points": 1,
                            "selector": {"field": "oracle_text", "op": "contains", "value": "__no_card_can_contain_this_hud_token__"},
                            "rationale": "Internal counterfactual placeholder; never matches a card.",
                        }]
                        audit = without.get("validation_audit", {}).get("archetypes", {}).get(archetype.get("archetype_id"), {})
                        audit["__hud_counterfactual_baseline__"] = {"matched_card_count": 0}
                    candidate["scoring_policy"]["signals"] = remaining
            reduced = evaluate_card(card, without, registry)
            reduced_score = next((item.get("score", 0) for item in reduced.get("archetypes", []) if item.get("archetype_id") == archetype.get("archetype_id")), 0)
            current_score = evaluated.get("score", 0)
            delta = current_score - reduced_score
            matches.append({
                "id": detector_id or signal_id,
                "name": detector.get("name") or signal_id.replace("-", " ").title(),
                "type": detector.get("detection_type", "synergy"),
                "category": "archetype",
                "archetype": archetype.get("name"),
                "role": signal.get("role"),
                "points": signal.get("points", 0),
                "scoreBefore": reduced_score,
                "scoreAfter": current_score,
                "scoreDelta": delta,
                "impact": (f"+{delta} archetype score" if delta > 0 else "Matched; no additional grade step after caps and score bands"),
                "rationale": signal.get("rationale", ""),
            })
    # Preserve the exact role, synergy, and downside matches that affected v0.2 scoring.
    # For older artifacts, retain the selector-based display as detection-only evidence.
    predictive = predictive or {}
    scored_ids: set[str] = set()
    for matched in predictive.get("detectionMatches") or []:
        detector_id = matched.get("detectionID")
        dtype = matched.get("detectionType")
        if not detector_id or not dtype:
            continue
        detector = by_id.get(detector_id, {})
        if dtype.startswith("role."):
            label = dtype.split(".", 1)[1].replace("_", " ").title()
            dimensions = ["role value"]
            impact = "Contributes to role value"
        elif dtype == "synergy":
            label = "Synergy"
            dimensions = ["synergy potential"]
            impact = "Contributes to synergy potential"
        elif dtype == "downside":
            label = "Downside"
            dimensions = ["role value", "context sensitivity"]
            impact = "Adjusts role value and context sensitivity"
        else:
            continue
        existing = next((item for item in matches if item.get("id") == detector_id), None)
        if existing:
            existing["modelImpact"] = "Also " + impact[0].lower() + impact[1:]
            existing["scoringModelVersion"] = predictive.get("modelVersion")
        else:
            fallback_name = detector_id.removeprefix("role-").removeprefix("downside-").replace("-", " ").title()
            matches.append({
                "id": detector_id,
                "name": detector.get("name") or matched.get("description") or fallback_name,
                "type": dtype,
                "category": "predictive",
                "label": label,
                "points": 0,
                "scoreDelta": 0,
                "impact": impact,
                "modelDimensions": dimensions,
                "scoringModelVersion": predictive.get("modelVersion"),
                "rationale": matched.get("description") or detector.get("description", ""),
            })
        scored_ids.add(detector_id)

    for detector_id, detector in by_id.items():
        dtype = detector.get("detection_type", "synergy")
        if not (dtype.startswith("role.") or dtype == "downside") or detector_id in scored_ids:
            continue
        if selector_matches(detector.get("selector", {}), card, full_text):
            label = dtype.split(".", 1)[1].replace("_", " ").title() if dtype.startswith("role.") else "Downside"
            fallback_name = detector_id.removeprefix("role-").removeprefix("downside-").replace("-", " ").title()
            matches.append({
                "id": detector_id,
                "name": detector.get("name") or fallback_name,
                "type": dtype,
                "category": "global",
                "label": label,
                "points": 0,
                "scoreDelta": 0,
                "impact": "Detected; not included in the available predictive artifact",
                "rationale": detector.get("description", ""),
            })
    return matches


def build_indexes(root: Path = ROOT) -> tuple[dict, dict]:
    registry = load_detection_registry(root / "website/data/global-synergy-detections.json")
    lookup: dict[str, list[dict]] = {}
    outputs: dict[str, dict] = {}
    sets_root = root / "website/static/data/sets"
    for cards_path in sorted(sets_root.glob("*/scryfall/*-cards.json")):
        code = cards_path.parent.parent.name.upper()
        manifest_path = sets_root / code / "manifest.json"
        manifest = json.loads(manifest_path.read_text(encoding="utf-8")) if manifest_path.is_file() else {}
        if manifest.get("event_type") == "DraftEnvironmentSupplement":
            continue
        cards = read_cards(cards_path)
        environment = _load_environment(root, code)
        included_ids: set[str] = set()
        for companion in environment.get("sets", []):
            companion_code = str(companion.get("code", "")).upper()
            membership = (environment.get("cardMembership") or {}).get(companion_code) or {}
            ids = set(membership.get("includedPrintingIDs") or [])
            if companion_code and companion_code != code and ids:
                path = sets_root / companion_code / "scryfall" / f"{companion_code.lower()}-cards.json"
                if path.is_file():
                    cards.extend(card for card in read_cards(path) if card.get("id") in ids)
                    included_ids.update(ids)
        policy_path = root / "website/data/archetype-synergy" / f"{code}.json"
        policy = json.loads(policy_path.read_text(encoding="utf-8")) if policy_path.is_file() else {}
        score_map = _score_map(root, code, environment)
        detail_cards = {}
        grade_population = []
        for card in cards:
            card_id = card.get("id")
            if not card_id:
                continue
            score = score_map.get(card_id, {})
            pindex, oindex = predictive_index(score), observed_index(score)
            grade_population.append({"id": card_id, "predictive": pindex, "observed": oindex})
            detail_cards[card_id] = {
                "name": card.get("name", ""),
                "set": card.get("set", code.lower()).upper(),
                "setName": card.get("set_name", manifest.get("set_name", code)),
                "image": card_image(card),
                "manaCost": card.get("mana_cost", ""),
                "typeLine": card.get("type_line", ""),
                "oracleText": card.get("oracle_text", "") or "\n".join(face.get("oracle_text", "") for face in card.get("card_faces") or []),
                "faces": [{"name": face.get("name", ""), "typeLine": face.get("type_line", ""), "oracleText": face.get("oracle_text", "")} for face in card.get("card_faces") or []],
                "power": card.get("power"),
                "toughness": card.get("toughness"),
                "rarity": card.get("rarity", ""),
                "scryfallURI": card.get("scryfall_uri", ""),
                "score": score,
                "matches": _card_detection_matches(card, policy, registry, score.get("predictive") or {}),
            }
            key = " ".join(str(card.get("name", "")).casefold().split())
            if key:
                lookup.setdefault(key, []).append({"set": code, "id": card_id, "setName": detail_cards[card_id]["setName"]})
        predictive_ranks = percentile_ranks(grade_population, "predictive")
        observed_ranks = percentile_ranks(grade_population, "observed")
        for card_id, detail in detail_cards.items():
            pindex = next((item["predictive"] for item in grade_population if item["id"] == card_id), None)
            oindex = next((item["observed"] for item in grade_population if item["id"] == card_id), None)
            detail["grades"] = {
                "oculus": grade(predictive_ranks.get(card_id)),
                "lands": grade(observed_ranks.get(card_id)),
                "oculusPercentile": predictive_ranks.get(card_id),
                "landsPercentile": observed_ranks.get(card_id),
                "oculusIndex": pindex,
                "landsIndex": oindex,
            }
        metric_path = root / "website/static/data/metrics" / code / "current.json"
        metric_artifact = json.loads(metric_path.read_text(encoding="utf-8")) if metric_path.is_file() else {}
        outputs[code] = {
            "schemaVersion": 1,
            "setCode": code,
            "models": {"predictive": metric_artifact.get("predictive", {}), "observed": metric_artifact.get("observed", {})},
            "cards": detail_cards,
        }
    for key, values in lookup.items():
        # Offer one format choice per set even when alternate printings exist.
        unique_by_set = {}
        for item in values:
            unique_by_set.setdefault(item["set"], item)
        lookup[key] = sorted(unique_by_set.values(), key=lambda item: item["set"])
    return outputs, {"schemaVersion": 1, "cards": lookup}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=ROOT)
    parser.add_argument("--output", type=Path, default=OUTPUT)
    args = parser.parse_args()
    outputs, lookup = build_indexes(args.root)
    args.output.mkdir(parents=True, exist_ok=True)
    for code, payload in outputs.items():
        (args.output / f"{code.lower()}.json").write_text(json.dumps(payload, separators=(",", ":"), ensure_ascii=False) + "\n", encoding="utf-8")
    (args.output / "index.json").write_text(json.dumps(lookup, separators=(",", ":"), ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"Built card detail HUD for {len(outputs)} draft format(s) and {sum(len(item['cards']) for item in outputs.values())} card printings.")


if __name__ == "__main__":
    main()
