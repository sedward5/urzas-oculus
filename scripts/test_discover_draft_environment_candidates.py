import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import discover_draft_environment_candidates as candidates


class DraftEnvironmentCandidateTests(unittest.TestCase):
    def test_finds_same_release_companion_codes_without_confirming_membership(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            sets = root / "sets"
            (sets / "SPG").mkdir(parents=True)
            (sets / "SPG" / "manifest.json").write_text("{}")
            (sets / "SPG" / "scryfall").mkdir()
            (sets / "SPG" / "scryfall" / "spg-cards.json").write_text("[]")
            reconciliation = {
                "artifactType": "urzas-oculus-17lands-reconciliation",
                "generatedAt": "2026-12-01T00:00:00Z",
                "summary": {"unmatchedCount": 2, "ambiguousCount": 0},
                "records": [
                    {"cardName": "Alpha Spell", "status": "unmatched"},
                    {"cardName": "Beta Spell", "status": "unmatched"},
                ],
            }
            def fetcher(url):
                return {"data": [
                    {"name": "Alpha Spell", "set": "SPG", "set_name": "Special Guests",
                     "released_at": "2026-04-24", "card_faces": []},
                    {"name": "Beta Spell", "set": "SPG", "set_name": "Special Guests",
                     "released_at": "2026-04-24", "card_faces": []},
                    {"name": "Alpha Spell", "set": "TDM", "set_name": "Tarkir: Dragonstorm",
                     "released_at": "2025-04-11", "card_faces": []},
                ], "has_more": False}
            result = candidates.analyze_primary(
                "SOS", "2026-04-24", reconciliation, sets, fetcher=fetcher, sleeper=lambda _: None
            )
            self.assertEqual(result["status"], "candidate_codes_found")
            self.assertEqual([x["code"] for x in result["candidateSetCodes"]], ["SPG"])
            self.assertEqual(result["candidateSetCodes"][0]["strength"], "strong")
            self.assertTrue(result["candidateSetCodes"][0]["catalogAcquired"])
            self.assertIn("Confirm draft-environment membership", result["note"])

    def test_unmatched_names_without_same_release_printings_remain_unresolved(self):
        with tempfile.TemporaryDirectory() as directory:
            reconciliation = {
                "summary": {"unmatchedCount": 1, "ambiguousCount": 0},
                "records": [{"cardName": "Old Reprint", "status": "unmatched"}],
            }
            result = candidates.analyze_primary(
                "SOS", "2026-04-24", reconciliation, Path(directory),
                fetcher=lambda _: {"data": [
                    {"name": "Old Reprint", "set": "TDM", "released_at": "2025-04-11"}
                ], "has_more": False},
                sleeper=lambda _: None,
            )
            self.assertEqual(result["status"], "unresolved_gaps")
            self.assertEqual(result["candidateSetCodes"], [])
            self.assertEqual(result["unmatchedCount"], 1)


    def test_excludes_candidate_printings_already_covered_by_confirmed_oracle_ids(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            sets = root / "sets"
            sets.mkdir()
            environment_root = root / "draft-environments" / "sos"
            environment_root.mkdir(parents=True)
            (environment_root / "current.json").write_text(json.dumps({
                "artifactType": "urzas-oculus-draft-environment",
                "primarySetCode": "SOS",
                "sets": [{"code": "SOS"}, {"code": "SOA"}],
                "cardMembership": {"SOA": {"includedOracleIDs": ["oracle-a", "oracle-b"]}}
            }))
            reconciliation = {
                "records": [
                    {"cardName": "Abrade", "status": "unmatched"},
                    {"cardName": "Big Score", "status": "unmatched"}
                ],
                "summary": {"unmatchedCount": 2, "ambiguousCount": 0}
            }
            result = candidates.analyze_primary(
                "SOS", "2026-04-24", reconciliation, sets,
                fetcher=lambda _: {"data": [
                    {"name": "Abrade", "set": "SOC", "set_name": "Commander", "released_at": "2026-04-24", "oracle_id": "oracle-a"},
                    {"name": "Big Score", "set": "SOC", "set_name": "Commander", "released_at": "2026-04-24", "oracle_id": "oracle-b"}
                ], "has_more": False},
                sleeper=lambda _: None,
            )
            self.assertEqual(result["status"], "candidates_covered_by_confirmed_environment")
            self.assertEqual(result["candidateSetCodes"], [])
            self.assertEqual(result["coveredCandidateSetCodes"][0]["code"], "SOC")
            self.assertEqual(result["coveredCandidateSetCodes"][0]["matchingCardCount"], 2)
            self.assertEqual(result["coveredCandidateSetCodes"][0]["coveredByConfirmedSetCodes"], ["SOA"])

    def test_no_gaps_skips_scryfall_queries(self):
        result = candidates.analyze_primary(
            "SOS", "2026-04-24",
            {"summary": {"unmatchedCount": 0, "ambiguousCount": 0}, "records": []},
            Path("/not-used"),
            fetcher=lambda _: self.fail("No Scryfall query expected"),
        )
        self.assertEqual(result["status"], "no_gaps")
        self.assertEqual(result["lookupBatchCount"], 0)

    def test_face_name_matches_are_supported(self):
        reconciliation = {
            "records": [{"cardName": "Front Face", "status": "unmatched"}],
            "summary": {"unmatchedCount": 1, "ambiguousCount": 0},
        }
        result = candidates.analyze_primary(
            "SOS", "2026-04-24", reconciliation, Path("/not-used"),
            fetcher=lambda _: {"data": [{
                "name": "Front Face // Back Face", "set": "SOA", "set_name": "Bonus Sheet",
                "released_at": "2026-04-25",
                "card_faces": [{"name": "Front Face"}, {"name": "Back Face"}],
            }], "has_more": False},
            sleeper=lambda _: None,
        )
        self.assertEqual(result["candidateSetCodes"][0]["code"], "SOA")
        self.assertEqual(result["candidateSetCodes"][0]["matchingCardNames"], ["Front Face"])


if __name__ == "__main__":
    unittest.main()
