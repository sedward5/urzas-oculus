#!/usr/bin/env python3
"""Generate a preliminary Hugo set page from acquired, structured source evidence.

The builder is deterministic and deliberately conservative: it uses explicit
Wizards archetype headings and strategy paragraphs, and only applies color
identities from a small, reviewed set taxonomy. It never infers card roles.
"""
from __future__ import annotations

import argparse
import json
import re
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SET_TAXONOMY = {
    "SOS": {
        "Silverquill": "WB",
        "Prismari": "UR",
        "Witherbloom": "BG",
        "Lorehold": "WR",
        "Quandrix": "UG",
    }
,    "TLA": {
        "White-Blue": "WU",
        "Blue-Black": "UB",
        "Black-Red": "BR",
        "Red-Green": "RG",
        "Green-White": "GW",
        "White-Black": "WB",
        "Blue-Red": "UR",
        "Black-Green": "BG",
        "Red-White": "RW",
        "Green-Blue": "GU",
    }
}
ARCHETYPE_SECTION = re.compile(r"draft archetypes", re.IGNORECASE)
STRATEGY_INTRO = re.compile(r"(?:brief description of each draft archetype|list of each draft archetype)", re.IGNORECASE)


def yaml_quote(value: str) -> str:
    return json.dumps(str(value), ensure_ascii=False)


def release_date_for(set_code: str, root: Path) -> str:
    """Return the authoritative Scryfall release date retained in the Ops discovery catalog."""
    inventory_path = root / "website/static/data/ops/limited-sets.json"
    try:
        inventory = json.loads(inventory_path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as error:
        raise ValueError(f"Could not read set discovery dates from {inventory_path}.") from error
    entry = next((item for item in inventory.get("sets", [])
                  if item.get("code", "").upper() == set_code.upper()), None)
    released_at = entry.get("released_at") if entry else None
    try:
        return date.fromisoformat(released_at).isoformat()
    except (TypeError, ValueError) as error:
        raise ValueError(
            f"No valid Scryfall release date is recorded for {set_code} in {inventory_path}; refusing to publish a guessed page date."
        ) from error


def build(set_code: str, root: Path = ROOT) -> Path:
    code = set_code.upper()
    if not re.fullmatch(r"[A-Z0-9]{3}", code):
        raise ValueError("Set code must be exactly three uppercase letters or digits.")
    if code not in SET_TAXONOMY:
        raise ValueError(f"No reviewed color taxonomy is registered for {code}; refusing to guess colors.")
    set_root = root / "website/static/data/sets" / code
    manifest_path = set_root / "manifest.json"
    evidence_path = set_root / "wizards/guide-evidence.json"
    cards_path = set_root / "scryfall" / f"{code.lower()}-cards.json"
    for path in (manifest_path, evidence_path, cards_path):
        if not path.is_file():
            raise FileNotFoundError(f"Required acquired source file is missing: {path.relative_to(root)}")

    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    evidence = json.loads(evidence_path.read_text(encoding="utf-8"))
    cards = json.loads(cards_path.read_text(encoding="utf-8"))
    if manifest.get("set_code", "").upper() != code or evidence.get("set_code", "").upper() != code:
        raise ValueError(f"Set identity mismatch for {code}.")
    if evidence.get("review_status") not in {"source_evidence_only_not_reviewed", "reviewed"}:
        raise ValueError("Guide evidence has an unexpected review status.")
    source_url = evidence.get("source_url") or (manifest.get("wizards_guide") or {}).get("url")
    images = evidence.get("overview_images") or []
    if not source_url or not images or not images[0].get("url"):
        raise ValueError("A verified Wizards guide URL and overview image are required.")
    if not isinstance(cards.get("cards"), list) or not cards["cards"]:
        raise ValueError("Scryfall card catalog is empty or has an unsupported shape.")
    release_date = release_date_for(code, root)

    headings = evidence.get("headings") or []
    section_index = next((i for i, h in enumerate(headings)
                          if h.get("level") == "h2" and ARCHETYPE_SECTION.search(h.get("text", ""))), None)
    if section_index is None:
        raise ValueError("Could not find an explicit Wizards draft-archetypes section.")
    archetype_headings = []
    for heading in headings[section_index + 1:]:
        if heading.get("level") == "h2":
            break
        if heading.get("level") == "h3":
            name = heading.get("text", "").strip()
            if name and not name.lower().startswith(("magic rules blog", "collecting ", "idic:")):
                archetype_headings.append(name)
    colors = SET_TAXONOMY[code]
    if len(archetype_headings) != len(colors):
        raise ValueError(
            f"Expected {len(colors)} archetype headings for {code}, found {len(archetype_headings)}."
        )

    paragraphs = evidence.get("paragraphs") or []
    intro_index = next((i for i, p in enumerate(paragraphs) if STRATEGY_INTRO.search(p)), None)
    if intro_index is None:
        raise ValueError("Could not locate the official archetype strategy-description block.")
    strategy_paragraphs = paragraphs[intro_index + 1:intro_index + 1 + len(archetype_headings)]
    if len(strategy_paragraphs) != len(archetype_headings):
        raise ValueError("The guide does not contain one strategy paragraph per detected archetype.")

    archetypes = []
    for name, strategy in zip(archetype_headings, strategy_paragraphs):
        college = name.split()[0]
        identity = colors.get(college)
        if not identity:
            raise ValueError(f"No reviewed color identity is registered for archetype {name!r}.")
        archetypes.append({"name": name, "colors": identity, "strategy": strategy, "cards": []})

    title = manifest.get("set_name") or evidence.get("article_title") or code
    description = (
        f"Official Wizards draft archetypes and strategy notes for {title}. "
        "Oculus archetype and detection review statuses are tracked independently."
    )
    front = [
        "---",
        f"title: {yaml_quote(title)}",
        f"description: {yaml_quote(description)}",
        f"date: {release_date}T00:00:00Z",
        f"set_code: {yaml_quote(code)}",
        'content_status: "source_based"',
        'archetype_source: "official_wizards_guide"',
        'archetype_review_status: "needs_review"',
        'detection_review_status: "needs_review"',
        'layout: "archetype-set-preliminary"',
        f"evidence_path: {yaml_quote(f'static/data/sets/{code}/wizards/guide-evidence.json')}",
        f"scryfall_cards_path: {yaml_quote(f'static/data/sets/{code}/scryfall/{code.lower()}-cards.json')}",
        f"source_url: {yaml_quote(source_url)}",
        "archetypes:",
    ]
    for archetype in archetypes:
        front.extend([
            f"  - name: {yaml_quote(archetype['name'])}",
            f"    colors: {yaml_quote(archetype['colors'])}",
            f"    strategy: {yaml_quote(archetype['strategy'])}",
            "    cards: []",
        ])
    front.append("---")
    destination = root / "website/content/archetypes" / code.lower() / "_index.md"
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_text("\n".join(front) + "\n", encoding="utf-8")

    # Keep the Card Explorer route in lockstep with every generated set page.
    # It is a separate Hugo content page, backed by the same acquired catalog.
    card_page = root / "website/content/cards" / f"{code.lower()}.md"
    card_page.parent.mkdir(parents=True, exist_ok=True)
    card_title = f"{title} Card Explorer"
    card_description = f"Search and filter the {title} Limited card pool."
    card_front = [
        "---",
        f"title: {yaml_quote(card_title)}",
        f"description: {yaml_quote(card_description)}",
        f"date: {release_date}T00:00:00Z",
        f"set_code: {yaml_quote(code)}",
        'layout: "set"',
        f"cards_data_path: {yaml_quote(f'static/data/sets/{code}/scryfall/{code.lower()}-cards.json')}",
        f"archetype_url: {yaml_quote(f'/archetypes/{code.lower()}/')}",
        "---",
    ]
    card_page.write_text("\n".join(card_front) + "\n", encoding="utf-8")

    print(f"Generated preliminary {code} set page: {destination.relative_to(root)}")
    print(f"Generated {code} Card Explorer route: {card_page.relative_to(root)}")
    print(f"Archetypes: {len(archetypes)}; card relationships inferred: 0")
    return destination


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--set-code", required=True)
    args = parser.parse_args()
    build(args.set_code)


if __name__ == "__main__":
    main()
