import json
import tempfile
import unittest
from pathlib import Path
from scripts.discover_acquired_sets import discover, resolve

class DiscoverAcquiredSetsTests(unittest.TestCase):
    def add_set(self, root, code, file_name=None):
        directory = root / "website/static/data/sets" / code
        cards = directory / "scryfall" / (file_name or f"{code.lower()}-cards.json")
        cards.parent.mkdir(parents=True)
        cards.write_text('[{"id":"card-1"}]', encoding="utf-8")
        (directory / "manifest.json").write_text(json.dumps({
            "set_code": code,
            "generated_at": "2026-12-04T00:00:00Z",
            "files": [{"path": f"scryfall/{cards.name}"}]
        }), encoding="utf-8")
    def test_discovers_new_set_without_allowlist(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self.add_set(root, "TLA")
            self.add_set(root, "SOS")
            self.assertEqual(resolve(root, "all"), ["SOS", "TLA"])
            self.assertEqual(resolve(root, "tla"), ["TLA"])
    def test_discovers_scryfall_search_response_with_data_wrapper(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            directory = root / "website/static/data/sets" / "TLA"
            cards = directory / "scryfall" / "tla-cards.json"
            cards.parent.mkdir(parents=True)
            cards.write_text(json.dumps({"set_code": "TLA", "cards": [{"id": "card-1"}]}), encoding="utf-8")
            (directory / "manifest.json").write_text(json.dumps({
                "set_code": "TLA",
                "generated_at": "2026-12-04T00:00:00Z",
                "files": [{"path": "scryfall/tla-cards.json"}]
            }), encoding="utf-8")
            self.assertEqual(resolve(root, "all"), ["TLA"])

    def test_rejects_unacquired_or_malformed_set(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self.add_set(root, "TLA")
            with self.assertRaisesRegex(ValueError, "Available acquired sets: TLA"):
                resolve(root, "ABC")
    def test_ignores_manifest_without_card_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            d = root / "website/static/data/sets/ABC"
            d.mkdir(parents=True)
            (d / "manifest.json").write_text(json.dumps({"set_code":"ABC","generated_at":"2026-12-04T00:00:00Z","files":[{"path":"scryfall/missing.json"}]}))
            self.assertEqual(discover(root), {})
if __name__ == "__main__":
    unittest.main()
