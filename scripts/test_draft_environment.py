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

    def test_build_preserves_primary_and_companion_identities_and_hashes(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            self.write_set(root, "SOS", [{"id": "sos1", "set": "sos"}])
            self.write_set(root, "SOA", [{"id": "soa1", "set": "soa"}])
            self.write_set(root, "SPG", [{"id": "spg1", "set": "spg"}])
            result = build("sos", ["SOA", "SPG"], root)
            self.assertEqual(result["primarySetCode"], "SOS")
            self.assertEqual(result["setCodes"], ["SOS", "SOA", "SPG"])
            self.assertEqual(result["membershipBasis"], "maintainer-confirmed-draft-environment")
            self.assertEqual(result["sets"][1]["cardCount"], 1)
            self.assertEqual(len(result["sets"][2]["scryfallSource"]["sha256"]), 64)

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
