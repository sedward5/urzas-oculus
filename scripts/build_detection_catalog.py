#!/usr/bin/env python3
"""Build the public, set-by-set catalog of cards matched by global detections."""
from __future__ import annotations

import argparse
import json
import re
from pathlib import Path

try:
    from scripts.archetype_synergy_policy import load_detection_registry, selector_matches
except ModuleNotFoundError:  # Direct script execution from the repository root.
    from archetype_synergy_policy import load_detection_registry, selector_matches

ROOT = Path(__file__).resolve().parents[1]
WEBSITE = ROOT / "website"
DEFAULT_OUTPUT = WEBSITE / "data" / "detection-catalog.json"


def _load_cards(path: Path) -> list[dict]:
    payload = json.loads(path.read_text(encoding="utf-8"))
    return payload if isinstance(payload, list) else payload.get("cards", [])


def _normalized_oracle_text(card: dict) -> str:
    """Match the scoring engine: selectors must not see parenthetical reminder text."""
    faces = card.get("card_faces") or card.get("cardFaces") or []
    texts = [card.get("oracle_text") or card.get("oracleText") or ""]
    texts.extend(face.get("oracle_text") or face.get("oracleText") or "" for face in faces)
    normalized = []
    for value in texts:
        previous = None
        cleaned = str(value)
        while previous != cleaned:
            previous = cleaned
            cleaned = re.sub(r"\([^()]*\)", " ", cleaned)
        normalized.append(re.sub(r"[ \t]+", " ", cleaned))
    return "\n".join(text for text in normalized if text)


def _card_image(card: dict) -> str:
    images = card.get("image_uris") or {}
    if images.get("normal"):
        return images["normal"]
    for face in card.get("card_faces") or []:
        face_images = face.get("image_uris") or {}
        if face_images.get("normal"):
            return face_images["normal"]
    return ""


def _load_archetype_colors(root: Path, set_code: str) -> dict[str, str]:
    """Read colors from page front matter, falling back to the reviewed archetype catalog."""
    page = root / "website/content/archetypes" / set_code.lower() / "_index.md"
    colors: dict[str, str] = {}
    if page.is_file():
        current_name = ""
        for line in page.read_text(encoding="utf-8").splitlines():
            name_match = re.match(r"""^\s*-\s+name:\s*["\']?(.*?)["\']?\s*$""", line)
            if name_match:
                current_name = name_match.group(1).strip().strip("\"\'")
                continue
            color_match = re.match(r"""^\s+colors:\s*["\']?([WUBRG]*)["\']?\s*$""", line)
            if current_name and color_match:
                colors[current_name] = color_match.group(1)
                current_name = ""
    catalog = root / "scripts/data/reviewed_archetypes.json"
    if catalog.is_file():
        payload = json.loads(catalog.read_text(encoding="utf-8"))
        set_entry = (payload.get("sets") or {}).get(set_code.upper(), {})
        for archetype in set_entry.get("archetypes", []):
            name = archetype.get("display_name")
            identity = archetype.get("color_identity")
            if name and identity:
                colors.setdefault(name, identity)
    return colors


def _display_name(detector_id: str, examples: list[str], signal_names: dict[str, str]) -> str:
    for example in examples:
        signal_id = example.rsplit("/", 1)[-1]
        if signal_id in signal_names:
            return signal_names[signal_id]
    return re.sub(r"\s+", " ", detector_id.removeprefix("det-").replace("-", " ")).title()


def build_catalog(root: Path = ROOT) -> dict:
    registry = load_detection_registry(root / "website/data/global-synergy-detections.json")
    policies_dir = root / "website/data/archetype-synergy"
    detections = registry.get("detections", {})
    aggregate: dict[str, dict] = {}
    for detector_id, detector in detections.items():
        examples = detector.get("origin_examples", [])
        aggregate[detector_id] = {
            "id": detector_id,
            "name": "",
            "selector": detector.get("selector", {}),
            "detection_type": detector.get("detection_type", "synergy"),
            "description": detector.get("description", ""),
            "origin_examples": examples,
            "set_count": 0,
            "card_count": 0,
            "sets": [],
            "_signal_names": {},
            "_roles": set(),
        }

    # Role detections are global card rules, so evaluate them for every acquired
    # Scryfall set catalog, even when that set has no reviewed archetype policy yet.
    cards_root = root / "website/static/data/sets"
    for cards_path in sorted(cards_root.glob("*/scryfall/*-cards.json")):
        set_code = cards_path.parent.parent.name.upper()
        policy_path = policies_dir / f"{set_code}.json"
        policy = json.loads(policy_path.read_text(encoding="utf-8")) if policy_path.is_file() else {}
        cards = _load_cards(cards_path)
        set_name = policy.get("set_name") or set_code
        archetype_colors = _load_archetype_colors(root, set_code)

        for archetype in policy.get("archetypes", []):
            scoring = archetype.get("scoring_policy") or {}
            for signal in scoring.get("signals", []):
                detector_id = signal.get("detection_ref")
                if detector_id not in aggregate:
                    continue
                aggregate[detector_id]["_signal_names"][signal.get("id", "")] = signal.get("id", "").replace("-", " ").title()
                aggregate[detector_id]["_roles"].add(signal.get("role", "support"))

        for detector_id, entry in aggregate.items():
            mapped_archetypes = []
            for archetype in policy.get("archetypes", []):
                scoring = archetype.get("scoring_policy") or {}
                signals = [
                    signal for signal in scoring.get("signals", [])
                    if signal.get("detection_ref") == detector_id
                ]
                if not signals:
                    continue
                mapped_archetypes.append({
                    "name": archetype.get("name") or archetype.get("archetype_id") or "Unknown archetype",
                    "colors": archetype_colors.get(archetype.get("name", ""), ""),
                    "signals": [
                        {
                            "name": signal.get("id", ""),
                            "role": signal.get("role", "support"),
                            "points": signal.get("points", 0),
                            "rationale": signal.get("rationale", ""),
                        }
                        for signal in signals
                    ],
                })
            if mapped_archetypes or entry["detection_type"].startswith("role."):
                matching_cards = []
                selector = entry["selector"]
                for card in cards:
                    if selector_matches(selector, card, _normalized_oracle_text(card)):
                        matching_cards.append({
                            "name": card.get("name") or "Unknown card",
                            "image": _card_image(card),
                            "url": card.get("scryfall_uri") or "",
                        })
                # Card identity is the card name within a set; this avoids duplicate printings.
                unique_cards = {item["name"]: item for item in matching_cards}
                entry["sets"].append({
                    "code": set_code,
                    "name": set_name,
                    "icon_url": f"https://svgs.scryfall.io/sets/{set_code.lower()}.svg",
                    "card_count": len(unique_cards),
                    "archetypes": mapped_archetypes,
                    "cards": sorted(unique_cards.values(), key=lambda item: item["name"].casefold()),
                })

    for entry in aggregate.values():
        entry["sets"].sort(key=lambda item: item["code"])
        entry["set_count"] = len(entry["sets"])
        entry["card_count"] = sum(item["card_count"] for item in entry["sets"])
        entry["name"] = _display_name(entry["id"], entry["origin_examples"], entry["_signal_names"])
        entry["roles"] = sorted(entry["_roles"])
        if entry["detection_type"].startswith("role."):
            role_name = entry["detection_type"].split(".", 1)[1]
            if role_name not in entry["roles"]:
                entry["roles"].append(role_name)
            entry["roles"].sort()
        entry.pop("_roles", None)
        entry.pop("_signal_names", None)

    return {
        "schema_version": 2,
        "registry_version": registry.get("registry_version", "unknown"),
        "detection_count": len(aggregate),
        "detections": sorted(aggregate.values(), key=lambda item: item["name"].casefold()),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    args = parser.parse_args()
    catalog = build_catalog()
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(catalog, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(
        f"Wrote {catalog['detection_count']} detections to {args.output}; "
        f"{sum(item['card_count'] for item in catalog['detections'])} set-card matches."
    )


if __name__ == "__main__":
    main()
