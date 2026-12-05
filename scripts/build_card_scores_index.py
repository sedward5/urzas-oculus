#!/usr/bin/env python3
"""Build Hugo's lookup index from canonical metrics and verified name reconciliation.

Canonical per-set artifacts remain the source of truth. Reconciliation is
used only as a display-time join when one 17Lands name resolves to exactly
one Scryfall printing in the same set. The source artifacts are never changed.
"""
import argparse
import json
from pathlib import Path


ARTIFACT_TYPE = "urzas-oculus-card-metrics"
RECONCILIATION_TYPE = "urzas-oculus-17lands-reconciliation"
SCHEMA_VERSION = 1


def add_reconciled_observations(root: Path, code: str, artifact: dict) -> None:
    path = root / "website/static/data/reconciliation" / code / "current.json"
    if not path.is_file():
        return
    reconciliation = json.loads(path.read_text(encoding="utf-8"))
    if reconciliation.get("artifactType") != RECONCILIATION_TYPE:
        raise ValueError(f"{path}: unexpected artifactType")
    if str(reconciliation.get("setCode", "")).upper() != code:
        raise ValueError(f"{path}: set identity mismatch")
    records = reconciliation.get("records")
    if not isinstance(records, list):
        raise ValueError(f"{path}: records must be an array")

    cards_by_id = {card["printingID"]: card for card in artifact["cards"]}
    reconciled = {}
    face_name_count = 0
    for record in records:
        if record.get("status") != "identity_resolved":
            continue
        printing_id = record.get("resolvedScryfallID")
        candidates = record.get("candidates")
        metrics = record.get("metrics")
        if not printing_id or not isinstance(candidates, list) or len(candidates) != 1:
            continue
        candidate = candidates[0]
        if str(candidate.get("setCode", "")).upper() != code:
            continue
        if printing_id not in cards_by_id or not isinstance(metrics, dict):
            continue
        existing = cards_by_id[printing_id].get("observed")
        if isinstance(existing, dict) and existing:
            continue
        reconciled[printing_id] = metrics
        if "face" in str(record.get("matchKind", "")):
            face_name_count += 1

    artifact["reconciledObserved"] = reconciled
    artifact["reconciliation"] = {
        "generatedAt": reconciliation.get("generatedAt"),
        "snapshotID": reconciliation.get("snapshotID"),
        "summary": reconciliation.get("summary", {}),
        "joinedCount": len(reconciled),
        "faceNameJoinedCount": face_name_count,
    }


def build_index(root: Path) -> dict:
    sets = {}
    metrics_root = root / "website/static/data/metrics"
    for set_dir in sorted(metrics_root.iterdir()) if metrics_root.is_dir() else []:
        if not set_dir.is_dir():
            continue
        code = set_dir.name.upper()
        path = set_dir / "current.json"
        if not path.is_file():
            continue
        artifact = json.loads(path.read_text(encoding="utf-8"))
        if artifact.get("schemaVersion") != SCHEMA_VERSION:
            raise ValueError(f"{path}: unsupported schemaVersion")
        if artifact.get("artifactType") != ARTIFACT_TYPE:
            raise ValueError(f"{path}: unexpected artifactType")
        if artifact.get("set", {}).get("code") != code:
            raise ValueError(f"{path}: set identity mismatch")
        cards = artifact.get("cards")
        if not isinstance(cards, list):
            raise ValueError(f"{path}: cards must be an array")
        ids = [card.get("printingID") for card in cards]
        if any(not value for value in ids) or len(ids) != len(set(ids)):
            raise ValueError(f"{path}: missing or duplicate printingID")
        add_reconciled_observations(root, code, artifact)
        sets[code] = artifact
    return {"schemaVersion": 1, "sets": sets}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument("--output", type=Path, default=Path("website/data/card_scores.json"))
    args = parser.parse_args()
    result = build_index(args.root)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    joined = sum(item.get("reconciliation", {}).get("joinedCount", 0) for item in result["sets"].values())
    print(f"Indexed canonical metrics for {len(result['sets'])} set(s); joined {joined} uniquely reconciled observations.")


if __name__ == "__main__":
    main()
