#!/usr/bin/env python3
"""Reconcile 17Lands card names against acquired Scryfall set catalogs.

This is an audit/reporting tool. It never edits source metrics, chooses a
printing when several printings share an Oracle identity, or guesses when
multiple Oracle identities are plausible.
"""
import argparse
import json
from collections import defaultdict
from pathlib import Path


def normalize(value):
    return " ".join(str(value or "").casefold().split())


def read_json(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def catalog_record(raw, source):
    name = raw.get("name") or raw.get("cardName")
    if not name:
        return None
    faces = raw.get("card_faces") or raw.get("cardFaces") or []
    face_names = [face.get("name") for face in faces if face.get("name")]
    set_code = raw.get("set") or raw.get("setCode") or raw.get("set_code")
    return {
        "scryfallID": raw.get("id") or raw.get("scryfallID"),
        "oracleID": raw.get("oracle_id") or raw.get("oracleID") or raw.get("oracleId"),
        "name": name,
        "setCode": str(set_code or "").upper(),
        "layout": raw.get("layout"),
        "faceNames": face_names,
        "source": str(source),
    }


def load_catalogs(paths):
    records = {}
    for path in paths:
        payload = read_json(path)
        if isinstance(payload, dict):
            payload = payload.get("data") or payload.get("cards") or []
        if not isinstance(payload, list):
            raise ValueError(f"{path}: expected a card array or an object containing data/cards")
        for raw in payload:
            if not isinstance(raw, dict):
                continue
            card = catalog_record(raw, path)
            if card and card["scryfallID"]:
                records[card["scryfallID"]] = card
    return list(records.values())


def build_indexes(cards):
    full, faces = defaultdict(list), defaultdict(list)
    for card in cards:
        full[normalize(card["name"])].append(card)
        for face in card["faceNames"]:
            faces[normalize(face)].append(card)
    return full, faces


def unique_cards(cards):
    return {card["scryfallID"]: card for card in cards}.values()


def candidate_group(name, set_code, full, faces):
    key = normalize(name)
    exact = list(unique_cards(full.get(key, [])))
    face = list(unique_cards(faces.get(key, [])))
    same_set = [card for card in exact if card["setCode"] == set_code]
    if same_set:
        return same_set, "exact_same_set"
    same_set_faces = [card for card in face if card["setCode"] == set_code]
    if same_set_faces:
        return same_set_faces, "front_face_same_set"
    if exact:
        return exact, "exact_cross_set"
    if face:
        return face, "front_face_cross_set"
    return [], "unmatched"


def reconcile(observed, set_code, cards):
    full, faces = build_indexes(cards)
    metrics = observed.get("metrics")
    if not isinstance(metrics, list):
        raise ValueError("observed artifact must contain a metrics array")
    rows = []
    for metric in metrics:
        name = metric.get("cardName")
        if not name:
            raise ValueError("observed metric is missing cardName")
        candidates, match_kind = candidate_group(name, set_code, full, faces)
        oracle_ids = sorted({card["oracleID"] for card in candidates if card["oracleID"]})
        if not candidates:
            status, confidence, resolved_oracle, resolved_printing = "unmatched", "none", None, None
        elif len(oracle_ids) == 1:
            status, confidence, resolved_oracle = "identity_resolved", "high", oracle_ids[0]
            resolved_printing = candidates[0]["scryfallID"] if len(candidates) == 1 else None
        else:
            status, confidence, resolved_oracle, resolved_printing = "ambiguous", "low", None, None
        rows.append({
            "cardName": name,
            "matchKind": match_kind,
            "status": status,
            "confidence": confidence,
            "resolvedOracleID": resolved_oracle,
            "resolvedScryfallID": resolved_printing,
            "candidateCount": len(candidates),
            "candidateOracleCount": len(oracle_ids),
            "candidates": [{
                "scryfallID": card["scryfallID"],
                "oracleID": card["oracleID"],
                "name": card["name"],
                "setCode": card["setCode"],
                "layout": card["layout"],
                "matchedFace": next((face for face in card["faceNames"]
                                     if normalize(face) == normalize(name)), None),
            } for card in sorted(candidates, key=lambda item: (item["setCode"], item["name"], item["scryfallID"]))],
            "metrics": metric,
        })
    rows.sort(key=lambda row: normalize(row["cardName"]))
    counts = defaultdict(int)
    for row in rows:
        counts[row["status"]] += 1
    return {
        "schemaVersion": 1,
        "artifactType": "urzas-oculus-17lands-reconciliation",
        "setCode": set_code,
        "snapshotID": observed.get("snapshotID"),
        "generatedAt": observed.get("generatedAt"),
        "catalogCardCount": len(cards),
        "summary": {
            "metricRecordCount": len(rows),
            "identityResolvedCount": counts["identity_resolved"],
            "ambiguousCount": counts["ambiguous"],
            "unmatchedCount": counts["unmatched"],
            "printingResolvedCount": sum(row["resolvedScryfallID"] is not None for row in rows),
        },
        "records": rows,
        "limitations": [
            "This report resolves names to candidate Scryfall identities; it does not alter or recalculate 17Lands metrics.",
            "A unique Oracle identity does not imply a unique printing. Printing IDs are emitted only when exactly one candidate printing remains.",
            "Catalog coverage is limited to the Scryfall files supplied to this run; unmatched names are not proof that a card is absent from Scryfall.",
            "Cross-set matches identify candidate printings from other acquired set catalogs; they do not assert draft-set membership.",
        ],
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--observed", required=True, type=Path)
    parser.add_argument("--catalog-root", required=True, type=Path,
                        help="Root containing acquired set catalogs under */scryfall/*-cards.json")
    parser.add_argument("--set", required=True)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    catalogs = sorted(args.catalog_root.glob("*/scryfall/*-cards.json"))
    if not catalogs:
        raise SystemExit(f"No acquired Scryfall catalogs found under {args.catalog_root}")
    result = reconcile(read_json(args.observed), args.set.upper(), load_catalogs(catalogs))
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, indent=2, ensure_ascii=False, sort_keys=True) + "\n",
                           encoding="utf-8")
    print("Reconciled {metricRecordCount} metrics: {identityResolvedCount} identities, "
          "{ambiguousCount} ambiguous, {unmatchedCount} unmatched.".format(**result["summary"]))


if __name__ == "__main__":
    main()
