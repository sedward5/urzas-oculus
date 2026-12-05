#!/usr/bin/env python3
"""Build an explicit, provenance-backed mapping of a draft environment's Scryfall sets."""
from __future__ import annotations
import argparse, hashlib, json, re
from datetime import datetime, timezone
from pathlib import Path

def load_set(sets_root: Path, code: str) -> dict:
    manifest_path = sets_root / code / "manifest.json"
    if not manifest_path.is_file(): raise FileNotFoundError(f"{code} has no acquired manifest at {manifest_path}")
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    if str(manifest.get("set_code", "")).upper() != code: raise ValueError(f"{manifest_path} declares a different set code")
    sources = [item for item in manifest.get("files", []) if "scryfall" in str(item.get("path", "")).lower()]
    if len(sources) != 1: raise ValueError(f"{code} must have exactly one Scryfall source in its manifest")
    source = sources[0]
    source_path = (sets_root / code / source["path"]).resolve()
    if not source_path.is_relative_to((sets_root / code).resolve()):
        raise ValueError(f"{code} Scryfall source path escapes its set directory")
    if not source_path.is_file(): raise FileNotFoundError(f"{code} Scryfall source is missing: {source_path}")
    raw = source_path.read_bytes()
    digest = hashlib.sha256(raw).hexdigest()
    if source.get("sha256") and source["sha256"] != digest: raise ValueError(f"{code} Scryfall source hash does not match its manifest")
    payload = json.loads(raw.decode("utf-8"))
    cards = payload if isinstance(payload, list) else payload.get("cards", payload.get("data", []))
    if not isinstance(cards, list) or not cards: raise ValueError(f"{code} Scryfall source has no cards")
    if any(not isinstance(card, dict) or str(card.get("set", "")).upper() != code for card in cards):
        raise ValueError(f"{code} Scryfall source contains a card with a different set code")
    if source.get("records") is not None and source["records"] != len(cards): raise ValueError(f"{code} Scryfall card count does not match its manifest")
    return {"code": code, "name": manifest.get("set_name") or code,
            "manifestGeneratedAt": manifest["generated_at"], "cardCount": len(cards),
            "scryfallSource": {"path": str(source_path), "sha256": digest}}

def build(primary: str, additional: list[str], sets_root: Path) -> dict:
    primary = primary.strip().upper()
    codes = [primary] + [item.strip().upper() for item in additional if item.strip()]
    if not re.fullmatch(r"[A-Z0-9]{2,8}", primary): raise ValueError(f"Invalid primary set code: {primary!r}")
    if len(codes) != len(set(codes)): raise ValueError("Primary and additional set codes must be unique")
    if len(codes) < 2: raise ValueError("At least one additional draft-environment set code is required")
    return {
        "schemaVersion": 1, "artifactType": "urzas-oculus-draft-environment",
        "primarySetCode": primary, "additionalSetCodes": codes[1:], "setCodes": codes,
        "generatedAt": datetime.now(timezone.utc).isoformat(),
        "membershipBasis": "maintainer-confirmed-draft-environment",
        "sets": [load_set(sets_root, code) for code in codes],
        "limitations": [
            "Additional set membership is supplied explicitly by the maintainer; it is not inferred from card-name matches.",
            "Each set retains its own Scryfall identity and predictive artifact. This manifest does not merge distinct printings or relabel cards as belonging to the primary set.",
            "17Lands archives and observed metrics are not acquired or reprocessed by this expansion step.",
        ],
    }

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--primary", required=True)
    parser.add_argument("--additional", required=True, help="Comma- or whitespace-separated additional Scryfall set codes")
    parser.add_argument("--sets-root", type=Path, default=Path("website/static/data/sets"))
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    additional = re.split(r"[,\s]+", args.additional.strip())
    result = build(args.primary, additional, args.sets_root)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(" ".join(result["setCodes"]))

if __name__ == "__main__": main()
