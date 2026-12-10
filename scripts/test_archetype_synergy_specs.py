#!/usr/bin/env python3
"""Validate the set-specific archetype synergy policy artifacts."""
import json
import unittest
from scripts.archetype_synergy_policy import validate_policy
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SPECS = ROOT / "website" / "data" / "archetype-synergy"
EXPECTED_COUNTS = {"HOB": 5, "ECL": 5, "TDM": 10, "TRK": 10, "SOS": 5, "TLA": 10}
REQUIRED_ENTRY_FIELDS = {
    "name", "strategy_basis", "positive_enablers", "positive_payoffs",
    "interaction", "downside_and_constraints", "modality_rule", "archetype_id", "scoring_policy", "watermark_audit",
}


class ArchetypeSynergySpecTests(unittest.TestCase):
    def test_every_currently_acquired_archetype_set_has_a_complete_policy(self):
        registry = json.loads((ROOT / "website/data/global-synergy-detections.json").read_text(encoding="utf-8"))
        self.assertGreater(len(registry["detections"]), 0)
        for code, expected_count in EXPECTED_COUNTS.items():
            with self.subTest(set_code=code):
                path = SPECS / f"{code}.json"
                self.assertTrue(path.is_file(), f"Missing {path.relative_to(ROOT)}")
                spec = json.loads(path.read_text(encoding="utf-8"))
                self.assertEqual(spec.get("schema_version"), 2)
                self.assertEqual(spec.get("policy_bundle_version"), "1.0.0")
                self.assertEqual(spec["policy_contract"]["engine_version"], "1.2.0")
                self.assertEqual(validate_policy(spec), [])
                self.assertEqual(spec["policy_contract"]["watermark_policy"]["scoring_effect"], 0)
                self.assertEqual(spec.get("set_code"), code)
                self.assertTrue(spec.get("source_url"))
                self.assertIn(spec.get("review_status"), {"needs_review", "reviewed"})
                contract = spec.get("evaluation_contract") or {}
                for field in ("purpose", "positive_credit", "downside", "modality", "evidence", "missing_data", "scope"):
                    self.assertTrue(contract.get(field), f"{code} missing evaluation_contract.{field}")
                entries = spec.get("archetypes")
                self.assertIsInstance(entries, list)
                self.assertEqual(len(entries), expected_count)
                names = [entry.get("name") for entry in entries]
                self.assertTrue(all(names))
                self.assertEqual(len(names), len(set(names)), "Archetype names must be unique")
                for entry in entries:
                    self.assertTrue(REQUIRED_ENTRY_FIELDS.issubset(entry), f"{code}/{entry.get('name')} is incomplete")
                    for field in REQUIRED_ENTRY_FIELDS:
                        self.assertTrue(entry[field], f"{code}/{entry.get('name')} has empty {field}")
                    policy = entry["scoring_policy"]
                    self.assertEqual(policy["engine"], spec["policy_contract"]["engine"])
                    self.assertTrue(policy["signals"])
                    self.assertEqual(policy["modal_policy"]["aggregation"], "best_legal_mode_selection")
                    self.assertTrue(any("default" in rule for rule in policy["modal_policy"]["selection_rules"]))
                    self.assertTrue(any(rule.get("header_contains") == "choose two"
                                        and rule.get("min_modes") == 2 and rule.get("max_modes") == 2
                                        for rule in policy["modal_policy"]["selection_rules"]))
                    signal_ids = [signal["id"] for signal in policy["signals"]]
                    self.assertTrue(all(signal.get("detection_ref") in registry["detections"] for signal in policy["signals"]))
                    self.assertTrue(all("selector" not in signal for signal in policy["signals"]))
                    self.assertEqual(len(signal_ids), len(set(signal_ids)))
                    self.assertIn(entry["policy_assessment"]["coverage_status"],
                                  {"enabler_only", "support_only", "payoff_only", "enabler_and_payoff"})
                    audit = spec["validation_audit"]["archetypes"][entry["archetype_id"]]
                    self.assertEqual(set(audit), set(signal_ids))
                    self.assertTrue(all(audit[sid]["matched_card_count"] >= 0 for sid in signal_ids),
                                    f"{code}/{entry['name']} contains a selector with no acquired-card matches")



    def test_set_pages_expose_selector_first_archetype_review(self):
        review = (ROOT / "website/layouts/partials/archetype-synergy-review.html").read_text(encoding="utf-8")
        selector = (ROOT / "website/layouts/partials/archetype-synergy-selector.html").read_text(encoding="utf-8")
        set_page = (ROOT / "website/layouts/archetypes/archetype-set-preliminary.html").read_text(encoding="utf-8")
        card_partial = (ROOT / "website/layouts/partials/archetype-card.html").read_text(encoding="utf-8")
        for phrase in ("$signal.role", "$signal.detection_ref", "matched_card_count", "sample_card_names",
                       "Review synergy selectors", "policy_id", "policy_version"):
            self.assertIn(phrase, review)
        self.assertIn("ALL of these conditions (AND)", selector)
        self.assertIn("ANY of these conditions (OR)", selector)
        self.assertIn("archetype-synergy-review.html", set_page)
        self.assertIn("archetype-synergy-review.html", card_partial)
        self.assertNotIn("How the formula produces a score", review)
        self.assertNotIn("cost_annotations", review)
        self.assertNotIn("watermark_audit", review)

    def test_reviewed_archetype_catalog_references_the_executable_policy(self):
        catalog = json.loads((ROOT / "scripts/data/reviewed_archetypes.json").read_text(encoding="utf-8"))
        app_catalog = json.loads((ROOT / "Sources/UrzasOculusApp/Resources/reviewed_archetypes.json").read_text(encoding="utf-8"))
        self.assertEqual(catalog["schema_version"], 3)
        self.assertEqual(app_catalog["schema_version"], 3)
        for code, set_data in catalog["sets"].items():
            spec = json.loads((SPECS / f"{code}.json").read_text(encoding="utf-8"))
            by_id = {entry["archetype_id"]: entry for entry in spec["archetypes"]}
            for archetype in set_data["archetypes"]:
                self.assertIn(archetype["id"], by_id)
                self.assertEqual(archetype["synergy_policy_status"], spec["review_status"])
                self.assertEqual(archetype["synergy_policy_ref"],
                                 f"website/data/archetype-synergy/{code}.json#{archetype['id']}")

    def test_trk_review_uses_actual_set_interactions_and_removes_dead_legs(self):
        spec = json.loads((SPECS / "TRK.json").read_text(encoding="utf-8"))
        by_name = {entry["name"]: entry for entry in spec["archetypes"]}
        spacecraft = by_name["Spacecraft and Artificers"]["scoring_policy"]["signals"]
        self.assertIn("charge-counter-enabler", {signal["id"] for signal in spacecraft})
        self.assertNotIn("station-payoff", {signal["id"] for signal in spacecraft})
        dilemma = by_name["Dilemma Control"]["scoring_policy"]["signals"]
        self.assertIn("modal-choice-enabler", {signal["id"] for signal in dilemma})
        self.assertNotIn("modal-answer-support", {signal["id"] for signal in dilemma})
        borg = by_name["Borg Artifact Creatures"]["scoring_policy"]["signals"]
        self.assertIn("artifact-creature-token-enabler", {signal["id"] for signal in borg})
        self.assertNotIn("artifact-token-enabler", {signal["id"] for signal in borg})
        scientists = by_name["Scientists and Noncreatures"]["scoring_policy"]["signals"]
        self.assertIn("noncreature-spell-payoff", {signal["id"] for signal in scientists})
        self.assertNotIn("scientist-payoff", {signal["id"] for signal in scientists})
        graveyard = by_name["Archaeology Graveyard"]["scoring_policy"]["signals"]
        self.assertIn("leaves-graveyard-payoff", {signal["id"] for signal in graveyard})
        self.assertIn("graveyard-cast-enabler", {signal["id"] for signal in graveyard})
        power = by_name["Command 8+ Total Power"]["scoring_policy"]["signals"]
        self.assertIn("high-power-creature-enabler", {signal["id"] for signal in power})
        worlds = by_name["Strange New Worlds"]["scoring_policy"]["signals"]
        self.assertIn("planet-token-enabler", {signal["id"] for signal in worlds})
        self.assertIn("nonbasic-land-enabler", {signal["id"] for signal in worlds})

    def test_policy_contract_does_not_treat_mechanic_mentions_as_synergy(self):
        for path in sorted(SPECS.glob("*.json")):
            with self.subTest(path=path.name):
                spec = json.loads(path.read_text(encoding="utf-8"))
                contract = spec["evaluation_contract"]
                self.assertIn("only when", contract["positive_credit"].lower())
                self.assertIn("unknown", contract["missing_data"].lower())
                self.assertIn("alternative", contract["modality"].lower())


if __name__ == "__main__":
    unittest.main()
