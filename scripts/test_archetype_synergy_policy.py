#!/usr/bin/env python3
"""Executable contract tests for archetype synergy policies."""
import json
import unittest
from pathlib import Path

from scripts.archetype_synergy_policy import ENGINE, evaluate_card, validate_policy, load_detection_registry, selector_matches

ROOT = Path(__file__).resolve().parents[1]
SPECS = ROOT / "website/data/archetype-synergy"
SET_CODES = ("HOB", "ECL", "TDM", "TRK", "SOS", "TLA")


class ArchetypeSynergyPolicyTests(unittest.TestCase):
    def load_policy(self, code):
        return json.loads((SPECS / f"{code}.json").read_text(encoding="utf-8"))

    def test_all_acquired_set_policies_are_executable(self):
        for code in SET_CODES:
            with self.subTest(set_code=code):
                policy = self.load_policy(code)
                self.assertEqual(validate_policy(policy), [])
                self.assertEqual(policy["policy_contract"]["engine"], ENGINE)
                self.assertTrue(all(a["scoring_policy"]["signals"] for a in policy["archetypes"]))

    def test_card_matches_are_deterministic_and_watermark_is_non_scoring(self):
        policy = self.load_policy("TDM")
        card = {
            "id": "fixture-1", "name": "Flurry Adept", "watermark": "jeskai",
            "keywords": ["Flurry"], "type_line": "Creature — Human Monk",
            "oracle_text": "Flurry — Whenever you cast your second spell each turn, draw a card.",
            "mana_value": 2, "power": "2", "toughness": "2",
        }
        first = evaluate_card(card, policy)
        second = evaluate_card(card, policy)
        self.assertEqual(first, second)
        flurry = next(a for a in first["archetypes"] if a["archetype_name"] == "Jeskai Flurry")
        self.assertEqual(flurry["score"], 3)
        self.assertEqual(flurry["matched_signals"]["payoff"], ["flurry-payoff"])
        self.assertEqual(flurry["watermark_hint"], "jeskai")
        self.assertEqual(flurry["watermark_scoring_effect"], 0)
        card["watermark"] = "sultai"
        changed = evaluate_card(card, policy)
        flurry_changed = next(a for a in changed["archetypes"] if a["archetype_name"] == "Jeskai Flurry")
        self.assertEqual(flurry["score"], flurry_changed["score"])

    def test_modal_modes_do_not_combine_enabler_and_payoff_from_different_modes(self):
        policy = {
            "schema_version": 2, "policy_bundle_version": "1.0.0", "set_code": "TST",
            "policy_contract": {"engine": ENGINE, "engine_version": "1.0.0",
                "text_normalization": {"strip_parenthetical_reminder_text": True},
                "watermark_policy": {"scoring_effect": 0}},
            "validation_audit": {"source_file": "fixture.json", "card_count": 1,
                "archetypes": {"modal-test": {"make-token": {"matched_card_count": 1}, "token-payoff": {"matched_card_count": 1}}}},
            "archetypes": [{
                "name": "Modal Test", "archetype_id": "modal-test",
                "policy_assessment": {"coverage_status": "enabler_and_payoff"},
                "scoring_policy": {
                    "engine": ENGINE, "role_caps": {"enabler": 2, "payoff": 2, "bridge": 1, "support": 1},
                    "score_bands": [
                        {"min_points": 0, "max_points": 0, "score": 1},
                        {"min_points": 1, "max_points": 1, "score": 2},
                        {"min_points": 2, "max_points": 2, "score": 3},
                        {"min_points": 3, "max_points": 4, "score": 4},
                        {"min_points": 5, "max_points": 99, "score": 5},
                    ],
                    "modal_policy": {"detect_any": ["choose one"], "aggregation": "best_legal_mode_selection",
                        "selection_rules": [{"header_contains": "choose one", "min_modes": 1, "max_modes": 1},
                            {"default": {"min_modes": 1, "max_modes": 1}}]},
                    "signals": [
                        {"id": "make-token", "role": "enabler", "points": 2,
                         "selector": {"field": "oracle_text", "op": "contains", "value": "create a token"},
                         "rationale": "Makes a token."},
                        {"id": "token-payoff", "role": "payoff", "points": 2,
                         "selector": {"field": "oracle_text", "op": "contains", "value": "whenever a token enters"},
                         "rationale": "Rewards a token entering."},
                    ],
                    "cost_annotations": [],
                },
            }],
        }
        card = {"name": "Choose One", "type_line": "Instant",
                "oracle_text": "Choose one —\n• Whenever a token enters, draw a card.\n• Create a token."}
        result = evaluate_card(card, policy)["archetypes"][0]
        self.assertEqual(result["modal_mode_count"], 2)
        self.assertEqual(result["points"], 2)
        self.assertEqual(result["score"], 3)
        self.assertNotIn("enabler", result["matched_signals"])
        self.assertIn("payoff", result["matched_signals"])

    def test_choose_two_can_combine_exactly_two_compatible_modes(self):
        policy = {
            "schema_version": 2, "policy_bundle_version": "1.0.0", "set_code": "TST",
            "policy_contract": {"engine": ENGINE, "engine_version": "1.0.0",
                "text_normalization": {"strip_parenthetical_reminder_text": True},
                "watermark_policy": {"scoring_effect": 0}},
            "validation_audit": {"source_file": "fixture.json", "card_count": 1,
                "archetypes": {"modal-test": {
                    "make-token": {"matched_card_count": 1},
                    "token-payoff": {"matched_card_count": 1},
                }}},
            "archetypes": [{
                "name": "Modal Test", "archetype_id": "modal-test",
                "policy_assessment": {"coverage_status": "enabler_and_payoff"},
                "scoring_policy": {
                    "engine": ENGINE, "role_caps": {"enabler": 2, "payoff": 2, "bridge": 1, "support": 1},
                    "score_bands": [
                        {"min_points": 0, "max_points": 0, "score": 1},
                        {"min_points": 1, "max_points": 1, "score": 2},
                        {"min_points": 2, "max_points": 2, "score": 3},
                        {"min_points": 3, "max_points": 4, "score": 4},
                        {"min_points": 5, "max_points": 99, "score": 5},
                    ],
                    "modal_policy": {"aggregation": "best_legal_mode_selection", "selection_rules": [{"header_contains": "choose one", "min_modes": 1, "max_modes": 1}, {"header_contains": "choose two", "min_modes": 2, "max_modes": 2}, {"default": {"min_modes": 1, "max_modes": 1}}]},
                    "signals": [
                        {"id": "make-token", "role": "enabler", "points": 2,
                         "selector": {"field": "oracle_text", "op": "contains", "value": "create a token"},
                         "rationale": "Makes a token."},
                        {"id": "token-payoff", "role": "payoff", "points": 2,
                         "selector": {"field": "oracle_text", "op": "contains", "value": "whenever a token enters"},
                         "rationale": "Rewards a token entering."},
                    ],
                    "cost_annotations": [],
                },
            }],
        }
        card = {"name": "Choose Two", "type_line": "Instant",
                "oracle_text": "Choose two —\n• Create a token.\n• Whenever a token enters, draw a card.\n• Scry 2."}
        result = evaluate_card(card, policy)["archetypes"][0]
        self.assertEqual(result["modal_mode_count"], 3)
        self.assertEqual(result["selected_modal_mode_indices"], [0, 1])
        self.assertEqual(result["points"], 4)
        self.assertEqual(result["score"], 4)
        self.assertEqual(result["matched_signals"]["enabler"], ["make-token"])
        self.assertEqual(result["matched_signals"]["payoff"], ["token-payoff"])

    def test_player_modal_enabler_excludes_target_choices_and_regex_handles_plural_tokens(self):
        policy = self.load_policy("TRK")
        modal = {
            "name": "Modal Choice", "type_line": "Sorcery",
            "oracle_text": "Choose one —\n• Draw a card.\n• Destroy target creature.",
        }
        result = evaluate_card(modal, policy)
        dilemma = next(a for a in result["archetypes"] if a["archetype_name"] == "Dilemma Control")
        self.assertIn("modal-choice-enabler", dilemma["matched_signals"]["enabler"])

        target_only = {
            "name": "Target Choice", "type_line": "Sorcery",
            "oracle_text": "Choose up to one target creature. It gets +1/+1 until end of turn.",
        }
        result = evaluate_card(target_only, policy)
        dilemma = next(a for a in result["archetypes"] if a["archetype_name"] == "Dilemma Control")
        self.assertNotIn("enabler", dilemma["matched_signals"])

        officer = next(a for a in policy["archetypes"] if a["name"] == "Command 8+ Total Power")
        officer_signal = next(s for s in officer["scoring_policy"]["signals"] if s["id"] == "officer-enabler")
        selector = load_detection_registry()["detections"][officer_signal["detection_ref"]]["selector"]
        self.assertTrue(selector_matches(selector, {
            "type_line": "Sorcery",
            "oracle_text": "Create two 1/1 red Officer creature tokens.",
        }))

    def test_sos_and_trk_share_regex_detections_with_expanded_coverage(self):
        registry = load_detection_registry()["detections"]
        sos = self.load_policy("SOS")
        trk = self.load_policy("TRK")

        def signal(policy, archetype_id, signal_id):
            archetype = next(a for a in policy["archetypes"] if a["archetype_id"] == archetype_id)
            return next(s for s in archetype["scoring_policy"]["signals"] if s["id"] == signal_id)

        shared_load = signal(sos, "lorehold-flashback-excavation", "graveyard-loading-enabler")["detection_ref"]
        self.assertEqual(shared_load, signal(trk, "archaeology-graveyard", "graveyard-loading-enabler")["detection_ref"])
        shared_death = signal(sos, "witherbloom-lifegain-swarm", "death-and-sacrifice-payoff")["detection_ref"]
        self.assertEqual(shared_death, signal(trk, "klingons-and-dies", "death-and-sacrifice-payoff")["detection_ref"])
        shared_surveil = signal(sos, "lorehold-flashback-excavation", "surveil-enabler")["detection_ref"]
        self.assertEqual(shared_surveil, signal(trk, "archaeology-graveyard", "surveil-enabler")["detection_ref"])

        targeted = signal(sos, "silverquill-repartee-aggro", "targeted-spell-enabler")["detection_ref"]
        self.assertTrue(selector_matches(registry[targeted]["selector"], {
            "type_line": "Instant", "oracle_text": "Target creature you control gets +0/+3 and gains hexproof until end of turn.",
        }))
        pest = signal(sos, "witherbloom-lifegain-swarm", "pest-token-enabler")["detection_ref"]
        self.assertTrue(selector_matches(registry[pest]["selector"], {
            "type_line": "Creature", "oracle_text": "When this creature dies, create two 1/1 black and green Pest creature tokens.",
        }))
        self.assertTrue(selector_matches(registry[shared_load]["selector"], {
            "type_line": "Sorcery", "oracle_text": "Draw three cards, then discard two cards.",
        }))
        self.assertTrue(selector_matches(registry[shared_load]["selector"], {
            "type_line": "Sorcery", "oracle_text": "Mill four cards.", "keywords": ["Mill"],
        }))
        self.assertFalse(selector_matches(registry[shared_load]["selector"], {
            "type_line": "Sorcery", "oracle_text": "Each opponent discards a card.",
        }))
        self.assertTrue(selector_matches(registry[shared_death]["selector"], {
            "type_line": "Creature", "oracle_text": "Whenever a creature you control with power or toughness 1 or less dies, draw a card.",
        }))
        self.assertTrue(selector_matches(registry[shared_death]["selector"], {
            "type_line": "Creature", "oracle_text": "When this creature dies, create a token.",
        }))
        self.assertNotIn("det-9dfdd9a8", registry)
        self.assertNotIn("det-fa5f7016", registry)

    def test_zero_match_global_detector_is_valid_and_retained(self):
        policy = self.load_policy("TRK")
        archetype = policy["archetypes"][0]
        signal = archetype["scoring_policy"]["signals"][0]
        policy["validation_audit"]["archetypes"][archetype["archetype_id"]][signal["id"]]["matched_card_count"] = 0
        self.assertEqual(validate_policy(policy), [])
        self.assertIn(signal["detection_ref"], load_detection_registry()["detections"])

    def test_watermark_alone_never_creates_synergy(self):
        policy = self.load_policy("SOS")
        card = {"id": "watermark-only", "name": "Unknown", "watermark": "silverquill",
                "type_line": "Creature", "oracle_text": "Flying", "keywords": ["Flying"]}
        result = evaluate_card(card, policy)
        silverquill = next(a for a in result["archetypes"] if a["archetype_name"] == "Silverquill Repartee Aggro")
        self.assertEqual(silverquill["score"], 1)
        self.assertEqual(silverquill["points"], 0)
        self.assertEqual(silverquill["watermark_scoring_effect"], 0)

    def test_parenthetical_reminder_text_does_not_create_fake_sacrifice_synergy(self):
        policy = self.load_policy("TLA")
        card = {
            "id": "clue-reminder", "name": "Clue Maker", "type_line": "Creature",
            "oracle_text": 'When this creature enters, create a Clue token. (It\'s an artifact with "{2}, Sacrifice this token: Draw a card.")',
            "keywords": [],
        }
        result = evaluate_card(card, policy)
        sacrifice = next(a for a in result["archetypes"] if a["archetype_name"] == "White-Black Sacrifice")
        self.assertEqual(sacrifice["score"], 1)
        self.assertEqual(sacrifice["points"], 0)
        self.assertEqual(sacrifice["cost_annotations"], [])

    def test_real_acquired_card_catalogs_can_be_scored_without_an_llm(self):
        for code in SET_CODES:
            with self.subTest(set_code=code):
                policy = self.load_policy(code)
                path = ROOT / f"website/static/data/sets/{code}/scryfall/{code.lower()}-cards.json"
                cards = json.loads(path.read_text(encoding="utf-8"))["cards"]
                self.assertGreater(len(cards), 0)
                outputs = [evaluate_card(card, policy) for card in cards]
                self.assertEqual(len(outputs), len(cards))
                self.assertTrue(all(len(row["archetypes"]) == len(policy["archetypes"]) for row in outputs))
                self.assertTrue(all(a["watermark_scoring_effect"] == 0
                                    for row in outputs for a in row["archetypes"]))


    def test_tla_combat_mana_outlets_cover_instant_flash_and_unrestricted_abilities(self):
        registry = load_detection_registry()
        detections = registry["detections"]
        instant_selector = detections["det-a11b3c04"]["selector"]
        ability_selector = detections["det-a11b3c05"]["selector"]

        self.assertTrue(selector_matches(instant_selector, {
            "type_line": "Instant", "keywords": [], "oracle_text": "Deal 2 damage."
        }))
        self.assertTrue(selector_matches(instant_selector, {
            "type_line": "Creature", "keywords": ["Flash"], "oracle_text": "Flash"
        }))
        self.assertTrue(selector_matches(ability_selector, {
            "type_line": "Creature", "keywords": ["Firebending"],
            "oracle_text": "{3}: This creature deals 1 damage to each opponent."
        }))
        self.assertTrue(selector_matches(ability_selector, {
            "type_line": "Creature", "keywords": ["Firebending"],
            "oracle_text": "{5}: Create a 1/1 white Ally creature token."
        }))
        self.assertFalse(selector_matches(ability_selector, {
            "type_line": "Creature", "keywords": ["Firebending"],
            "oracle_text": "{T}: Untap target creature."
        }))
        self.assertTrue(selector_matches(ability_selector, {
            "type_line": "Creature", "keywords": ["Firebending"],
            "oracle_text": "{T}, {2}: Draw a card."
        }))
        self.assertFalse(selector_matches(ability_selector, {
            "type_line": "Land", "keywords": [],
            "oracle_text": "{1}{R}, {T}: Target creature you control gains firebending 4 until end of turn."
        }))
        self.assertFalse(selector_matches(ability_selector, {
            "type_line": "Land", "keywords": [],
            "oracle_text": "{2}{G}, {T}: Earthbend 2. Activate only as a sorcery."
        }))


if __name__ == "__main__":
    unittest.main()
