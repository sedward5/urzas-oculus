import json
import tempfile
import unittest
from pathlib import Path

from scripts.build_card_detail_index import build_indexes
from scripts.archetype_synergy_policy import ENGINE


class CardDetailIndexTests(unittest.TestCase):
    def test_builds_card_details_grades_and_detection_score_attribution(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            cards_dir = root / "website/static/data/sets/ABC/scryfall"
            cards_dir.mkdir(parents=True)
            (cards_dir / "abc-cards.json").write_text(json.dumps({"cards": [
                {"id": "card-1", "name": "Example Card", "set": "abc", "set_name": "Example Set",
                 "oracle_text": "Add one mana of any color. Create a token. As an additional cost to cast this spell, sacrifice a creature.",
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
                        "roles": ["ramp"],
                        "modelVersion": "predictive-rules-0.2.0",
                        "detectionMatches": [
                            {"detectionID": "role-fixing-any-color", "detectionType": "role.fixing", "description": "Fixing any color"},
                            {"detectionID": "downside-additional-cost-sacrifice", "detectionType": "downside", "description": "Additional sacrifice cost"},
                            {"detectionID": "det-token-enabler", "detectionType": "synergy", "description": "Token enabler"}
                        ]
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
                    },
                    "det-token-enabler": {
                        "name": "Token Enabler", "detection_type": "synergy",
                        "selector": {"field": "oracle_text", "op": "contains", "value": "create a token"}
                    }
                }
            }), encoding="utf-8")
            policy_dir = data_dir / "archetype-synergy"
            policy_dir.mkdir()
            (policy_dir / "ABC.json").write_text(json.dumps({
                "schema_version": 2, "policy_bundle_version": "1.0.0", "set_code": "ABC",
                "policy_contract": {
                    "engine": ENGINE, "engine_version": "1.0.0",
                    "text_normalization": {"strip_parenthetical_reminder_text": True},
                    "watermark_policy": {"scoring_effect": 0}
                },
                "validation_audit": {"source_file": "fixture.json", "card_count": 2,
                    "archetypes": {"abc-token": {"token-enabler": {"matched_card_count": 1}}}},
                "archetypes": [{
                    "name": "Token Makers", "archetype_id": "abc-token",
                    "policy_assessment": {"coverage_status": "enabler_only"},
                    "scoring_policy": {
                        "engine": ENGINE,
                        "role_caps": {"enabler": 2, "payoff": 2, "bridge": 1, "support": 1},
                        "score_bands": [
                            {"min_points": 0, "max_points": 0, "score": 1},
                            {"min_points": 1, "max_points": 1, "score": 2},
                            {"min_points": 2, "max_points": 99, "score": 3}
                        ],
                        "modal_policy": {"aggregation": "best_legal_mode_selection",
                            "selection_rules": [{"default": {"min_modes": 1, "max_modes": 1}}]},
                        "signals": [{
                            "id": "token-enabler", "detection_ref": "det-token-enabler",
                            "role": "enabler", "points": 2, "rationale": "Creates a token."
                        }],
                        "cost_annotations": []
                    }
                }]
            }), encoding="utf-8")
            outputs, lookup = build_indexes(root)
            card = outputs["ABC"]["cards"]["card-1"]
            self.assertEqual(card["image"], "https://example.test/card.jpg")
            self.assertEqual(card["grades"]["oculus"], "A+")
            self.assertEqual(card["grades"]["lands"], "A+")
            self.assertEqual(card["grades"]["oculusIndex"], 3.3)
            self.assertEqual(card["grades"]["landsIndex"], 0.57)
            self.assertNotIn("grades", card["score"])
            self.assertEqual({match["type"] for match in card["matches"]}, {"role.fixing", "downside", "synergy"})
            synergy = next(match for match in card["matches"] if match["type"] == "synergy")
            self.assertEqual(synergy["scoreBefore"], 1)
            self.assertEqual(synergy["scoreAfter"], 3)
            self.assertEqual(synergy["scoreDelta"], 2)
            self.assertEqual(synergy["archetype"], "Token Makers")
            self.assertEqual(synergy["modelImpact"], "Also contributes to synergy potential")
            role = next(match for match in card["matches"] if match["type"] == "role.fixing")
            self.assertEqual(role["category"], "predictive")
            self.assertEqual(role["impact"], "Contributes to role value")
            downside = next(match for match in card["matches"] if match["type"] == "downside")
            self.assertEqual(downside["category"], "predictive")
            self.assertEqual(downside["impact"], "Adjusts role value and context sensitivity")
            self.assertTrue(all(match["scoreDelta"] == 0 for match in card["matches"] if match["type"] != "synergy"))
            self.assertEqual(lookup["cards"]["example card"][0]["id"], "card-1")
            self.assertEqual(outputs["ABC"]["models"]["predictive"]["modelVersion"], "test-0.1")


if __name__ == "__main__":
    unittest.main()
