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

    def test_indexes_canonical_artifact_without_mutating_metric_fields(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            card = {"printingID": "printing-1", "oracleID": "oracle-1",
                    "predictive": {"baselinePower": {"value": 4}}, "observed": None}
            self.write_artifact(root, cards=[card])
            result = build_card_scores_index.build_index(root)
            self.assertEqual(result["sets"]["HOB"]["cards"], [card])

    def test_sos_is_a_supported_canonical_set(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            card = {"printingID": "sos-printing-1", "oracleID": "sos-oracle-1",
                    "predictive": {"baselinePower": {"value": 3}}, "observed": None}
            self.write_artifact(root, code="SOS", cards=[card])
            result = build_card_scores_index.build_index(root)
            self.assertEqual(result["sets"]["SOS"]["cards"], [card])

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
