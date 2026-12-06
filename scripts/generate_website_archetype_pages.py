#!/usr/bin/env python3
"""Generate Hugo set pages from the human-reviewed archetype catalog."""
from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CATALOG = ROOT / "scripts" / "data" / "reviewed_archetypes.json"
DEST = ROOT / "website" / "content" / "archetypes"
CARDS_DEST = ROOT / "website" / "content" / "cards"


def generate_deck_scan_pages(cards_directory: Path = CARDS_DEST) -> int:
    """Create a browser-only Deck Scan page beside every Card Explorer route."""
    generated = 0
    if not cards_directory.is_dir():
        return generated
    for card_page in sorted(cards_directory.glob("*.md")):
        source = card_page.read_text(encoding="utf-8")
        if not source.startswith("---\n"):
            continue
        frontmatter = source.split("---", 2)[1]
        fields = {}
        for line in frontmatter.splitlines():
            if ":" not in line:
                continue
            key, value = line.split(":", 1)
            fields[key.strip()] = value.strip().strip('"').strip("'")
        code = fields.get("set_code")
        title = fields.get("title")
        cards_path = fields.get("cards_data_path")
        if not code or not title or not cards_path:
            continue
        slug = code.lower()
        set_name = title.removesuffix(" Card Explorer")
        description = f"Paste an MTG Arena deck export to see available {set_name} draft metrics for every card."
        content = (
            "---\n"
            f"title: {json.dumps(set_name + ' Deck Scan', ensure_ascii=False)}\n"
            f"description: {json.dumps(description, ensure_ascii=False)}\n"
            f"set_code: {json.dumps(code.upper())}\n"
            f"set_name: {json.dumps(set_name, ensure_ascii=False)}\n"
            'layout: "deck-scan"\n'
            f"cards_data_path: {json.dumps(cards_path)}\n"
            f"card_explorer_url: {json.dumps(f'/cards/{slug}/')}\n"
            "---\n"
        )
        deck_page = cards_directory / slug / "deck-scan.md"
        deck_page.parent.mkdir(parents=True, exist_ok=True)
        deck_page.write_text(content, encoding="utf-8")
        generated += 1
    return generated

def generate(catalog_path: Path = CATALOG, destination: Path = DEST,
             cards_directory: Path = CARDS_DEST) -> int:
    """Generate reviewed pages and their matching static Deck Scan routes."""
    catalog = json.loads(catalog_path.read_text(encoding="utf-8"))
    sets = catalog.get("sets", {})
    destination.mkdir(parents=True, exist_ok=True)

    for code, record in sets.items():
        slug = code.lower()
        title = record.get("set_name", code)
        release_date = record.get("release_date")
        if not release_date:
            raise ValueError(f"{code} is missing its authoritative release_date")
        count = len(record.get("archetypes", []))
        description = (
            f"Human-reviewed Limited archetypes and card relationships for {title}. "
            f"Includes {count} reviewed archetype entries."
        )
        directory = destination / slug
        directory.mkdir(parents=True, exist_ok=True)
        content = (
            "---\n"
            f'title: "{title.replace(chr(34), chr(39))}"\n'
            f'description: "{description.replace(chr(34), chr(39))}"\n'
            f'set_code: "{code}"\n'
            f'release_date: "{release_date}"\n'
            'content_status: "reviewed"\n'
            'layout: "archetype-set"\n'
            "---\n"
        )
        (directory / "_index.md").write_text(content, encoding="utf-8")

    deck_scan_count = generate_deck_scan_pages(cards_directory)
    print(f"Generated {len(sets)} reviewed set pages and {deck_scan_count} Deck Scan routes; preserved other authored pages.")
    return len(sets)


def main() -> None:
    generate()


if __name__ == "__main__":
    main()
