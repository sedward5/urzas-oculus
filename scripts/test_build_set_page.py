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
        inventory = root / "website/static/data/ops/limited-sets.json"
        inventory.parent.mkdir(parents=True, exist_ok=True)
        inventory.write_text(json.dumps({"sets": [
            {"code": "SOS", "released_at": "2026-04-24"}
        ]}), encoding="utf-8")
        return set_root

    def test_generates_preliminary_page_from_acquired_evidence(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self.fixture(root)
            page = build("SOS", root)
            text = page.read_text(encoding="utf-8")
            self.assertIn('content_status: "source_based"', text)
            self.assertIn('archetype_source: "official_wizards_guide"', text)
            self.assertIn('archetype_review_status: "needs_review"', text)
            self.assertIn('detection_review_status: "needs_review"', text)
            self.assertIn("date: 2026-04-24T00:00:00Z", text)
            self.assertIn('name: "Silverquill Repartee Aggro"', text)
            self.assertIn('colors: "WB"', text)
            self.assertIn('strategy: "Silverquill strategy."', text)
            self.assertIn("cards: []", text)
            self.assertIn("source_url:", text)
            card_page = root / "website/content/cards/sos.md"
            card_text = card_page.read_text(encoding="utf-8")
            self.assertIn('title: "Secrets of Strixhaven Card Explorer"', card_text)
            self.assertIn('set_code: "SOS"', card_text)
            self.assertIn('layout: "set"', card_text)
            self.assertIn('cards_data_path: "static/data/sets/SOS/scryfall/sos-cards.json"', card_text)
            self.assertIn('archetype_url: "/archetypes/sos/"', card_text)

    def test_generates_tla_page_with_reviewed_color_pairs(self):
        names = [
            "White-Blue Flyers", "Blue-Black Draw Two",
            "Black-Red Fire Nation Aggro", "Red-Green Earth Rumble Ramp",
            "Green-White Allies", "White-Black Sacrifice",
            "Blue-Red Combat Lessons", "Black-Green +1/+1 Counters",
            "Red-White Go-Wide Aggro", "Green-Blue Ramp and Lessons",
        ]
        expected_colors = ["WU", "UB", "BR", "RG", "GW", "WB", "UR", "BG", "RW", "GU"]
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source_root = self.fixture(root)
            inventory_path = root / "website/static/data/ops/limited-sets.json"
            inventory = json.loads(inventory_path.read_text(encoding="utf-8"))
            inventory["sets"].append({"code": "TLA", "released_at": "2025-11-21"})
            inventory_path.write_text(json.dumps(inventory), encoding="utf-8")
            tla_root = root / "website/static/data/sets/TLA"
            (tla_root / "wizards").mkdir(parents=True)
            (tla_root / "scryfall").mkdir()
            (tla_root / "scryfall/tla-cards.json").write_text(
                json.dumps({"cards": [{"name": "Avatar Sample"}]}), encoding="utf-8")
            (tla_root / "manifest.json").write_text(json.dumps({
                "set_code": "TLA", "set_name": "Avatar: The Last Airbender"
            }), encoding="utf-8")
            evidence = json.loads((source_root / "wizards/guide-evidence.json").read_text(encoding="utf-8"))
            evidence["set_code"] = "TLA"
            evidence["source_url"] = "https://magic.wizards.com/en/news/feature/avatar-the-last-airbender-prerelease-guide"
            evidence["headings"] = [
                {"level": "h2", "text": "Avatar Draft Archetypes"},
                *[{"level": "h3", "text": name} for name in names],
                {"level": "h2", "text": "Other Notes"},
            ]
            evidence["paragraphs"] = [
                "Below is a list of each draft archetype and some of their key cards.",
                *[f"Strategy for {name}." for name in names],
            ]
            (tla_root / "wizards/guide-evidence.json").write_text(
                json.dumps(evidence), encoding="utf-8")
            page = build("TLA", root)
            generated = page.read_text(encoding="utf-8")
            for name, color in zip(names, expected_colors):
                self.assertIn(f'name: "{name}"', generated)
                self.assertIn(f'colors: "{color}"', generated)
            self.assertIn("date: 2025-11-21T00:00:00Z", generated)
            card_page = root / "website/content/cards/tla.md"
            card_text = card_page.read_text(encoding="utf-8")
            self.assertIn('title: "Avatar: The Last Airbender Card Explorer"', card_text)
            self.assertIn('date: 2025-11-21T00:00:00Z', card_text)
            self.assertIn('cards_data_path: "static/data/sets/TLA/scryfall/tla-cards.json"', card_text)

    def test_refuses_to_guess_missing_release_date(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self.fixture(root)
            (root / "website/static/data/ops/limited-sets.json").write_text(
                json.dumps({"sets": []}), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "No valid Scryfall release date"):
                build("SOS", root)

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
