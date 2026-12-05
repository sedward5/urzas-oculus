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


def normalized_name(value: str) -> str:
    return " ".join(str(value or "").casefold().split())


def card_array(path: Path) -> list[dict]:
    payload = json.loads(path.read_text(encoding="utf-8"))
    cards = payload.get("cards") if isinstance(payload, dict) else payload
    if not isinstance(cards, list):
        raise ValueError(f"{path}: expected a card array")
    return cards


def add_environment_reconciled_observations(root: Path, code: str, artifact: dict) -> None:
    """Join primary-format observations to explicitly eligible companion identities.

    This lookup is restricted to Oracle IDs and printing IDs already recorded
    in the primary environment manifest. It never borrows companion-format
    observations or changes canonical metrics.
    """
    data_root = root / "website/static/data"
    environment_path = data_root / "draft-environments" / code / "current.json"
    reconciliation_path = data_root / "reconciliation" / code / "current.json"
    if not environment_path.is_file() or not reconciliation_path.is_file():
        return
    environment = json.loads(environment_path.read_text(encoding="utf-8"))
    if environment.get("artifactType") != "urzas-oculus-draft-environment":
        raise ValueError(f"{environment_path}: unexpected artifactType")
    if str(environment.get("primarySetCode", "")).upper() != code:
        raise ValueError(f"{environment_path}: primary set identity mismatch")
    reconciliation = json.loads(reconciliation_path.read_text(encoding="utf-8"))
    if reconciliation.get("artifactType") != RECONCILIATION_TYPE:
        raise ValueError(f"{reconciliation_path}: unexpected artifactType")
    if str(reconciliation.get("setCode", "")).upper() != code:
        raise ValueError(f"{reconciliation_path}: set identity mismatch")

    allowed_oracles: set[str] = set()
    oracle_printings: dict[str, set[str]] = {}
    name_oracles: dict[str, set[str]] = {}
    companion_codes = set()
    for companion in environment.get("sets", []):
        companion_code = str(companion.get("code", "")).upper()
        if companion_code == code:
            continue
        companion_codes.add(companion_code)
        membership = (environment.get("cardMembership") or {}).get(companion_code) or {}
        included_printings = set(membership.get("includedPrintingIDs") or [])
        included_oracles = set(membership.get("includedOracleIDs") or [])
        if not included_printings or not included_oracles:
            continue
        catalog_path = data_root / "sets" / companion_code / "scryfall" / f"{companion_code.lower()}-cards.json"
        if not catalog_path.is_file():
            raise ValueError(f"{environment_path}: missing companion catalog {catalog_path}")
        for card in card_array(catalog_path):
            printing_id, oracle_id = card.get("id"), card.get("oracle_id")
            if printing_id not in included_printings or oracle_id not in included_oracles:
                continue
            allowed_oracles.add(oracle_id)
            oracle_printings.setdefault(oracle_id, set()).add(printing_id)
            for name in [card.get("name"), *(face.get("name") for face in card.get("card_faces") or [])]:
                key = normalized_name(name)
                if key:
                    name_oracles.setdefault(key, set()).add(oracle_id)

    reconciled: dict[str, dict] = {}
    candidate_record_count = 0
    joined_record_count = 0
    unresolved_record_count = 0
    for record in reconciliation.get("records") or []:
        status = record.get("status")
        candidate_codes = {
            str(candidate.get("setCode", "")).upper()
            for candidate in record.get("candidates") or []
        }
        is_environment_candidate = (
            status in {"unmatched", "ambiguous"}
            or (status == "identity_resolved" and bool(candidate_codes - {code}))
        )
        if not is_environment_candidate:
            continue
        candidate_record_count += 1
        metrics = record.get("metrics")
        if not isinstance(metrics, dict) or not metrics:
            unresolved_record_count += 1
            continue
        oracle_id = None
        if status == "identity_resolved":
            # The resolved cross-set identity must be explicitly eligible.
            if not (candidate_codes & companion_codes):
                unresolved_record_count += 1
                continue
            oracle_id = record.get("resolvedOracleID")
        else:
            # Older reports may predate cross-set candidate reconciliation.
            # Exact card/face-name matching is safe only when it resolves to
            # one Oracle identity inside the confirmed eligible pool.
            identities = name_oracles.get(normalized_name(record.get("cardName")), set())
            if len(identities) == 1:
                oracle_id = next(iter(identities))
        if not oracle_id or oracle_id not in allowed_oracles:
            unresolved_record_count += 1
            continue
        printing_ids = oracle_printings.get(oracle_id, set())
        if not printing_ids:
            unresolved_record_count += 1
            continue
        joined_record_count += 1
        for printing_id in printing_ids:
            reconciled.setdefault(printing_id, metrics)

    artifact["environmentReconciledObserved"] = reconciled
    artifact["environmentReconciliation"] = {
        "generatedAt": reconciliation.get("generatedAt"),
        "candidateRecordCount": candidate_record_count,
        "joinedRecordCount": joined_record_count,
        "unresolvedRecordCount": unresolved_record_count,
        "joinedPrintingCount": len(reconciled),
        "companionSetCodes": sorted(companion_codes),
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
        add_environment_reconciled_observations(root, code, artifact)
        sets[code] = artifact
    return {"schemaVersion": 1, "sets": sets}


def build_environment_index(result: dict) -> dict:
    """Return the small deployable lookup for primary-format companion observations."""
    sets = {}
    for code, artifact in result.get("sets", {}).items():
        if artifact.get("environmentReconciledObserved"):
            sets[code] = {
                "environmentReconciledObserved": artifact["environmentReconciledObserved"],
                "environmentReconciliation": artifact.get("environmentReconciliation", {}),
            }
    return {"schemaVersion": 1, "sets": sets}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument("--output", type=Path, default=Path("website/data/card_scores.json"))
    args = parser.parse_args()
    result = build_index(args.root)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    environment_output = args.output.with_name("card_scores_environment.json")
    environment_index = build_environment_index(result)
    environment_output.write_text(
        json.dumps(environment_index, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    joined = sum(item.get("reconciliation", {}).get("joinedCount", 0) for item in result["sets"].values())
    environment_joined = sum(item.get("environmentReconciliation", {}).get("joinedRecordCount", 0) for item in result["sets"].values())
    environment_unresolved = sum(item.get("environmentReconciliation", {}).get("unresolvedRecordCount", 0) for item in result["sets"].values())
    print(f"Indexed canonical metrics for {len(result['sets'])} set(s); joined {joined} same-set and {environment_joined} environment observations ({environment_unresolved} unresolved).")


if __name__ == "__main__":
    main()
