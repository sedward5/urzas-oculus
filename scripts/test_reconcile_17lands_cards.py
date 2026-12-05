import json
import tempfile
import unittest
from pathlib import Path

from scripts.reconcile_17lands_cards import reconcile


class Reconcile17LandsCardsTests(unittest.TestCase):
    def observed(self, names):
        return {"snapshotID": "snapshot-test", "generatedAt": "2026-12-04T00:00:00Z",
                "metrics": [{"cardName": name, "rawGIHWinRate": 0.55} for name in names]}

    def test_front_face_name_resolves_multiface_card_without_changing_metrics(self):
        card = {"scryfallID": "scryfall-transform", "oracleID": "oracle-transform",
                "name": "Oko, Lorwyn Liege // Oko, Shadowmoor Scion", "setCode": "ECL",
                "layout": "transform",
                "faceNames": ["Oko, Lorwyn Liege", "Oko, Shadowmoor Scion"], "source": "fixture"}
        result = reconcile(self.observed(["Oko, Lorwyn Liege"]), "ECL", [card])
        record = result["records"][0]
        self.assertEqual(record["status"], "identity_resolved")
        self.assertEqual(record["matchKind"], "front_face_same_set")
        self.assertEqual(record["resolvedScryfallID"], "scryfall-transform")
        self.assertEqual(record["candidates"][0]["layout"], "transform")
        self.assertEqual(record["metrics"]["rawGIHWinRate"], 0.55)

    def test_cross_set_candidate_is_reported_without_relabeling_draft_set(self):
        card = {"scryfallID": "tdm-duty", "oracleID": "oracle-duty",
                "name": "Duty Beyond Death", "setCode": "TDM", "layout": "normal",
                "faceNames": [], "source": "fixture"}
        result = reconcile(self.observed(["Duty Beyond Death"]), "SOS", [card])
        record = result["records"][0]
        self.assertEqual(record["matchKind"], "exact_cross_set")
        self.assertEqual(record["candidates"][0]["setCode"], "TDM")
        self.assertEqual(result["setCode"], "SOS")

    def test_multiple_oracle_identities_remain_ambiguous(self):
        cards = [
            {"scryfallID": "p1", "oracleID": "o1", "name": "Shared Name", "setCode": "AAA",
             "layout": "normal", "faceNames": [], "source": "a"},
            {"scryfallID": "p2", "oracleID": "o2", "name": "Shared Name", "setCode": "BBB",
             "layout": "normal", "faceNames": [], "source": "b"},
        ]
        record = reconcile(self.observed(["Shared Name"]), "CCC", cards)["records"][0]
        self.assertEqual(record["status"], "ambiguous")
        self.assertIsNone(record["resolvedOracleID"])
        self.assertIsNone(record["resolvedScryfallID"])

    def test_multiple_printings_of_same_oracle_do_not_guess_printing(self):
        cards = [
            {"scryfallID": "p1", "oracleID": "o1", "name": "Reprint", "setCode": "AAA",
             "layout": "normal", "faceNames": [], "source": "a"},
            {"scryfallID": "p2", "oracleID": "o1", "name": "Reprint", "setCode": "BBB",
             "layout": "normal", "faceNames": [], "source": "b"},
        ]
        record = reconcile(self.observed(["Reprint"]), "CCC", cards)["records"][0]
        self.assertEqual(record["status"], "identity_resolved")
        self.assertIsNone(record["resolvedScryfallID"])
        self.assertEqual(record["candidateCount"], 2)

    def test_same_set_exact_name_takes_precedence_over_cross_set_reprints(self):
        cards = [
            {"scryfallID": "local", "oracleID": "o1", "name": "Local Card", "setCode": "SOS",
             "layout": "normal", "faceNames": [], "source": "local"},
            {"scryfallID": "other", "oracleID": "o1", "name": "Local Card", "setCode": "TDM",
             "layout": "normal", "faceNames": [], "source": "other"},
        ]
        record = reconcile(self.observed(["Local Card"]), "SOS", cards)["records"][0]
        self.assertEqual([item["scryfallID"] for item in record["candidates"]], ["local"])
        self.assertEqual(record["matchKind"], "exact_same_set")

    def test_unmatched_names_are_retained_for_follow_up(self):
        result = reconcile(self.observed(["Unknown Card"]), "SOS", [])
        self.assertEqual(result["summary"]["unmatchedCount"], 1)
        self.assertEqual(result["records"][0]["cardName"], "Unknown Card")
        self.assertEqual(result["records"][0]["metrics"]["rawGIHWinRate"], 0.55)


if __name__ == "__main__":
    unittest.main()
