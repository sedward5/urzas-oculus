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


    def write_environment(self, root, code, companion_code, printing_ids, oracle_ids):
        path = root / "website/static/data/draft-environments" / code / "current.json"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps({
            "artifactType": "urzas-oculus-draft-environment",
            "primarySetCode": code,
            "sets": [{"code": code}, {"code": companion_code}],
            "cardMembership": {companion_code: {
                "includedPrintingIDs": printing_ids, "includedOracleIDs": oracle_ids
            }}
        }), encoding="utf-8")

    def write_companion_catalog(self, root, code, cards):
        path = root / "website/static/data/sets" / code / "scryfall" / f"{code.lower()}-cards.json"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps({"cards": cards}), encoding="utf-8")

    def test_environment_index_is_a_small_deployable_sidecar(self):
        result = {"sets": {
            "SOS": {
                "cards": [{"printingID": "primary"}],
                "environmentReconciledObserved": {"companion": {"regularizedGIHWinRate": 0.6}},
                "environmentReconciliation": {"joinedRecordCount": 1}
            },
            "HOB": {"cards": [{"printingID": "hob"}]}
        }}
        sidecar = build_card_scores_index.build_environment_index(result)
        self.assertEqual(set(sidecar["sets"]), {"SOS"})
        self.assertEqual(
            sidecar["sets"]["SOS"]["environmentReconciledObserved"]["companion"]["regularizedGIHWinRate"],
            0.6
        )
        self.assertNotIn("cards", sidecar["sets"]["SOS"])

    def test_joins_cross_set_observations_only_for_confirmed_environment_members(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            self.write_artifact(root, code="TDM", cards=[
                {"printingID": "tdm-printing", "oracleID": "tdm-oracle", "observed": None}
            ])
            self.write_environment(root, "TDM", "SPG", ["spg-printing"], ["spg-oracle"])
            self.write_companion_catalog(root, "SPG", [
                {"id": "spg-printing", "oracle_id": "spg-oracle", "name": "Cross-set Card"}
            ])
            observed = {"cardName": "Cross-set Card", "regularizedGIHWinRate": 0.61}
            self.write_reconciliation(root, "TDM", [{
                "cardName": "Cross-set Card", "status": "identity_resolved",
                "resolvedOracleID": "spg-oracle", "resolvedScryfallID": "spg-printing",
                "candidates": [{"setCode": "SPG", "oracleID": "spg-oracle"}], "metrics": observed
            }])
            result = build_card_scores_index.build_index(root)["sets"]["TDM"]
            self.assertEqual(result["environmentReconciledObserved"], {"spg-printing": observed})
            self.assertEqual(result["environmentReconciliation"]["candidateRecordCount"], 1)
            self.assertEqual(result["environmentReconciliation"]["joinedRecordCount"], 1)
            self.assertEqual(result["environmentReconciliation"]["unresolvedRecordCount"], 0)

    def test_joins_older_unmatched_face_names_by_unique_manifest_oracle_identity(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            self.write_artifact(root, code="SOS", cards=[
                {"printingID": "sos-printing", "oracleID": "sos-oracle", "observed": None}
            ])
            self.write_environment(root, "SOS", "SOA", ["soa-printing"], ["soa-oracle"])
            self.write_companion_catalog(root, "SOA", [{
                "id": "soa-printing", "oracle_id": "soa-oracle",
                "name": "Front Face // Back Face",
                "card_faces": [{"name": "Front Face"}, {"name": "Back Face"}]
            }])
            observed = {"cardName": "Front Face", "regularizedGIHWinRate": 0.58}
            self.write_reconciliation(root, "SOS", [{
                "cardName": "Front Face", "status": "unmatched", "metrics": observed
            }])
            result = build_card_scores_index.build_index(root)["sets"]["SOS"]
            self.assertEqual(result["environmentReconciledObserved"], {"soa-printing": observed})

    def test_does_not_join_printings_outside_confirmed_membership(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            self.write_artifact(root, code="SOS", cards=[
                {"printingID": "sos-printing", "oracleID": "sos-oracle", "observed": None}
            ])
            self.write_environment(root, "SOS", "SOA", ["eligible-printing"], ["eligible-oracle"])
            self.write_companion_catalog(root, "SOA", [
                {"id": "eligible-printing", "oracle_id": "eligible-oracle", "name": "Allowed Name"},
                {"id": "not-eligible", "oracle_id": "other-oracle", "name": "Excluded Name"}
            ])
            self.write_reconciliation(root, "SOS", [
                {"cardName": "Allowed Name", "status": "unmatched", "metrics": {"value": 1}},
                {"cardName": "Excluded Name", "status": "unmatched", "metrics": {"value": 2}}
            ])
            result = build_card_scores_index.build_index(root)["sets"]["SOS"]
            self.assertEqual(result["environmentReconciledObserved"], {"eligible-printing": {"value": 1}})
            self.assertEqual(result["environmentReconciliation"]["candidateRecordCount"], 2)
            self.assertEqual(result["environmentReconciliation"]["joinedRecordCount"], 1)
            self.assertEqual(result["environmentReconciliation"]["unresolvedRecordCount"], 1)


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
