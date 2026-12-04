import json
import tempfile
import unittest
from pathlib import Path

from scripts.build_set_page import build


class BuildSetPageTests(unittest.TestCase):
    def fixture(self, root):
        set_root = root / "website/static/data/sets/SOS"
        (set_root / "wizards").mkdir(parents=True)
        (set_root / "scryfall").mkdir()
        (set_root / "manifest.json").write_text(json.dumps({
            "set_code": "SOS", "set_name": "Secrets of Strixhaven"
        }), encoding="utf-8")
        (set_root / "scryfall/sos-cards.json").write_text(
            json.dumps({"cards": [{"name": "Sample Card"}]}), encoding="utf-8")
        (set_root / "wizards/guide-evidence.json").write_text(json.dumps({
            "set_code": "SOS",
            "source_url": "https://magic.wizards.com/en/news/feature/secrets-of-strixhaven-prerelease-guide",
            "review_status": "source_evidence_only_not_reviewed",
            "overview_images": [{"url": "https://media.wizards.com/example.jpg"}],
            "headings": [
                {"level": "h2", "text": "Secrets of Strixhaven Draft Archetypes"},
                {"level": "h3", "text": "Silverquill Repartee Aggro"},
                {"level": "h3", "text": "Prismari Opus Spellcasting"},
                {"level": "h3", "text": "Witherbloom Lifegain Swarm"},
                {"level": "h3", "text": "Lorehold Flashback Excavation"},
                {"level": "h3", "text": "Quandrix Incremental Value"},
                {"level": "h2", "text": "Other Notes"}
            ],
            "paragraphs": [
                "Here's a brief description of each draft archetype, some key cards, and some tips.",
                "Silverquill strategy.", "Prismari strategy.", "Witherbloom strategy.",
                "Lorehold strategy.", "Quandrix strategy."
            ]
        }), encoding="utf-8")
        return set_root

    def test_generates_preliminary_page_from_acquired_evidence(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self.fixture(root)
            page = build("SOS", root)
            text = page.read_text(encoding="utf-8")
            self.assertIn('content_status: "preliminary"', text)
            self.assertIn('name: "Silverquill Repartee Aggro"', text)
            self.assertIn('colors: "WB"', text)
            self.assertIn('strategy: "Silverquill strategy."', text)
            self.assertIn("cards: []", text)
            self.assertIn("source_url:", text)

    def test_refuses_to_guess_unknown_color_taxonomy(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self.fixture(root)
            with self.assertRaises(ValueError):
                build("ABC", root)

    def test_requires_all_source_inputs_and_matching_set_identity(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self.fixture(root)
            (root / "website/static/data/sets/SOS/manifest.json").write_text(
                json.dumps({"set_code": "BAD"}), encoding="utf-8")
            with self.assertRaises(ValueError):
                build("SOS", root)


if ( __name__ == "__main__" ):
    unittest.main()
