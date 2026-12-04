#!/usr/bin/env python3
"""Build Hugo's lookup index from the canonical per-set metrics artifacts.

The per-set JSON files remain the source of truth. This file is only a
build-time lookup index so Hugo templates can resolve a printing ID quickly.
No metric values are transformed or recalculated.
"""
import argparse
import json
from pathlib import Path


ARTIFACT_TYPE = "urzas-oculus-card-metrics"
SCHEMA_VERSION = 1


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
        sets[code] = artifact
    return {"schemaVersion": SCHEMA_VERSION, "sets": sets}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument("--output", type=Path, default=Path("website/data/card_scores.json"))
    args = parser.parse_args()
    result = build_index(args.root)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"Indexed canonical metrics for {len(result['sets'])} set(s).")


if __name__ == "__main__":
    main()
