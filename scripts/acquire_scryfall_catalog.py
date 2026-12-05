#!/usr/bin/env python3
"""Acquire only a Scryfall set catalog; deliberately makes no 17Lands requests."""
from __future__ import annotations
import argparse, hashlib, json, re, time
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import quote
from urllib.request import Request, urlopen

CARDS_API = "https://api.scryfall.com/cards/search"
USER_AGENT = "UrzasOculus/1.0 (draft-environment catalog acquisition)"

def fetch_json(url: str) -> dict:
    request = Request(url, headers={"User-Agent": USER_AGENT, "Accept": "application/json"})
    with urlopen(request, timeout=60) as response:
        if response.status != 200:
            raise RuntimeError(f"Scryfall returned HTTP {response.status} for {url}")
        return json.loads(response.read().decode("utf-8"))

def acquire(set_code: str, sets_root: Path) -> dict:
    code = set_code.strip().upper()
    if not re.fullmatch(r"[A-Z0-9]{2,8}", code):
        raise ValueError(f"Invalid Scryfall set code: {set_code!r}")
    destination = sets_root / code
    manifest_path = destination / "manifest.json"
    if manifest_path.exists():
        raise FileExistsError(f"{manifest_path} already exists; this helper never overwrites an acquired catalog.")
    url = f"{CARDS_API}?q={quote(f'set:{code} lang:en')}&unique=cards&order=set"
    cards = []
    while url:
        page = fetch_json(url)
        cards.extend(page.get("data", []))
        url = page.get("next_page")
        if url: time.sleep(0.1)
    if not cards:
        raise RuntimeError(f"Scryfall returned no English cards for {code}")
    wrong = sorted({str(card.get("set", "")).upper() for card in cards if str(card.get("set", "")).upper() != code})
    if wrong: raise RuntimeError(f"Scryfall returned cards outside {code}: {wrong}")
    ids = [card.get("id") for card in cards]
    if any(not value for value in ids) or len(ids) != len(set(ids)):
        raise RuntimeError(f"Scryfall returned missing or duplicate printing IDs for {code}")
    now = datetime.now(timezone.utc).isoformat()
    card_path = destination / "scryfall" / f"{code.lower()}-cards.json"
    card_path.parent.mkdir(parents=True, exist_ok=True)
    payload = {"set_code": code, "retrieved_at": now, "source": CARDS_API, "cards": cards}
    encoded = (json.dumps(payload, indent=2, ensure_ascii=False) + "\n").encode("utf-8")
    card_path.write_bytes(encoded)
    manifest = {
        "schema_version": 1, "set_code": code, "event_type": "DraftEnvironmentSupplement",
        "generated_at": now, "set_name": cards[0].get("set_name") or code,
        "files": [{"path": f"scryfall/{card_path.name}", "bytes": len(encoded),
                   "sha256": hashlib.sha256(encoded).hexdigest(), "records": len(cards)}],
        "status": {"scryfall": "acquired", "17lands": "not_requested_environment_supplement",
                   "wizards": "not_requested"},
        "acquisition_scope": "scryfall_only_draft_environment_supplement",
    }
    manifest_path.write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"Acquired {code}: {len(cards)} cards; no 17Lands request made.")
    return manifest

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--set-code", required=True)
    parser.add_argument("--sets-root", type=Path, default=Path("website/static/data/sets"))
    args = parser.parse_args()
    acquire(args.set_code, args.sets_root)

if __name__ == "__main__": main()
