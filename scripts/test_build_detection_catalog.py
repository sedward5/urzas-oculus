import json
import tempfile
import unittest
from pathlib import Path

from scripts.build_detection_catalog import build_catalog


class BuildDetectionCatalogTests(unittest.TestCase):
    def _write_fixture(self, root: Path, cards: list[dict]) -> None:
        (root / "website/data/archetype-synergy").mkdir(parents=True, exist_ok=True)
        (root / "website/static/data/sets/ABC/scryfall").mkdir(parents=True, exist_ok=True)
        (root / "website/content/archetypes/abc").mkdir(parents=True, exist_ok=True)
        (root / "website/content/archetypes/abc/_index.md").write_text(
            'archetypes:\n  - name: "Blue Tempo"\n    colors: "U"\n  - name: "Blue Control"\n    colors: "UB"\n',
            encoding="utf-8",
        )
        (root / "website/data/global-synergy-detections.json").write_text(json.dumps({
            "schema_version": 2,
            "registry_version": "test",
            "detections": {
                "det-example": {
                    "selector": {"field": "oracle_text", "op": "contains", "value": "draw a card"},
                    "origin_examples": ["ABC/blue/draw-enabler"],
                }
            },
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
                ]}},
            ],
        }
        (root / "website/data/archetype-synergy/ABC.json").write_text(json.dumps(policy), encoding="utf-8")
        (root / "website/static/data/sets/ABC/scryfall/abc-cards.json").write_text(
            json.dumps({"cards": cards}), encoding="utf-8"
        )

    def test_catalog_counts_unique_cards_and_preserves_archetype_assignments(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            self._write_fixture(root, [
                {"name": "Card One", "oracle_text": "Draw a card.", "scryfall_uri": "https://scryfall.com/card/abc/1", "image_uris": {"normal": "https://example.com/one.jpg"}},
                {"name": "Card One", "oracle_text": "Draw a card.", "scryfall_uri": "https://scryfall.com/card/abc/1b", "image_uris": {"normal": "https://example.com/one.jpg"}},
                {"name": "Card Two", "oracle_text": "Create a token."},
            ])
            catalog = build_catalog(root)
            detector = catalog["detections"][0]
            set_entry = detector["sets"][0]
            self.assertEqual(catalog["detection_count"], 1)
            self.assertEqual(detector["name"], "Draw Enabler")
            self.assertEqual(detector["roles"], ["enabler", "support"])
            self.assertEqual(detector["set_count"], 1)
            self.assertEqual(detector["card_count"], 1)
            self.assertEqual(len(set_entry["archetypes"]), 2)
            self.assertEqual(set_entry["icon_url"], "https://svgs.scryfall.io/sets/abc.svg")
            self.assertEqual(set_entry["archetypes"][0]["colors"], "U")
            self.assertEqual(set_entry["archetypes"][0]["signals"][0]["role"], "enabler")
            self.assertEqual(set_entry["cards"][0]["name"], "Card One")
            self.assertEqual(set_entry["card_count"], 1)
            self.assertNotIn("cards", set_entry["archetypes"][0])

    def test_set_assignment_remains_visible_when_no_cards_match(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            self._write_fixture(root, [{"name": "Card Two", "oracle_text": "Create a token."}])
            catalog = build_catalog(root)
            detector = catalog["detections"][0]
            self.assertEqual(detector["set_count"], 1)
            self.assertEqual(detector["card_count"], 0)
            self.assertEqual(detector["sets"][0]["name"], "Example Set")
            self.assertEqual([a["name"] for a in detector["sets"][0]["archetypes"]], ["Blue Tempo", "Blue Control"])
            self.assertEqual(detector["sets"][0]["cards"], [])

    def test_zero_match_detection_remains_in_catalog(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            (root / "website/data/archetype-synergy").mkdir(parents=True)
            (root / "website/data/global-synergy-detections.json").write_text(json.dumps({
                "registry_version": "test",
                "detections": {"det-empty": {"selector": {"field": "type_line", "op": "contains", "value": "dragon"}, "origin_examples": []}},
            }), encoding="utf-8")
            catalog = build_catalog(root)
            self.assertEqual(catalog["detection_count"], 1)
            self.assertEqual(catalog["detections"][0]["set_count"], 0)
            self.assertEqual(catalog["detections"][0]["roles"], [])
            self.assertEqual(catalog["detections"][0]["card_count"], 0)

    def test_catalog_strips_parenthetical_reminder_text_before_matching(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            self._write_fixture(root, [{
                "name": "Clue Maker",
                "type_line": "Artifact",
                "oracle_text": 'Create a Clue token. (It\'s an artifact with "{2}, Sacrifice this token: Draw a card.")',
            }])
            # Change the selector to a phrase found only in reminder text.
            registry_path = root / "website/data/global-synergy-detections.json"
            registry = json.loads(registry_path.read_text(encoding="utf-8"))
            registry["detections"]["det-example"]["selector"] = {
                "field": "oracle_text", "op": "contains", "value": "sacrifice this token"
            }
            registry_path.write_text(json.dumps(registry), encoding="utf-8")
            catalog = build_catalog(root)
            detector = catalog["detections"][0]
            self.assertEqual(detector["card_count"], 0)
            self.assertEqual(detector["set_count"], 1)
            self.assertEqual(detector["roles"], ["enabler", "support"])
            self.assertEqual(detector["sets"][0]["cards"], [])



    def test_uses_reviewed_catalog_colors_when_page_has_no_inline_color_mapping(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            self._write_fixture(root, [{"name": "Card One", "oracle_text": "Draw a card."}])
            page = root / "website/content/archetypes/abc/_index.md"
            page.write_text('archetypes:\n  - name: "Blue Tempo"\n  - name: "Blue Control"\n', encoding="utf-8")
            catalog_dir = root / "scripts/data"
            catalog_dir.mkdir(parents=True)
            (catalog_dir / "reviewed_archetypes.json").write_text(json.dumps({
                "sets": {"ABC": {"archetypes": [
                    {"display_name": "Blue Tempo", "color_identity": "U"},
                    {"display_name": "Blue Control", "color_identity": "UB"}
                ]}}
            }), encoding="utf-8")
            result = build_catalog(root)["detections"][0]["sets"][0]["archetypes"]
            self.assertEqual([entry["colors"] for entry in result], ["U", "UB"])

    def test_role_detections_are_catalogued_globally_without_archetype_mapping(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            self._write_fixture(root, [
                {"name": "Removal Spell", "type_line": "Instant",
                 "oracle_text": "Destroy target creature."}
            ])
            registry_path = root / "website/data/global-synergy-detections.json"
            registry = json.loads(registry_path.read_text(encoding="utf-8"))
            registry["detections"]["role-removal"] = {
                "detection_type": "role.removal",
                "description": "Targeted removal",
                "selector": {"field": "oracle_text", "op": "contains",
                             "value": "destroy target creature"},
                "origin_examples": []
            }
            registry_path.write_text(json.dumps(registry), encoding="utf-8")
            catalog = build_catalog(root)
            detector = next(item for item in catalog["detections"] if item["id"] == "role-removal")
            self.assertEqual(detector["detection_type"], "role.removal")
            self.assertEqual(detector["roles"], ["removal"])
            self.assertEqual(detector["sets"][0]["archetypes"], [])
            self.assertEqual([card["name"] for card in detector["sets"][0]["cards"]], ["Removal Spell"])


    def test_role_detections_cover_acquired_sets_without_archetype_policies(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            self._write_fixture(root, [
                {"name": "Removal Spell", "type_line": "Instant",
                 "oracle_text": "Destroy target creature."}
            ])
            # This set has acquired card data but no archetype policy.
            (root / "website/data/archetype-synergy/ABC.json").unlink()
            registry_path = root / "website/data/global-synergy-detections.json"
            registry = json.loads(registry_path.read_text(encoding="utf-8"))
            registry["detections"]["role-removal"] = {
                "detection_type": "role.removal",
                "description": "Targeted removal",
                "selector": {"field": "oracle_text", "op": "contains",
                             "value": "destroy target creature"},
                "origin_examples": []
            }
            registry_path.write_text(json.dumps(registry), encoding="utf-8")

            catalog = build_catalog(root)
            detector = next(item for item in catalog["detections"] if item["id"] == "role-removal")
            self.assertEqual(detector["set_count"], 1)
            self.assertEqual(detector["sets"][0]["name"], "ABC")
            self.assertEqual(detector["sets"][0]["archetypes"], [])
            self.assertEqual(detector["sets"][0]["card_count"], 1)
            self.assertEqual([card["name"] for card in detector["sets"][0]["cards"]], ["Removal Spell"])


if __name__ == "__main__":
    unittest.main()
