import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import build_card_scores_index


class CardScoresIndexTests(unittest.TestCase):
    def write_artifact(self, root, code="HOB", cards=None, version=1, artifact_type="urzas-oculus-card-metrics"):
        path = root / "website/static/data/metrics" / code / "current.json"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps({
            "schemaVersion": version, "artifactType": artifact_type,
            "set": {"code": code, "cardCount": len(cards or [])},
            "cards": cards or []
        }), encoding="utf-8")
        return path

    def write_reconciliation(self, root, code, records):
        path = root / "website/static/data/reconciliation" / code / "current.json"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps({
            "artifactType": "urzas-oculus-17lands-reconciliation",
            "setCode": code, "generatedAt": "2026-12-05T00:00:00Z",
            "snapshotID": "snapshot-1",
            "summary": {"identityResolvedCount": len(records)},
            "records": records
        }), encoding="utf-8")
        return path

    def test_indexes_canonical_artifact_without_mutating_metric_fields(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            card = {"printingID": "printing-1", "oracleID": "oracle-1",
                    "predictive": {"baselinePower": {"value": 4}}, "observed": None}
            self.write_artifact(root, cards=[card])
            result = build_card_scores_index.build_index(root)
            self.assertEqual(result["sets"]["HOB"]["cards"], [card])
            self.assertNotIn("reconciledObserved", card)

    def test_sos_is_a_supported_canonical_set(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            card = {"printingID": "sos-printing-1", "oracleID": "sos-oracle-1",
                    "predictive": {"baselinePower": {"value": 3}}, "observed": None}
            self.write_artifact(root, code="SOS", cards=[card])
            result = build_card_scores_index.build_index(root)
            self.assertEqual(result["sets"]["SOS"]["cards"], [card])

    def test_unique_same_set_face_name_reconciliation_joins_observed_metrics(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            card = {"printingID": "printing-dfc", "oracleID": "oracle-dfc",
                    "predictive": {"baselinePower": {"value": 4}}, "observed": None}
            self.write_artifact(root, code="SOS", cards=[card])
            observed = {"cardName": "Front Face", "regularizedGIHWinRate": 0.57,
                        "gamesInHandCount": 1200}
            self.write_reconciliation(root, "SOS", [{
                "cardName": "Front Face", "matchKind": "front_face_same_set",
                "status": "identity_resolved", "resolvedScryfallID": "printing-dfc",
                "candidates": [{"scryfallID": "printing-dfc", "setCode": "SOS"}],
                "metrics": observed
            }])
            result = build_card_scores_index.build_index(root)["sets"]["SOS"]
            self.assertEqual(result["reconciledObserved"]["printing-dfc"], observed)
            self.assertEqual(result["reconciliation"]["joinedCount"], 1)
            self.assertEqual(result["reconciliation"]["faceNameJoinedCount"], 1)
            self.assertIsNone(result["cards"][0]["observed"])

    def test_ambiguous_and_cross_set_reconciliation_are_not_joined(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            cards = [{"printingID": "printing-1", "oracleID": "oracle-1", "observed": None}]
            self.write_artifact(root, code="SOS", cards=cards)
            self.write_reconciliation(root, "SOS", [
                {"status": "ambiguous", "resolvedScryfallID": None,
                 "candidates": [{"setCode": "SOS"}, {"setCode": "SOS"}],
                 "metrics": {"regularizedGIHWinRate": 0.6}},
                {"status": "identity_resolved", "resolvedScryfallID": "printing-1",
                 "candidates": [{"setCode": "SPG"}],
                 "metrics": {"regularizedGIHWinRate": 0.6}}
            ])
            result = build_card_scores_index.build_index(root)["sets"]["SOS"]
            self.assertEqual(result["reconciledObserved"], {})
            self.assertEqual(result["reconciliation"]["joinedCount"], 0)

    def test_existing_canonical_observed_metrics_are_not_overwritten(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            observed = {"regularizedGIHWinRate": 0.51}
            self.write_artifact(root, code="SOS", cards=[
                {"printingID": "printing-1", "observed": observed}
            ])
            self.write_reconciliation(root, "SOS", [{
                "status": "identity_resolved", "matchKind": "exact_same_set",
                "resolvedScryfallID": "printing-1",
                "candidates": [{"setCode": "SOS"}],
                "metrics": {"regularizedGIHWinRate": 0.7}
            }])
            result = build_card_scores_index.build_index(root)["sets"]["SOS"]
            self.assertEqual(result["cards"][0]["observed"], observed)
            self.assertEqual(result["reconciledObserved"], {})

    def test_missing_set_artifacts_are_omitted(self):
        with tempfile.TemporaryDirectory() as directory:
            result = build_card_scores_index.build_index(Path(directory))
            self.assertEqual(result, {"schemaVersion": 1, "sets": {}})

    def test_rejects_unsupported_schema_and_duplicate_printings(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            self.write_artifact(root, version=99)
            with self.assertRaises(ValueError):
                build_card_scores_index.build_index(root)
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            self.write_artifact(root, cards=[{"printingID": "p1"}, {"printingID": "p1"}])
            with self.assertRaises(ValueError):
                build_card_scores_index.build_index(root)


if __name__ == "__main__":
    unittest.main()
