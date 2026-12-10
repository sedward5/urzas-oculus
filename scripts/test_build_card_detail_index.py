import json
import tempfile
import unittest
from pathlib import Path

from scripts.build_card_detail_index import build_indexes


class CardDetailIndexTests(unittest.TestCase):
    def test_builds_lazy_card_details_with_grades_and_global_detection_matches(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            cards_dir = root / "website/static/data/sets/ABC/scryfall"
            cards_dir.mkdir(parents=True)
            (cards_dir / "abc-cards.json").write_text(json.dumps({"cards": [
                {"id": "card-1", "name": "Example Card", "set": "abc", "set_name": "Example Set",
                 "oracle_text": "Add one mana of any color. As an additional cost to cast this spell, sacrifice a creature.",
                 "image_uris": {"large": "https://example.test/card.jpg"}, "mana_cost": "{2}",
                 "type_line": "Sorcery", "rarity": "common"},
                {"id": "card-2", "name": "Other Card", "set": "abc", "oracle_text": "Draw a card."}
            ]}), encoding="utf-8")
            metrics_dir = root / "website/static/data/metrics/ABC"
            metrics_dir.mkdir(parents=True)
            (metrics_dir / "current.json").write_text(json.dumps({
                "artifactType": "urzas-oculus-card-metrics",
                "predictive": {"modelVersion": "test-0.1"},
                "observed": {"snapshotID": "snapshot-test", "scope": {"eventType": "PremierDraft"}},
                "cards": [
                    {"printingID": "card-1", "predictive": {
                        "baselinePower": {"value": 4, "confidence": "medium", "rationale": "Good body"},
                        "roleValue": {"value": 3, "confidence": "low"},
                        "synergyPotential": {"value": 2, "confidence": "low"},
                        "contextSensitivity": {"value": 4, "confidence": "medium"},
                        "roles": ["ramp"]
                    }, "observed": {"regularizedGIHWinRate": 0.57, "gamesInHandCount": 100}},
                    {"printingID": "card-2", "predictive": {
                        "baselinePower": {"value": 2}, "roleValue": {"value": 2}, "synergyPotential": {"value": 2}
                    }, "observed": {"regularizedGIHWinRate": 0.52}}
                ]
            }), encoding="utf-8")
            data_dir = root / "website/data"
            data_dir.mkdir(parents=True)
            (data_dir / "global-synergy-detections.json").write_text(json.dumps({
                "schema_version": 2,
                "detections": {
                    "role-fixing-any-color": {
                        "name": "Fixing Any Color", "detection_type": "role.fixing",
                        "selector": {"field": "oracle_text", "op": "contains", "value": "any color"}
                    },
                    "downside-additional-cost-sacrifice": {
                        "name": "Additional Cost: Sacrifice", "detection_type": "downside",
                        "selector": {"field": "oracle_text", "op": "contains", "value": "additional cost"}
                    }
                }
            }), encoding="utf-8")
            outputs, lookup = build_indexes(root)
            card = outputs["ABC"]["cards"]["card-1"]
            self.assertEqual(card["image"], "https://example.test/card.jpg")
            self.assertEqual(card["grades"]["oculus"], "A+")
            self.assertEqual(card["grades"]["lands"], "A+")
            self.assertEqual({match["type"] for match in card["matches"]}, {"role.fixing", "downside"})
            self.assertTrue(all(match["scoreDelta"] == 0 for match in card["matches"]))
            self.assertEqual(lookup["cards"]["example card"][0]["id"], "card-1")
            self.assertEqual(outputs["ABC"]["models"]["predictive"]["modelVersion"], "test-0.1")


if __name__ == "__main__":
    unittest.main()
