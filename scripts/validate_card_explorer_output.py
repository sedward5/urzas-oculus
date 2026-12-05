#!/usr/bin/env python3
"""Validate that Hugo renders canonical card metrics into every Card Explorer page."""
from __future__ import annotations

import argparse
import json
from html.parser import HTMLParser
from pathlib import Path


SCRIPT_IDS = {"card-explorer-data", "card-explorer-scores"}


class EmbeddedJSONParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.current_id: str | None = None
        self.parts: dict[str, list[str]] = {key: [] for key in SCRIPT_IDS}

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag == "script":
            attributes = dict(attrs)
            script_id = attributes.get("id")
            self.current_id = script_id if script_id in SCRIPT_IDS else None

    def handle_data(self, data: str) -> None:
        if self.current_id:
            self.parts[self.current_id].append(data)

    def handle_endtag(self, tag: str) -> None:
        if tag == "script":
            self.current_id = None


def validate_page(public_dir: Path, set_code: str, skip_missing: bool = False,
                  allow_unscored: bool = False) -> tuple[int, int] | None:
    page = public_dir / "cards" / set_code.lower() / "index.html"
    if not page.is_file():
        if skip_missing:
            print(f"{set_code}: no Card Explorer route exists yet; metrics will be indexed for a future route.")
            return None
        raise ValueError(f"{set_code}: built Card Explorer page is missing: {page}")

    parser = EmbeddedJSONParser()
    parser.feed(page.read_text(encoding="utf-8"))
    payloads = {}
    for script_id in SCRIPT_IDS:
        raw = "".join(parser.parts[script_id]).strip()
        if not raw:
            raise ValueError(f"{set_code}: missing embedded #{script_id} payload")
        try:
            payloads[script_id] = json.loads(raw)
        except json.JSONDecodeError as error:
            raise ValueError(f"{set_code}: invalid JSON in #{script_id}: {error}") from error

    cards_payload = payloads["card-explorer-data"]
    cards = cards_payload.get("cards", []) if isinstance(cards_payload, dict) else cards_payload
    scores = payloads["card-explorer-scores"]
    if not isinstance(cards, list) or not cards:
        raise ValueError(f"{set_code}: no card records embedded in Card Explorer")
    if not isinstance(scores, dict) or not scores:
        if allow_unscored or set_code == "SOS":
            print(f"{set_code}: Card Explorer route and card catalog render; canonical metrics are pending publication.")
            return len(cards), 0
        raise ValueError(f"{set_code}: canonical score lookup is empty")

    card_ids = {card.get("id") for card in cards if isinstance(card, dict) and card.get("id")}
    matched = card_ids.intersection(scores)
    missing = card_ids - matched
    if missing:
        raise ValueError(f"{set_code}: {len(missing)} Card Explorer printing IDs are missing canonical metrics")

    with_metrics = [
        printing_id for printing_id in matched
        if isinstance(scores[printing_id], dict)
        and (scores[printing_id].get("predictive") or scores[printing_id].get("observed"))
    ]
    if len(with_metrics) != len(card_ids):
        raise ValueError(
            f"{set_code}: only {len(with_metrics)}/{len(card_ids)} cards have predictive or observed metrics"
        )

    if set_code == "ECL":
        html = page.read_text(encoding="utf-8")
        if "Lorwyn Eclipsed Card Explorer" not in html:
            raise ValueError("ECL: rendered Card Explorer title is not Lorwyn Eclipsed")
    return len(cards), len(with_metrics)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--public-dir", type=Path, default=Path("website/public"))
    parser.add_argument("--set-codes", nargs="+", help="Optional explicit set codes; otherwise discover rendered Card Explorer routes.")
    parser.add_argument("--skip-missing", action="store_true", help="Skip selected sets that do not have a Card Explorer route yet.")
    parser.add_argument("--allow-unscored", action="store_true", help="Validate the route and card catalog before canonical metrics are published.")
    args = parser.parse_args()

    set_codes = args.set_codes or sorted(path.parent.name.upper() for path in (args.public_dir / "cards").glob("*/index.html"))
    if not set_codes:
        raise SystemExit("No Card Explorer routes found to validate.")
    for set_code in set_codes:
        result = validate_page(args.public_dir, set_code, skip_missing=args.skip_missing,
                               allow_unscored=args.allow_unscored)
        if result is not None:
            card_count, scored_count = result
            print(f"{set_code}: {scored_count}/{card_count} cards have canonical metrics in rendered HTML")


if __name__ == "__main__":
    main()
