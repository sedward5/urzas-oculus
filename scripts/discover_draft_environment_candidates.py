#!/usr/bin/env python3
"""Find same-release Scryfall set-code candidates for unmatched 17Lands card names.

This is deterministic evidence gathering, not automatic draft-environment membership
assignment. A maintainer must confirm candidate codes before expansion.
"""
from __future__ import annotations

import argparse
import json
import re
import time
from collections import defaultdict
from datetime import date
from pathlib import Path
from urllib.parse import quote
from urllib.request import Request, urlopen

CARDS_API = "https://api.scryfall.com/cards/search"
USER_AGENT = "UrzasOculus-DraftEnvironmentDiscovery/1.0"
RELEASE_WINDOW_DAYS = 7
STRONG_WINDOW_DAYS = 2
BATCH_SIZE = 6


def normalize(value: str) -> str:
    return " ".join(str(value or "").casefold().split())


def read_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def fetch_json(url: str) -> dict:
    request = Request(url, headers={"User-Agent": USER_AGENT, "Accept": "application/json"})
    with urlopen(request, timeout=45) as response:
        return json.loads(response.read().decode("utf-8"))


def exact_query_name(name: str) -> str:
    escaped = str(name).replace("\\", "\\\\").replace('"', '\\"')
    return f'!"{escaped}"'


def search_printings(names: list[str], fetcher=fetch_json, sleeper=time.sleep) -> list[dict]:
    """Search all printings for a small batch of exact card names."""
    query = "lang:en (" + " or ".join(exact_query_name(name) for name in names) + ")"
    url = f"{CARDS_API}?q={quote(query, safe='')}&unique=prints&order=released"
    cards = []
    while url:
        payload = fetcher(url)
        if payload.get("object") == "error":
            raise RuntimeError(payload.get("details") or "Scryfall search failed")
        cards.extend(payload.get("data") or [])
        next_url = payload.get("next_page") if payload.get("has_more") else None
        if next_url:
            sleeper(0.12)
        url = next_url
    return cards


def card_name_keys(card: dict) -> set[str]:
    names = {normalize(card.get("name"))}
    names.update(normalize(face.get("name")) for face in card.get("card_faces") or []
                  if face.get("name"))
    return {name for name in names if name}


def analyze_primary(primary_code: str, release_date: str, reconciliation: dict,
                    sets_root: Path, fetcher=fetch_json, sleeper=time.sleep) -> dict:
    primary_code = primary_code.upper()
    rows = reconciliation.get("records") or []
    gap_rows = [row for row in rows if row.get("status") in {"unmatched", "ambiguous"}]
    unmatched_names = sorted({row.get("cardName", "") for row in gap_rows if row.get("cardName")})
    base_date = date.fromisoformat(release_date)
    if not unmatched_names:
        return {
            "status": "no_gaps", "primarySetCode": primary_code,
            "reconciliationGeneratedAt": reconciliation.get("generatedAt"),
            "unmatchedCount": 0, "ambiguousCount": reconciliation.get("summary", {}).get("ambiguousCount", 0),
            "candidateSetCodes": [], "coveredCandidateSetCodes": [], "lookupBatchCount": 0,
            "note": "No unmatched or ambiguous 17Lands card names remain in the reconciliation report.",
        }

    # Confirmed Oracle identities outrank another same-release printing.
    # Such printings are already covered and must not become new set suggestions.
    environment_path = sets_root.parent / "draft-environments" / primary_code.lower() / "current.json"
    confirmed_oracle_ids = set()
    confirmed_oracle_codes = defaultdict(set)
    confirmed_codes = set()
    if environment_path.is_file():
        environment = read_json(environment_path)
        if (environment.get("artifactType") == "urzas-oculus-draft-environment"
                and str(environment.get("primarySetCode", "")).upper() == primary_code):
            for companion in environment.get("sets", []):
                companion_code = str(companion.get("code", "")).upper()
                if companion_code == primary_code:
                    continue
                confirmed_codes.add(companion_code)
                membership = (environment.get("cardMembership") or {}).get(companion_code) or {}
                for oracle_id in membership.get("includedOracleIDs") or []:
                    confirmed_oracle_ids.add(oracle_id)
                    confirmed_oracle_codes[oracle_id].add(companion_code)

    matches = defaultdict(lambda: defaultdict(set))
    display_names = {normalize(name): name for name in unmatched_names}
    set_names = {}
    set_dates = {}
    lookup_batches = 0
    try:
        for offset in range(0, len(unmatched_names), BATCH_SIZE):
            batch = unmatched_names[offset:offset + BATCH_SIZE]
            cards = search_printings(batch, fetcher=fetcher, sleeper=sleeper)
            lookup_batches += 1
            requested = {normalize(name) for name in batch}
            for card in cards:
                code = str(card.get("set") or "").upper()
                released = card.get("released_at")
                if not code or code == primary_code or not released:
                    continue
                try:
                    days = abs((date.fromisoformat(released) - base_date).days)
                except ValueError:
                    continue
                if days > RELEASE_WINDOW_DAYS:
                    continue
                card_names = card_name_keys(card) & requested
                for name in card_names:
                    matches[code][display_names.get(name, name)].add(card.get("oracle_id") or "")
                    set_names[code] = card.get("set_name") or code
                    set_dates[code] = released
            if offset + BATCH_SIZE < len(unmatched_names):
                sleeper(0.12)
    except Exception as error:
        return {
            "status": "lookup_failed", "primarySetCode": primary_code,
            "reconciliationGeneratedAt": reconciliation.get("generatedAt"),
            "unmatchedCount": sum(row.get("status") == "unmatched" for row in gap_rows),
            "ambiguousCount": sum(row.get("status") == "ambiguous" for row in gap_rows),
            "candidateSetCodes": [], "lookupBatchCount": lookup_batches,
            "errorType": type(error).__name__, "error": str(error)[:300],
            "note": "Scryfall lookup failed; candidate membership is unknown, not absent.",
        }

    candidates = []
    covered_candidates = []
    for code, names in matches.items():
        # A confirmed companion is evidence, not a recommendation.
        if code in confirmed_codes:
            continue
        uncovered_names = []
        candidate_covering_codes = set()
        covered_names = []
        for name, oracle_ids in names.items():
            known_ids = {value for value in oracle_ids if value}
            if confirmed_oracle_ids and known_ids and known_ids.issubset(confirmed_oracle_ids):
                covered_names.append(name)
                for oracle_id in known_ids:
                    candidate_covering_codes.update(confirmed_oracle_codes.get(oracle_id, set()))
            else:
                uncovered_names.append(name)
        days = abs((date.fromisoformat(set_dates[code]) - base_date).days)
        manifest = sets_root / code / "manifest.json"
        common = {
            "code": code, "name": set_names[code], "releasedAt": set_dates[code],
            "daysFromPrimaryRelease": days,
            "catalogAcquired": manifest.is_file() and (sets_root / code / "scryfall" / f"{code.lower()}-cards.json").is_file(),
        }
        if covered_names:
            covered_candidates.append({
                **common, "matchingCardCount": len(covered_names),
                "matchingCardNames": sorted(covered_names),
                "coveredByConfirmedSetCodes": sorted(candidate_covering_codes),
            })
        if uncovered_names:
            candidates.append({
                **common, "matchingCardCount": len(uncovered_names),
                "matchingCardNames": sorted(uncovered_names),
                "strength": "strong" if len(uncovered_names) >= 2 and days <= STRONG_WINDOW_DAYS else "possible",
            })
    candidates.sort(key=lambda item: (
        0 if item["strength"] == "strong" else 1,
        -item["matchingCardCount"], item["daysFromPrimaryRelease"], item["code"]
    ))
    unmatched_count = sum(row.get("status") == "unmatched" for row in gap_rows)
    ambiguous_count = sum(row.get("status") == "ambiguous" for row in gap_rows)
    return {
        "status": ("candidate_codes_found" if candidates else
                   "candidates_covered_by_confirmed_environment" if covered_candidates else "unresolved_gaps"),
        "primarySetCode": primary_code,
        "reconciliationGeneratedAt": reconciliation.get("generatedAt"),
        "unmatchedCount": unmatched_count, "ambiguousCount": ambiguous_count,
        "candidateSetCodes": candidates, "coveredCandidateSetCodes": covered_candidates,
        "lookupBatchCount": lookup_batches, "releaseWindowDays": RELEASE_WINDOW_DAYS,
        "note": (
            "Additional same-release printings remain outside confirmed Oracle-identity membership. Confirm draft-environment membership before expanding."
            if candidates else
            "Same-release candidates were found, but their Oracle identities are already covered by the confirmed draft environment. No additional set expansion is indicated."
            if covered_candidates else
            "Unmatched names remain, but no exact Scryfall printing was found within the release window. "
            "This is an unresolved catalog gap, not proof that no companion sheet exists."
        ),
    }


def analyze(discovery: dict, reconciliation_root: Path, sets_root: Path,
            fetcher=fetch_json, sleeper=time.sleep) -> dict:
    by_code = {item["code"].upper(): item for item in discovery.get("sets", [])}
    results = {}
    for code_dir in sorted(reconciliation_root.iterdir()) if reconciliation_root.is_dir() else []:
        report_path = code_dir / "current.json"
        if not report_path.is_file() or code_dir.name.upper() not in by_code:
            continue
        reconciliation = read_json(report_path)
        if reconciliation.get("artifactType") != "urzas-oculus-17lands-reconciliation":
            continue
        item = by_code[code_dir.name.upper()]
        results[code_dir.name.upper()] = analyze_primary(
            code_dir.name, item["released_at"], reconciliation, sets_root,
            fetcher=fetcher, sleeper=sleeper
        )
    discovery["draft_environment_analysis"] = results
    return discovery


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--discovery", type=Path, required=True)
    parser.add_argument("--reconciliation-root", type=Path,
                        default=Path("website/static/data/reconciliation"))
    parser.add_argument("--sets-root", type=Path, default=Path("website/static/data/sets"))
    args = parser.parse_args()
    report = read_json(args.discovery)
    analyze(report, args.reconciliation_root, args.sets_root)
    args.discovery.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n",
                              encoding="utf-8")
    print(f"Analyzed draft-environment gaps for {len(report['draft_environment_analysis'])} set(s).")


if __name__ == "__main__":
    main()
