import json
import tempfile
import unittest
from pathlib import Path

from scripts.build_detection_catalog import build_catalog


class BuildDetectionCatalogTests(unittest.TestCase):
    def test_catalog_counts_unique_cards_and_preserves_archetype_assignments(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            (root / "website/data/archetype-synergy").mkdir(parents=True)
            (root / "website/data").mkdir(exist_ok=True)
            (root / "website/static/data/sets/ABC/scryfall").mkdir(parents=True)
            page = root / "website/content/archetypes/abc/_index.md"
            page.parent.mkdir(parents=True)
            page.write_text('archetypes:\n  - name: "Blue Tempo"\n    colors: "U"\n  - name: "Blue Control"\n    colors: "UB"\n', encoding="utf-8")
            (root / "website/data/global-synergy-detections.json").write_text(json.dumps({
                "registry_version": "test",
                "detections": {
                    "det-example": {
                        "selector": {"field": "oracle_text", "op": "contains", "value": "draw a card"},
                        "origin_examples": ["ABC/blue/draw-enabler"]
                    }
                }
            }), encoding="utf-8")
            policy = {
                "set_code": "ABC",
                "set_name": "Example Set",
                "archetypes": [
                    {"name": "Blue Tempo", "scoring_policy": {"signals": [
                        {"id": "draw-enabler", "detection_ref": "det-example", "role": "enabler", "points": 2, "rationale": "Supports card flow."}
                    ]}},
                    {"name": "Blue Control", "scoring_policy": {"signals": [
                        {"id": "draw-support", "detection_ref": "det-example", "role": "support", "points": 1, "rationale": "Provides selection."}
                    ]}}
                ]
            }
            (root / "website/data/archetype-synergy/ABC.json").write_text(json.dumps(policy), encoding="utf-8")
            cards = [
                {"name": "Card One", "oracle_text": "Draw a card.", "scryfall_uri": "https://scryfall.com/card/abc/1", "image_uris": {"normal": "https://example.com/one.jpg"}},
                {"name": "Card One", "oracle_text": "Draw a card.", "scryfall_uri": "https://scryfall.com/card/abc/1b", "image_uris": {"normal": "https://example.com/one.jpg"}},
                {"name": "Card Two", "oracle_text": "Create a token."}
            ]
            (root / "website/static/data/sets/ABC/scryfall/abc-cards.json").write_text(json.dumps({"cards": cards}), encoding="utf-8")

            catalog = build_catalog(root)
            detector = catalog["detections"][0]
            self.assertEqual(catalog["detection_count"], 1)
            self.assertEqual(detector["name"], "Draw Enabler")
            self.assertEqual(detector["roles"], ["enabler", "support"])
            self.assertEqual(detector["set_count"], 1)
            self.assertEqual(detector["card_count"], 1)
            self.assertEqual(len(detector["sets"][0]["archetypes"]), 2)
            self.assertEqual(detector["sets"][0]["icon_url"], "https://svgs.scryfall.io/sets/abc.svg")
            self.assertEqual(detector["sets"][0]["archetypes"][0]["colors"], "U")
            self.assertEqual(detector["sets"][0]["archetypes"][0]["signals"][0]["selector"]["value"], "draw a card")
            self.assertEqual(detector["sets"][0]["cards"][0]["name"], "Card One")
            self.assertEqual(detector["sets"][0]["card_count"], 1)
            self.assertNotIn("cards", detector["sets"][0]["archetypes"][0])

    def test_zero_match_detection_remains_in_catalog(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            (root / "website/data/archetype-synergy").mkdir(parents=True)
            (root / "website/data").mkdir(exist_ok=True)
            (root / "website/data/global-synergy-detections.json").write_text(json.dumps({
                "registry_version": "test",
                "detections": {"det-empty": {"selector": {"field": "type_line", "op": "contains", "value": "dragon"}, "origin_examples": []}}
            }), encoding="utf-8")
            catalog = build_catalog(root)
            self.assertEqual(catalog["detection_count"], 1)
            self.assertEqual(catalog["detections"][0]["set_count"], 0)
            self.assertEqual(catalog["detections"][0]["roles"], [])
            self.assertEqual(catalog["detections"][0]["card_count"], 0)

    def test_catalog_strips_parenthetical_reminder_text_before_matching(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            (root / "website/data/archetype-synergy").mkdir(parents=True)
            (root / "website/data").mkdir(exist_ok=True)
            (root / "website/static/data/sets/ABC/scryfall").mkdir(parents=True)
            (root / "website/content/archetypes/abc").mkdir(parents=True)
            (root / "website/content/archetypes/abc/_index.md").write_text(
                'archetypes:\n  - name: "Blue Tempo"\n    colors: "U"\n', encoding="utf-8"
            )
            (root / "website/data/global-synergy-detections.json").write_text(json.dumps({
                "registry_version": "test",
                "detections": {"det-reminder": {
                    "selector": {"field": "oracle_text", "op": "contains", "value": "sacrifice this token"},
                    "origin_examples": ["ABC/blue/reminder-only"]
                }}
            }), encoding="utf-8")
            (root / "website/data/archetype-synergy/ABC.json").write_text(json.dumps({
                "set_code": "ABC", "set_name": "Example Set", "archetypes": [{
                    "name": "Blue Tempo", "scoring_policy": {"signals": [{
                        "id": "reminder-only", "detection_ref": "det-reminder",
                        "role": "support", "points": 1, "rationale": "Test reminder normalization."
                    }]}
                }]
            }), encoding="utf-8")
            (root / "website/static/data/sets/ABC/scryfall/abc-cards.json").write_text(json.dumps({
                "cards": [{
                    "name": "Clue Maker", "type_line": "Artifact",
                    "oracle_text": 'Create a Clue token. (It\'s an artifact with "{2}, Sacrifice this token: Draw a card.")'
                }]
            }), encoding="utf-8")
            catalog = build_catalog(root)
            detector = catalog["detections"][0]
            self.assertEqual(detector["card_count"], 0)
            self.assertEqual(detector["set_count"], 0)
            self.assertEqual(detector["roles"], ["support"])


if __name__ == "__main__":
    unittest.main()
