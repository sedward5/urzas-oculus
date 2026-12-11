#!/usr/bin/env python3
"""Deterministic evaluator for global detections mapped to set-specific archetype policies.

The policy is authored/reviewed with LLM assistance, but execution uses only
normalized Scryfall facts. No network, model, or runtime LLM is required.
"""
from __future__ import annotations

import json
import re
from itertools import combinations
from pathlib import Path
from typing import Any

ENGINE = "urzas-oculus-archetype-synergy-policy"
ENGINE_VERSION = "1.2.0"
SUPPORTED_ENGINE_VERSIONS = {"1.0.0", "1.1.0", ENGINE_VERSION}
ALLOWED_FIELDS = {"oracle_text", "type_line", "keywords", "mana_value", "power", "toughness", "is_player_modal"}
ALLOWED_OPERATORS = {"contains", "gte", "lte", "equals", "matches"}
ALLOWED_ROLES = {"enabler", "payoff", "bridge", "support"}
ALLOWED_DETECTION_TYPES = {"synergy", "downside", "role.removal", "role.interaction", "role.card_advantage", "role.ramp", "role.fixing", "role.evasion", "role.finisher", "role.sweeper", "role.recursion", "role.token_maker"}


def _get(card: dict, field: str):
    aliases = {
        "oracle_text": ("oracle_text", "oracleText"),
        "type_line": ("type_line", "typeLine"),
        "keywords": ("keywords",),
        "mana_value": ("mana_value", "manaValue", "cmc"),
        "power": ("power",),
        "toughness": ("toughness",),
    }
    if field == "is_player_modal":
        return _is_player_modal(card)
    for key in aliases[field]:
        if key in card and card[key] is not None:
            return card[key]
    return None


def _condition_matches(condition: dict, card: dict, text: str) -> bool:
    field, op, expected = condition["field"], condition["op"], condition["value"]
    actual = text if field == "oracle_text" else _get(card, field)
    if actual is None:
        return False
    if op == "contains":
        if isinstance(actual, list):
            return any(str(item).casefold() == str(expected).casefold() for item in actual)
        return str(expected).casefold() in str(actual).casefold()
    if op == "equals":
        return str(actual).casefold() == str(expected).casefold()
    if op == "matches":
        values = actual if isinstance(actual, list) else [actual]
        return any(re.search(str(expected), str(value), re.IGNORECASE | re.DOTALL) for value in values)
    if op in {"gte", "lte"}:
        try:
            left, right = float(actual), float(expected)
        except (TypeError, ValueError):
            return False
        return left >= right if op == "gte" else left <= right
    raise ValueError(f"Unsupported selector operator: {op}")


def selector_matches(selector: dict, card: dict, text: str | None = None) -> bool:
    """Evaluate the deliberately small, portable selector grammar."""
    text = text if text is not None else str(_get(card, "oracle_text") or "")
    if not isinstance(selector, dict):
        raise ValueError("Selector must be an object")
    if "field" in selector:
        return _condition_matches(selector, card, text)
    if "all" in selector:
        return all(selector_matches(item, card, text) for item in selector["all"])
    if "any" in selector:
        return any(selector_matches(item, card, text) for item in selector["any"])
    raise ValueError(f"Selector must contain field, all, or any: {selector}")


def load_detection_registry(path: Path | None = None) -> dict:
    """Load the shared, versioned detector definitions used by all set policies."""
    path = path or Path(__file__).resolve().parents[1] / "website/data/global-synergy-detections.json"
    return json.loads(path.read_text(encoding="utf-8"))


def _signal_selector(signal: dict, detections: dict | None) -> dict:
    """Resolve a global detector reference; retain inline selectors for test fixtures."""
    if signal.get("detection_ref"):
        if not detections or signal["detection_ref"] not in detections.get("detections", {}):
            raise ValueError(f"unknown global detection reference: {signal['detection_ref']}")
        return detections["detections"][signal["detection_ref"]]["selector"]
    return signal.get("selector")


def validate_policy(policy: dict, detections: dict | None = None) -> list[str]:
    errors = []
    if detections is None:
        try:
            detections = load_detection_registry()
        except (OSError, ValueError):
            detections = None
    if detections is not None:
        if detections.get("schema_version") != 2:
            errors.append("global detection registry schema_version must be 2")
        for detector_id, detector in (detections.get("detections") or {}).items():
            detection_type = detector.get("detection_type", "synergy")
            if detection_type not in ALLOWED_DETECTION_TYPES:
                errors.append(f"global detection {detector_id}: unsupported detection_type {detection_type}")
            try:
                _validate_selector(detector.get("selector"))
            except (TypeError, ValueError, KeyError) as error:
                errors.append(f"global detection {detector_id}: {error}")
    if policy.get("schema_version") != 2:
        errors.append("schema_version must be 2")
    if policy.get("policy_bundle_version") != "1.0.0":
        errors.append("policy_bundle_version must be 1.0.0")
    if policy.get("policy_contract", {}).get("engine") != ENGINE:
        errors.append("policy_contract.engine is missing or unsupported")
    contract = policy.get("policy_contract") or {}
    if contract.get("engine_version") not in SUPPORTED_ENGINE_VERSIONS:
        errors.append("policy_contract.engine_version is missing or unsupported")
    if contract.get("text_normalization", {}).get("strip_parenthetical_reminder_text") is not True:
        errors.append("policy_contract must require parenthetical reminder-text stripping")
    if contract.get("watermark_policy", {}).get("scoring_effect") != 0:
        errors.append("watermark metadata must have zero scoring effect")
    audit = policy.get("validation_audit") or {}
    if not audit.get("source_file") or not isinstance(audit.get("card_count"), int) or audit.get("card_count", 0) <= 0:
        errors.append("validation_audit must identify a non-empty acquired Scryfall card catalog")
    archetypes = policy.get("archetypes")
    if not isinstance(archetypes, list) or not archetypes:
        return errors + ["archetypes must be a non-empty array"]
    names, ids = set(), set()
    for archetype in archetypes:
        name, aid = archetype.get("name"), archetype.get("archetype_id")
        if not name or name in names:
            errors.append(f"missing or duplicate archetype name: {name}")
        names.add(name)
        if not aid or aid in ids:
            errors.append(f"missing or duplicate archetype_id: {aid}")
        ids.add(aid)
        scoring = archetype.get("scoring_policy") or {}
        if scoring.get("engine") != ENGINE:
            errors.append(f"{name}: unsupported scoring policy engine")
        caps = scoring.get("role_caps") or {}
        if any(not isinstance(caps.get(role), int) or caps.get(role, -1) < 0 for role in ALLOWED_ROLES):
            errors.append(f"{name}: role_caps must define non-negative integer caps for every role")
        if not isinstance(scoring.get("score_bands"), list) or not scoring.get("score_bands"):
            errors.append(f"{name}: score_bands must be a non-empty array")
        if scoring.get("modal_policy", {}).get("aggregation") != "best_legal_mode_selection":
            errors.append(f"{name}: modal aggregation must select the best legal mode selection")
        if not scoring.get("modal_policy", {}).get("selection_rules"):
            errors.append(f"{name}: modal selection_rules are required")
        selection_rules = scoring.get("modal_policy", {}).get("selection_rules") or []
        if not selection_rules or not any("default" in rule for rule in selection_rules):
            errors.append(f"{name}: modal selection_rules must include a default rule")
        for rule in selection_rules:
            bounds = rule.get("default", rule)
            minimum = bounds.get("min_modes")
            maximum = bounds.get("max_modes")
            if not isinstance(minimum, int) or (not isinstance(maximum, int) and maximum != "all"):
                errors.append(f"{name}: modal selection rule has invalid mode bounds")
            elif maximum != "all" and (minimum < 0 or maximum < minimum):
                errors.append(f"{name}: modal selection rule has inconsistent mode bounds")
        assessment = archetype.get("policy_assessment") or {}
        if assessment.get("coverage_status") not in {"enabler_only", "support_only", "payoff_only", "enabler_and_payoff"}:
            errors.append(f"{name}: policy_assessment coverage_status is missing or invalid")
        audit_signals = (audit.get("archetypes") or {}).get(aid, {})
        signals = scoring.get("signals")
        if not isinstance(signals, list) or not signals:
            errors.append(f"{name}: signals must be a non-empty array")
            continue
        signal_ids = set()
        for signal in signals:
            sid = signal.get("id")
            if not sid or sid in signal_ids:
                errors.append(f"{name}: missing or duplicate signal id {sid}")
            signal_ids.add(sid)
            evidence_audit = audit_signals.get(sid) or {}
            if not isinstance(evidence_audit.get("matched_card_count"), int) or evidence_audit.get("matched_card_count", -1) < 0:
                errors.append(f"{name}/{sid}: audit must preserve a non-negative match count (zero is valid evidence)")
            if signal.get("role") not in ALLOWED_ROLES:
                errors.append(f"{name}/{sid}: unsupported role")
            if not isinstance(signal.get("points"), int) or signal["points"] <= 0:
                errors.append(f"{name}/{sid}: points must be a positive integer")
            try:
                _validate_selector(_signal_selector(signal, detections))
                if signal.get("detection_ref") and not detections:
                    raise ValueError("global detection registry is unavailable")
            except (TypeError, ValueError, KeyError) as error:
                errors.append(f"{name}/{sid}: {error}")
        for annotation in scoring.get("cost_annotations", []):
            try:
                _validate_selector(annotation.get("selector"))
            except (TypeError, ValueError, KeyError) as error:
                errors.append(f"{name}/{annotation.get('id')}: {error}")
    return errors


def _validate_selector(selector: Any):
    if not isinstance(selector, dict):
        raise ValueError("selector must be an object")
    if "field" in selector:
        if selector["field"] not in ALLOWED_FIELDS:
            raise ValueError(f"unsupported field {selector['field']}")
        if selector.get("op") not in ALLOWED_OPERATORS:
            raise ValueError(f"unsupported operator {selector.get('op')}")
        if "value" not in selector:
            raise ValueError("selector value is required")
        if selector["op"] == "matches":
            try:
                re.compile(str(selector["value"]), re.IGNORECASE | re.DOTALL)
            except re.error as error:
                raise ValueError(f"invalid selector regular expression: {error}") from error
        return
    if "all" in selector or "any" in selector:
        key = "all" if "all" in selector else "any"
        if not isinstance(selector[key], list) or not selector[key]:
            raise ValueError(f"{key} must be a non-empty array")
        for child in selector[key]:
            _validate_selector(child)
        return
    raise ValueError("selector requires field, all, or any")


def _strip_reminder_text(value: str) -> str:
    """Remove parenthetical reminder text so reminder examples are not scored as rules."""
    previous = None
    cleaned = value
    while previous != cleaned:
        previous = cleaned
        cleaned = re.sub(r"\([^()]*\)", " ", cleaned)
    return re.sub(r"[ \t]+", " ", cleaned)


def _is_player_modal(card: dict) -> bool:
    """True only when Oracle text has a real bulleted modal choice made by the player."""
    faces = card.get("card_faces") or card.get("cardFaces") or []
    texts = [face.get("oracle_text") or face.get("oracleText") or "" for face in faces] if faces else [_get(card, "oracle_text") or ""]
    for raw in texts:
        lines = _strip_reminder_text(str(raw)).splitlines()
        first_bullet = next((index for index, line in enumerate(lines) if line.lstrip().startswith("•")), None)
        if first_bullet is None:
            continue
        bullets = sum(1 for line in lines[first_bullet:] if line.lstrip().startswith("•"))
        if bullets < 2:
            continue
        header = "\n".join(lines[:first_bullet])
        if re.search(r"\b(?:target )?opponent chooses\b", header, re.IGNORECASE):
            continue
        if re.search(r"\bchoose\s+(?:one|two|three|one or more|up to (?:one|two|three)|any number)\b", header, re.IGNORECASE):
            return True
    return False


def _oracle_modes(card: dict, modal_policy: dict) -> list[str]:
    text = _strip_reminder_text(str(_get(card, "oracle_text") or ""))
    faces = card.get("card_faces") or card.get("cardFaces") or []
    face_texts = [_strip_reminder_text(str(face.get("oracle_text") or face.get("oracleText") or "")) for face in faces]
    if face_texts:
        text = "\n".join([text, *face_texts]).strip()
    # Oracle bullet modes are separate alternatives. Keep the lead-in attached
    # to the first mode; each bullet begins a new mutually exclusive mode.
    lines = text.splitlines()
    bullet_indices = [i for i, line in enumerate(lines) if line.lstrip().startswith(("•", "• "))]
    if len(bullet_indices) < 2:
        return [text]
    modes = []
    prefix = "\n".join(lines[:bullet_indices[0]]).strip()
    for index, start in enumerate(bullet_indices):
        end = bullet_indices[index + 1] if index + 1 < len(bullet_indices) else len(lines)
        segment = "\n".join(lines[start:end]).strip()
        if index == 0 and prefix:
            segment = prefix + "\n" + segment
        modes.append(segment)
    return modes or [text]


def _modal_selection_bounds(card: dict, modal_policy: dict, mode_count: int) -> tuple[int, int]:
    """Return legal mode-selection bounds from the policy's ordered header rules."""
    text = _strip_reminder_text(str(_get(card, "oracle_text") or ""))
    faces = card.get("card_faces") or card.get("cardFaces") or []
    text += "\n" + "\n".join(
        _strip_reminder_text(str(face.get("oracle_text") or face.get("oracleText") or ""))
        for face in faces
    )
    header = text.split("•", 1)[0].casefold()
    for rule in modal_policy.get("selection_rules", []):
        if "header_contains" in rule and rule["header_contains"].casefold() in header:
            minimum = int(rule.get("min_modes", 1))
            maximum = rule.get("max_modes", 1)
            maximum = mode_count if maximum == "all" else int(maximum)
            return min(minimum, mode_count), min(maximum, mode_count)
        if "default" in rule:
            default = rule["default"]
            return min(int(default.get("min_modes", 1)), mode_count), min(int(default.get("max_modes", 1)), mode_count)
    return 1, min(1, mode_count)


def _score_from_points(points: int, bands: list[dict]) -> int:
    for band in bands:
        if band["min_points"] <= points <= band["max_points"]:
            return band["score"]
    raise ValueError(f"No score band covers {points} points")


def evaluate_card(card: dict, policy: dict, detections: dict | None = None) -> dict:
    """Return deterministic per-card/per-archetype policy matches and score."""
    if detections is None:
        try:
            detections = load_detection_registry()
        except (OSError, ValueError):
            detections = None
    errors = validate_policy(policy, detections)
    if errors:
        raise ValueError("Invalid synergy policy: " + "; ".join(errors))
    result = []
    watermark = card.get("watermark")  # diagnostic only; never passed to selectors
    for archetype in policy["archetypes"]:
        scoring = archetype["scoring_policy"]
        modes = _oracle_modes(card, scoring.get("modal_policy", {}))
        per_mode: list[dict[str, list[dict]]] = []
        for mode_text in modes:
            by_role = {role: [] for role in ALLOWED_ROLES}
            for signal in scoring["signals"]:
                if selector_matches(_signal_selector(signal, detections), card, mode_text):
                    by_role[signal["role"]].append({
                        "id": signal["id"], "points": signal["points"],
                        "rationale": signal["rationale"],
                    })
            per_mode.append(by_role)
        caps = scoring.get("role_caps", {})
        min_modes, max_modes = _modal_selection_bounds(card, scoring.get("modal_policy", {}), len(per_mode))
        best_selection = None
        best_total = -1
        best_indices = None
        for selection_size in range(min_modes, max_modes + 1):
            for indices in combinations(range(len(per_mode)), selection_size):
                combined = {role: {} for role in ALLOWED_ROLES}
                for index in indices:
                    for role in ALLOWED_ROLES:
                        for signal in per_mode[index][role]:
                            combined[role][signal["id"]] = signal
                role_points_candidate = {
                    role: min(caps.get(role, 0), sum(signal["points"] for signal in combined[role].values()))
                    for role in ALLOWED_ROLES
                }
                total_candidate = min(6, sum(role_points_candidate.values()))
                if total_candidate > best_total or (
                    total_candidate == best_total and (best_indices is None or indices < best_indices)
                ):
                    best_total, best_indices = total_candidate, indices
                    best_selection = combined
        role_matches = {}
        role_points = {}
        for role in sorted(ALLOWED_ROLES):
            matches = list((best_selection or {}).get(role, {}).values())
            points = min(caps.get(role, 0), sum(item["points"] for item in matches))
            if matches:
                role_matches[role] = [item["id"] for item in matches]
            role_points[role] = points
        total_points = max(0, best_total)
        bands = scoring["score_bands"]
        score = _score_from_points(total_points, bands)
        full_text = _strip_reminder_text(str(_get(card, "oracle_text") or ""))
        faces = card.get("card_faces") or card.get("cardFaces") or []
        full_text += "\n" + "\n".join(_strip_reminder_text(str(face.get("oracle_text") or face.get("oracleText") or "")) for face in faces)
        annotations = []
        for annotation in scoring.get("cost_annotations", []):
            if selector_matches(annotation["selector"], card, full_text):
                annotations.append({"id": annotation["id"], "tag": annotation["tag"], "note": annotation["note"]})
        result.append({
            "archetype_id": archetype["archetype_id"],
            "archetype_name": archetype["name"],
            "score": score,
            "points": total_points,
            "role_points": role_points,
            "matched_signals": role_matches,
            "cost_annotations": annotations,
            "modal_mode_count": len(modes) if len(modes) > 1 else 0,
            "selected_modal_mode_indices": list(best_indices or []) if len(modes) > 1 else [],
            "watermark_hint": watermark,
            "watermark_scoring_effect": 0,
        })
    return {
        "engine": ENGINE,
        "engine_version": ENGINE_VERSION,
        "set_code": policy["set_code"],
        "card_id": card.get("id"),
        "card_name": card.get("name"),
        "archetypes": result,
    }


def main():
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--policy", type=Path, required=True)
    parser.add_argument("--cards", type=Path, required=True, help="Scryfall catalog JSON with a cards array")
    parser.add_argument("--output", type=Path)
    parser.add_argument("--detections", type=Path, help="Shared global detection registry (defaults to website/data/global-synergy-detections.json)")
    args = parser.parse_args()
    policy = json.loads(args.policy.read_text(encoding="utf-8"))
    detections = load_detection_registry(args.detections)
    cards_payload = json.loads(args.cards.read_text(encoding="utf-8"))
    cards = cards_payload if isinstance(cards_payload, list) else cards_payload.get("cards", [])
    output = [evaluate_card(card, policy, detections) for card in cards]
    encoded = json.dumps(output, indent=2, ensure_ascii=False) + "\n"
    if args.output:
        args.output.write_text(encoded, encoding="utf-8")
    else:
        print(encoded)


if __name__ == "__main__":
    main()
