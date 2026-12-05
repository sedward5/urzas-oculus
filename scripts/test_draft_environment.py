import hashlib
import json
import tempfile
import unittest
from pathlib import Path

from scripts.build_draft_environment import build
from scripts.acquire_scryfall_catalog import acquire


class DraftEnvironmentTests(unittest.TestCase):
    def write_set(self, root, code, cards):
        directory = root / code
        source = directory / "scryfall" / f"{code.lower()}-cards.json"
        source.parent.mkdir(parents=True)
        encoded = (json.dumps({"set_code": code, "cards": cards}) + "\n").encode()
        source.write_bytes(encoded)
        manifest = {
            "schema_version": 1, "set_code": code, "generated_at": "2026-12-01T00:00:00Z",
            "set_name": f"Set {code}",
            "files": [{"path": f"scryfall/{source.name}", "sha256": hashlib.sha256(encoded).hexdigest(),
                       "records": len(cards)}],
        }
        (directory / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")

    def test_build_uses_observed_oracle_identity_for_companion_membership(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            self.write_set(root, "SOS", [{"id": "sos1", "set": "sos", "oracle_id": "primary"}])
            self.write_set(root, "SOA", [{"id": "soa1", "set": "soa", "oracle_id": "archive"}])
            self.write_set(root, "SPG", [
                {"id": "spg1", "set": "spg", "oracle_id": "observed"},
                {"id": "spg2", "set": "spg", "oracle_id": "ambiguous"},
                {"id": "spg3", "set": "spg", "oracle_id": "not-observed"},
            ])
            report = root / "reconciliation.json"
            report.write_text(json.dumps({
                "setCode": "SOS",
                "records": [
                    {"cardName": "Observed Guest", "status": "identity_resolved",
                     "resolvedOracleID": "observed", "candidates": [
                         {"setCode": "SPG", "oracleID": "observed", "scryfallID": "spg1"}]},
                    {"cardName": "Ambiguous Guest", "status": "ambiguous",
                     "resolvedOracleID": None, "candidates": [
                         {"setCode": "SPG", "oracleID": "ambiguous", "scryfallID": "spg2"}]},
                    {"cardName": "Not in SPG", "status": "unmatched", "candidates": []},
                ],
            }), encoding="utf-8")
            result = build("sos", ["SOA", "SPG"], root, report)
            self.assertEqual(result["primarySetCode"], "SOS")
            self.assertEqual(result["setCodes"], ["SOS", "SOA", "SPG"])
            self.assertEqual(result["membershipBasis"], "primary-catalog-plus-17lands-observed-companion-identities")
            self.assertEqual(result["sets"][1]["cardCount"], 1)
            self.assertEqual(result["cardMembership"]["SPG"]["includedPrintingIDs"], ["spg1"])
            self.assertEqual(result["cardMembership"]["SPG"]["includedOracleIDs"], ["observed"])
            self.assertEqual(result["cardMembership"]["SPG"]["unresolvedCardNames"], ["Ambiguous Guest"])
            self.assertEqual(len(result["sets"][2]["scryfallSource"]["sha256"]), 64)

    def test_build_requires_reconciliation_for_card_level_membership(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            self.write_set(root, "SOS", [{"id": "sos1", "set": "sos"}])
            self.write_set(root, "SPG", [{"id": "spg1", "set": "spg"}])
            with self.assertRaisesRegex(ValueError, "reconciliation report is required"):
                build("SOS", ["SPG"], root)

    def test_rejects_missing_catalog(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            self.write_set(root, "SOS", [{"id": "sos1", "set": "sos"}])
            with self.assertRaises(FileNotFoundError):
                build("SOS", ["SOA"], root)

    def test_rejects_duplicate_codes(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            self.write_set(root, "SOS", [{"id": "sos1", "set": "sos"}])
            with self.assertRaises(ValueError):
                build("SOS", ["SOS"], root)

    def test_rejects_modified_catalog(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            self.write_set(root, "SOS", [{"id": "sos1", "set": "sos"}])
            self.write_set(root, "SOA", [{"id": "soa1", "set": "soa"}])
            source = root / "SOA" / "scryfall" / "soa-cards.json"
            source.write_text('{"cards": []}', encoding="utf-8")
            with self.assertRaises(ValueError):
                build("SOS", ["SOA"], root)

    def test_scryfall_acquisition_is_separate_from_17lands(self):
        from unittest.mock import patch
        with tempfile.TemporaryDirectory() as temp:
            payload = {"data": [{"id": "a", "set": "soa", "set_name": "Archive"}]}
            with patch("scripts.acquire_scryfall_catalog.fetch_json", return_value=payload):
                result = acquire("SOA", Path(temp))
            self.assertEqual(result["status"]["scryfall"], "acquired")
            self.assertEqual(result["status"]["17lands"], "not_requested_environment_supplement")
            self.assertTrue((Path(temp) / "SOA" / "scryfall" / "soa-cards.json").is_file())

    def test_acquisition_refuses_to_overwrite_existing_catalog(self):
        with tempfile.TemporaryDirectory() as temp:
            destination = Path(temp) / "SOA"
            destination.mkdir()
            (destination / "manifest.json").write_text("{}", encoding="utf-8")
            with self.assertRaises(FileExistsError):
                acquire("SOA", Path(temp))


if __name__ == "__main__":
    unittest.main()
