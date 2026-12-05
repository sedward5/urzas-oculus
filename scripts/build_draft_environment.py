#!/usr/bin/env python3
"""Build a provenance-backed draft environment with observed card-level membership."""
from __future__ import annotations
import argparse, hashlib, json, re
from datetime import datetime, timezone
from pathlib import Path


def read_catalog(sets_root: Path, code: str) -> tuple[dict, list[dict]]:
    manifest_path = sets_root / code / "manifest.json"
    if not manifest_path.is_file():
        raise FileNotFoundError(f"{code} has no acquired manifest at {manifest_path}")
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    if str(manifest.get("set_code", "")).upper() != code:
        raise ValueError(f"{manifest_path} declares a different set code")
    sources = [item for item in manifest.get("files", []) if "scryfall" in str(item.get("path", "")).lower()]
    if len(sources) != 1:
        raise ValueError(f"{code} must have exactly one Scryfall source in its manifest")
    source = sources[0]
    source_path = (sets_root / code / source["path"]).resolve()
    if not source_path.is_relative_to((sets_root / code).resolve()):
        raise ValueError(f"{code} Scryfall source path escapes its set directory")
    if not source_path.is_file():
        raise FileNotFoundError(f"{code} Scryfall source is missing: {source_path}")
    raw = source_path.read_bytes()
    digest = hashlib.sha256(raw).hexdigest()
    if source.get("sha256") and source["sha256"] != digest:
        raise ValueError(f"{code} Scryfall source hash does not match its manifest")
    payload = json.loads(raw.decode("utf-8"))
    cards = payload if isinstance(payload, list) else payload.get("cards", payload.get("data", []))
    if not isinstance(cards, list) or not cards:
        raise ValueError(f"{code} Scryfall source has no cards")
    if any(not isinstance(card, dict) or str(card.get("set", "")).upper() != code for card in cards):
        raise ValueError(f"{code} Scryfall source contains a card with a different set code")
    if source.get("records") is not None and source["records"] != len(cards):
        raise ValueError(f"{code} Scryfall card count does not match its manifest")
    return manifest, cards


def load_set(sets_root: Path, code: str) -> dict:
    manifest, cards = read_catalog(sets_root, code)
    source = next(item for item in manifest["files"] if "scryfall" in str(item.get("path", "")).lower())
    source_path = (sets_root / code / source["path"]).resolve()
    return {
        "code": code, "name": manifest.get("set_name") or code,
        "manifestGeneratedAt": manifest["generated_at"], "cardCount": len(cards),
        "scryfallSource": {"path": str(source_path), "sha256": hashlib.sha256(source_path.read_bytes()).hexdigest()},
    }


def observed_membership(reconciliation_path: Path, code: str, catalog_cards: list[dict]) -> dict:
    report = json.loads(reconciliation_path.read_text(encoding="utf-8"))
    ids_by_oracle = {}
    for card in catalog_cards:
        oracle = card.get("oracle_id") or card.get("oracleID") or card.get("oracleId")
        if oracle and card.get("id"):
            ids_by_oracle.setdefault(oracle, set()).add(card["id"])
    matched_oracles, matched_names, unresolved_names = set(), set(), set()
    for record in report.get("records", []):
        candidates = record.get("candidates", [])
        matching = [item for item in candidates if str(item.get("setCode", "")).upper() == code]
        if matching and record.get("status") == "identity_resolved" and record.get("resolvedOracleID"):
            oracle = record["resolvedOracleID"]
            if oracle in ids_by_oracle:
                matched_oracles.add(oracle)
                matched_names.add(record.get("cardName", ""))
        elif matching or record.get("status") in {"ambiguous", "unmatched"}:
            unresolved_names.add(record.get("cardName", ""))
    included = sorted({printing_id for oracle in matched_oracles for printing_id in ids_by_oracle[oracle]})
    return {
        "basis": "17lands-observed-card-identities",
        "includedPrintingIDs": included,
        "includedOracleIDs": sorted(matched_oracles),
        "matchedCardNames": sorted(name for name in matched_names if name),
        "unresolvedCardNames": sorted(name for name in unresolved_names if name),
        "includedCardCount": len(included),
        "catalogCardCount": len(catalog_cards),
        "note": "17Lands supplies card names, not Scryfall printing IDs. Membership is resolved at Oracle identity; all matching printings in this companion catalog are retained.",
    }


def build(primary: str, additional: list[str], sets_root: Path,
          reconciliation_path: Path | None = None) -> dict:
    primary = primary.strip().upper()
    codes = [primary] + [item.strip().upper() for item in additional if item.strip()]
    if not re.fullmatch(r"[A-Z0-9]{2,8}", primary):
        raise ValueError(f"Invalid primary set code: {primary!r}")
    if len(codes) != len(set(codes)):
        raise ValueError("Primary and additional set codes must be unique")
    if len(codes) < 2:
        raise ValueError("At least one additional draft-environment set code is required")
    loaded = {code: read_catalog(sets_root, code)[1] for code in codes}
    if reconciliation_path is None:
        raise ValueError("A primary-set 17Lands reconciliation report is required for card-level companion membership")
    report = json.loads(reconciliation_path.read_text(encoding="utf-8"))
    if str(report.get("setCode", "")).upper() != primary:
        raise ValueError("Reconciliation report does not belong to the primary set")
    memberships = {
        code: observed_membership(reconciliation_path, code, loaded[code])
        for code in codes[1:]
    }
    return {
        "schemaVersion": 2, "artifactType": "urzas-oculus-draft-environment",
        "primarySetCode": primary, "additionalSetCodes": codes[1:], "setCodes": codes,
        "generatedAt": datetime.now(timezone.utc).isoformat(),
        "membershipBasis": "primary-catalog-plus-17lands-observed-companion-identities",
        "sets": [load_set(sets_root, code) for code in codes],
        "cardMembership": memberships,
        "limitations": [
            "The primary set includes its full Scryfall catalog. Companion catalogs remain complete acquisitions, but only card identities observed in the primary set's 17Lands records are environment members.",
            "17Lands card names do not identify a particular Scryfall printing. Companion membership is resolved by Oracle identity and retains matching printings in the companion catalog.",
            "Ambiguous and unmatched 17Lands names are reported but never guessed into companion membership.",
            "Each set retains its own Scryfall identity and predictive artifact. This manifest does not relabel cards as belonging to the primary set.",
            "17Lands archives and observed metrics are not acquired or reprocessed by this expansion step.",
        ],
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--primary", required=True)
    parser.add_argument("--additional", required=True, help="Comma- or whitespace-separated additional Scryfall set codes")
    parser.add_argument("--sets-root", type=Path, default=Path("website/static/data/sets"))
    parser.add_argument("--reconciliation", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    additional = re.split(r"[,\s]+", args.additional.strip())
    result = build(args.primary, additional, args.sets_root, args.reconciliation)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    for code, membership in result["cardMembership"].items():
        print(f"{code}: {membership['includedCardCount']}/{membership['catalogCardCount']} cards included by observed 17Lands identity")


if __name__ == "__main__":
    main()
