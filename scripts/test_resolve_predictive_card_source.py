import json
import pathlib
import tempfile
import unittest
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from resolve_predictive_card_source import resolve


class PredictiveCardSourceResolverTests(unittest.TestCase):
    def test_prefers_manifest_path_when_source_file_exists(self):
        with tempfile.TemporaryDirectory() as temp:
            root = pathlib.Path(temp)
            source = root / "acquired" / "scryfall-cards.json"
            source.parent.mkdir()
            source.write_text("[]", encoding="utf-8")
            manifest = root / "manifest.json"
            manifest.write_text(json.dumps({
                "set_code": "TST",
                "files": [{"path": str(source), "records": 0}]
            }), encoding="utf-8")
            fallback = root / "fallback.json"
            fallback.write_text("[]", encoding="utf-8")
            self.assertEqual(resolve("TST", manifest, fallback), source)

    def test_resolves_paths_relative_to_manifest_directory(self):
        with tempfile.TemporaryDirectory() as temp:
            root = pathlib.Path(temp)
            source = root / "website/static/data/sets/TLA/scryfall/tla-cards.json"
            source.parent.mkdir(parents=True)
            source.write_text('[{"id":"one"}]', encoding="utf-8")
            manifest = source.parents[1] / "manifest.json"
            manifest.write_text(json.dumps({"set_code": "TLA", "files": [{"path": "scryfall/tla-cards.json"}]}), encoding="utf-8")
            self.assertEqual(resolve("TLA", manifest), source)

    def test_uses_committed_fallback_when_manifest_source_not_present(self):
        with tempfile.TemporaryDirectory() as temp:
            root = pathlib.Path(temp)
            manifest = root / "manifest.json"
            manifest.write_text(json.dumps({
                "set_code": "TST",
                "files": [{"path": "set-acquisition-output/scryfall/cards.json"}]
            }), encoding="utf-8")
            fallback = root / "website-cards.json"
            fallback.write_text("[]", encoding="utf-8")
            self.assertEqual(resolve("TST", manifest, fallback), fallback)

    def test_rejects_wrong_set_manifest(self):
        with tempfile.TemporaryDirectory() as temp:
            root = pathlib.Path(temp)
            manifest = root / "manifest.json"
            manifest.write_text(json.dumps({"set_code": "ABC", "files": []}), encoding="utf-8")
            with self.assertRaises(ValueError):
                resolve("TST", manifest, root / "fallback.json")


if __name__ == "__main__":
    unittest.main()
