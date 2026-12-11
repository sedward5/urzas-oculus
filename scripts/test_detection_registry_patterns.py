import json
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REGISTRY = json.loads((ROOT / "website/data/global-synergy-detections.json").read_text(encoding="utf-8"))


def regex_patterns(selector):
    if isinstance(selector, dict):
        if "all" in selector or "any" in selector:
            for child in selector.get("all", selector.get("any", [])):
                yield from regex_patterns(child)
        elif selector.get("op") == "matches" and isinstance(selector.get("value"), str):
            yield selector["value"]


def selector_matches(selector, oracle_text):
    if "all" in selector:
        return all(selector_matches(child, oracle_text) for child in selector["all"])
    if "any" in selector:
        return any(selector_matches(child, oracle_text) for child in selector["any"])
    if selector.get("field") != "oracle_text":
        return False
    if selector.get("op") == "matches":
        return re.search(selector["value"], oracle_text, re.IGNORECASE | re.DOTALL) is not None
    return False


class GlobalDetectionRegistryPatternTests(unittest.TestCase):
    def test_regexes_compile_without_double_escaped_shorthands(self):
        for detector_id, definition in REGISTRY["detections"].items():
            for pattern in regex_patterns(definition.get("selector", {})):
                with self.subTest(detector=detector_id, pattern=pattern):
                    self.assertIsNone(re.search(r"\\\\[bBdDsSwW]", pattern), "regex shorthand is double-escaped")
                    re.compile(pattern, re.IGNORECASE)

    def test_expanded_role_detectors_match_representative_card_text(self):
        examples = {
            "role-removal-targeted": "Together as One deals X damage to any target.",
            "role-card-advantage-draw": "Target player draws X cards.",
            "role-token-maker-create": "Create a 4/4 green Bear creature token.",
            "role-ramp-land": "Search your library for up to that many basic land cards, put them onto the battlefield tapped.",
            "role-finisher-team-pump": "Creatures you control have base power and toughness X/X until end of turn.",
            "role-interaction-tap-down": "Tap up to one target creature. It doesn't untap during its controller's untap step.",
            "role-recursion-return": "Return target nonland permanent card from your graveyard to the battlefield.",
            "role-card-advantage-cast-from-exile": "You may cast any number of spells from among them without paying their mana costs.",
        }
        for detector_id, oracle_text in examples.items():
            with self.subTest(detector=detector_id):
                self.assertTrue(selector_matches(REGISTRY["detections"][detector_id]["selector"], oracle_text))

    def test_self_creature_blink_is_not_removal_and_self_tap_is_not_interaction(self):
        blink = "Exile target creature you control, then return that card to the battlefield."
        self_tap = "Tap target creature you control. It doesn't untap during its controller's untap step."
        self.assertFalse(selector_matches(REGISTRY["detections"]["role-removal-targeted"]["selector"], blink))
        self.assertFalse(selector_matches(REGISTRY["detections"]["role-interaction-tap-down"]["selector"], self_tap))


if __name__ == "__main__":
    unittest.main()
