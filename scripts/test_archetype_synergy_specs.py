#!/usr/bin/env python3
"""Validate the set-specific archetype synergy policy artifacts."""
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SPECS = ROOT / "website" / "data" / "archetype-synergy"
EXPECTED_COUNTS = {"HOB": 5, "ECL": 5, "TDM": 10, "TRK": 10, "SOS": 5, "TLA": 10}
REQUIRED_ENTRY_FIELDS = {
    "name", "strategy_basis", "positive_enablers", "positive_payoffs",
    "interaction", "downside_and_constraints", "modality_rule",
}


class ArchetypeSynergySpecTests(unittest.TestCase):
    def test_every_currently_acquired_archetype_set_has_a_complete_policy(self):
        for code, expected_count in EXPECTED_COUNTS.items():
            with self.subTest(set_code=code):
                path = SPECS / f"{code}.json"
                self.assertTrue(path.is_file(), f"Missing {path.relative_to(ROOT)}")
                spec = json.loads(path.read_text(encoding="utf-8"))
                self.assertEqual(spec.get("schema_version"), 1)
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
                        self.assertTrue(str(entry[field]).strip(), f"{code}/{entry.get('name')} has empty {field}")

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
