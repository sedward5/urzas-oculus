import json
import tempfile
import unittest
from pathlib import Path

from scripts.evaluate_predictive_run import build_report


class PredictiveRunEvaluationTests(unittest.TestCase):
    def make_fixture(self, root: Path):
        run_dir = root / "runs/SOS/run-1"
        run_dir.mkdir(parents=True)
        metrics_dir = root / "metrics/SOS"
        metrics_dir.mkdir(parents=True)
        policy_dir = root / "policies"
        policy_dir.mkdir(parents=True)
        source_hash = "a" * 64
        predictions = []
        cards = []
        for index, (gih, baseline_index, new_index) in enumerate([
            (0.40, 2.0, 5.0),
            (0.50, 2.5, 4.0),
            (0.60, 3.0, 3.0),
            (0.70, 3.5, 2.0),
        ], start=1):
            card_id = f"printing-{index}"
            predictions.append({
                "id": card_id,
                "cardName": f"Card {index}",
                "baselinePower": {"value": new_index},
                "roleValue": {"value": new_index},
                "synergyPotential": {"value": new_index},
                "archetypeFits": [{"archetypeID": "otters", "value": 4, "confidence": "low", "evidence": "token-enabler"}],
                "roleDetections": [{"detectionID": "role-test", "detectionType": "role.token_maker"}],
                "detectionMatches": [{"detectionID": "det-test", "detectionType": "synergy", "description": "token-enabler", "originExamples": ["SOS/otters/token-enabler"]}],
            })
            cards.append({
                "printingID": card_id,
                "name": f"Card {index}",
                "predictive": {
                    "baselinePower": {"value": baseline_index},
                    "roleValue": {"value": baseline_index},
                    "synergyPotential": {"value": baseline_index},
                },
                "observed": {"rawGIHWinRate": gih, "gamesInHandCount": 5000 + index},
            })
        (run_dir / "manifest.json").write_text(json.dumps({
            "modelVersion": "predictive-rules-0.2.0",
            "sourceCardSHA256": source_hash,
        }), encoding="utf-8")
        (run_dir / "predictions.json").write_text(json.dumps(predictions), encoding="utf-8")
        (metrics_dir / "current.json").write_text(json.dumps({
            "predictive": {"modelVersion": "predictive-rules-0.1.0", "manifest": {
                "modelVersion": "predictive-rules-0.1.0", "sourceCardSHA256": source_hash,
            }},
            "observed": {"snapshotID": "snapshot-fixture"},
            "cards": cards,
        }), encoding="utf-8")
        (policy_dir / "SOS.json").write_text(json.dumps({"review_status": "reviewed"}), encoding="utf-8")
        return root / "runs", root / "metrics", policy_dir

    def test_compares_both_models_on_the_same_paired_population(self):
        with tempfile.TemporaryDirectory() as temp:
            run_root, metrics_root, policy_root = self.make_fixture(Path(temp))
            report = build_report(run_root, metrics_root, policy_root, ["SOS"])
            result = report["sets"]["SOS"]
            self.assertEqual(result["review_status"], "reviewed")
            self.assertEqual(result["v0_1"]["paired_cards"], 4)
            self.assertEqual(result["v0_1"]["spearman"], 1.0)
            self.assertEqual(result["v0_2"]["spearman"], -1.0)
            self.assertEqual(result["v0_1"]["within_5_count"], 4)
            self.assertEqual(result["v0_2"]["within_5_count"], 0)
            self.assertEqual(report["groups"]["fully_reviewed_sets"]["sets"], ["SOS"])
            self.assertEqual(result["v0_2"]["largest_overratings"][0]["dimensions"]["baselinePower"], 5.0)
            self.assertEqual(result["v0_2"]["largest_overratings"][0]["archetype_fits_v0_2"][0]["archetypeID"], "otters")

    def test_rejects_comparisons_with_different_scryfall_snapshots(self):
        with tempfile.TemporaryDirectory() as temp:
            run_root, metrics_root, policy_root = self.make_fixture(Path(temp))
            manifest_path = run_root / "SOS/run-1/manifest.json"
            manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
            manifest["sourceCardSHA256"] = "b" * 64
            manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "same Scryfall source hash"):
                build_report(run_root, metrics_root, policy_root, ["SOS"])

    def test_skips_sets_without_observations_before_snapshot_validation(self):
        with tempfile.TemporaryDirectory() as temp:
            run_root, metrics_root, policy_root = self.make_fixture(Path(temp))
            metrics_path = metrics_root / "SOS/current.json"
            metrics = json.loads(metrics_path.read_text(encoding="utf-8"))
            for card in metrics["cards"]:
                card["observed"] = None
            metrics["predictive"]["manifest"]["sourceCardSHA256"] = "b" * 64
            metrics_path.write_text(json.dumps(metrics), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "No paired predictive and 17Lands cards"):
                build_report(run_root, metrics_root, policy_root, ["SOS"])


if __name__ == "__main__":
    unittest.main()
