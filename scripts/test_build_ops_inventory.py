import json
import sys
import tempfile
import unittest
from unittest.mock import patch
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import build_ops_inventory

class OpsInventoryTests(unittest.TestCase):
    def test_synergy_spec_requires_complete_schema_and_human_review(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            spec_dir = root / "website/data/archetype-synergy"
            spec_dir.mkdir(parents=True)
            spec_path = spec_dir / "ABC.json"
            spec_path.write_text(json.dumps({
                "schema_version": 2, "policy_bundle_version": "1.0.0", "set_code": "ABC", "review_status": "needs_review",
                "evaluation_contract": {"purpose": "test", "positive_credit": "only when connected",
                    "downside": "record costs", "modality": "alternatives are separate",
                    "evidence": "use sources", "missing_data": "unknown, not zero", "scope": "set-specific"},
                "policy_contract": {"engine": "urzas-oculus-archetype-synergy-policy",
                    "engine_version": "1.0.0", "watermark_policy": {"scoring_effect": 0},
                    "text_normalization": {"strip_parenthetical_reminder_text": True}},
                "validation_audit": {"source_file": "fixture.json", "card_count": 1,
                    "archetypes": {"example": {"example": {"matched_card_count": 1}}}},
                "archetypes": [{"name": "Example", "archetype_id": "example",
                    "policy_assessment": {"coverage_status": "enabler_only"}, "strategy_basis": "plan",
                    "positive_enablers": "enabler", "positive_payoffs": "payoff",
                    "interaction": "enabler supplies the state checked by payoff",
                    "downside_and_constraints": "cost", "modality_rule": "alternatives",
                    "scoring_policy": {"engine": "urzas-oculus-archetype-synergy-policy",
                        "signals": [{"id": "example", "role": "enabler", "points": 1,
                            "selector": {"field": "oracle_text", "op": "contains", "value": "draw"},
                            "rationale": "test"}],
                        "role_caps": {"enabler": 2, "payoff": 2, "bridge": 1, "support": 1},
                        "score_bands": [{"min_points": 0, "max_points": 99, "score": 1}],
                        "modal_policy": {"aggregation": "best_legal_mode_selection", "selection_rules": [{"header_contains": "choose one", "min_modes": 1, "max_modes": 1}, {"header_contains": "choose two", "min_modes": 2, "max_modes": 2}, {"default": {"min_modes": 1, "max_modes": 1}}]}}}],
            }))
            status = build_ops_inventory.archetype_synergy_spec_status(root, "ABC")
            self.assertEqual(status["status"], "needs_review")
            self.assertEqual(status["archetype_count"], 1)
            spec = json.loads(spec_path.read_text())
            spec["review_status"] = "reviewed"
            spec_path.write_text(json.dumps(spec))
            self.assertEqual(build_ops_inventory.archetype_synergy_spec_status(root, "ABC")["status"], "reviewed")
            spec["archetypes"][0]["positive_payoffs"] = ""
            spec_path.write_text(json.dumps(spec))
            self.assertEqual(build_ops_inventory.archetype_synergy_spec_status(root, "ABC")["status"], "invalid")

    def test_enriches_set_status_from_local_artifacts(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            manifest_dir = root / "website/static/data/sets/TRK"
            (manifest_dir / "scryfall").mkdir(parents=True)
            (manifest_dir / "manifest.json").write_text(json.dumps({
                "generated_at": "2026-11-23T12:00:00Z",
                "status": {"scryfall": "acquired", "17lands": "not_yet_published"}
            }))
            (manifest_dir / "scryfall/trk-cards.json").write_text("{}")
            archetype_dir = root / "scripts/data"
            archetype_dir.mkdir(parents=True)
            (archetype_dir / "reviewed_archetypes.json").write_text(json.dumps({
                "sets": {"TRK": {"source_url": "https://magic.wizards.com/en/news/feature/star-trek-prerelease-guide",
                    "overview_image": {"source_url": "https://media.wizards.com/example.jpg"}}}
            }))
            report = {"sets": [{"code": "TRK", "name": "Star Trek", "icon_svg_uri": "https://svgs.scryfall.io/sets/trk.svg", "17lands": []}]}
            result = build_ops_inventory.build_inventory(root, report, runs=[])
            item = result["sets"][0]
            self.assertEqual(item["acquisition"]["status"], "acquired")
            self.assertEqual(item["icon_svg_uri"], "https://svgs.scryfall.io/sets/trk.svg")
            self.assertTrue(item["acquisition"]["card_file_present"])
            self.assertEqual(item["archetype_image"]["status"], "present")
            self.assertEqual(item["wizards_guide"]["status"], "found_in_reviewed_catalog")
            self.assertEqual(item["prediction"]["status"], "not_generated")
            self.assertEqual(result["workflow_runs"], [])

    def test_uses_preliminary_page_evidence_and_manifest_card_count(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            set_root = root / "website/static/data/sets/TRK"
            (set_root / "scryfall").mkdir(parents=True)
            (set_root / "wizards").mkdir()
            (set_root / "manifest.json").write_text(json.dumps({
                "generated_at": "2026-11-23T12:00:00Z",
                "status": {"scryfall": "acquired"},
                "files": [{"path": "scryfall/trk-cards.json", "records": 311}]
            }))
            (set_root / "scryfall/trk-cards.json").write_text("{}")
            (set_root / "wizards/guide-evidence.json").write_text(json.dumps({
                "source_url": "https://magic.wizards.com/en/news/feature/star-trek-prerelease-guide",
                "overview_images": [{"url": "https://media.wizards.com/example.jpg"}]
            }))
            page = root / "website/content/archetypes/trk"
            page.mkdir(parents=True)
            (page / "_index.md").write_text(
                '---\ncontent_status: "preliminary"\nevidence_path: "static/data/sets/TRK/wizards/guide-evidence.json"\n---\n')
            report = {"sets": [{"code": "TRK", "name": "Star Trek", "17lands": []}]}
            item = build_ops_inventory.build_inventory(root, report, runs=[])["sets"][0]
            self.assertEqual(item["acquisition"]["card_record_count"], 311)
            self.assertEqual(item["archetype_page"]["status"], "published")
            self.assertEqual(item["archetype_page"]["content_status"], "preliminary")
            self.assertEqual(item["card_explorer"]["status"], "missing")
            self.assertIsNone(item["card_explorer"]["url"])
            self.assertEqual(item["archetype_image"]["status"], "present")
            self.assertEqual(item["wizards_guide"]["status"], "found_in_acquisition_evidence")


    def test_reads_acquired_guide_evidence_directly_from_set_manifest(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            set_root = root / "website/static/data/sets/SOS"
            (set_root / "scryfall").mkdir(parents=True)
            (set_root / "wizards").mkdir()
            (set_root / "manifest.json").write_text(json.dumps({
                "generated_at": "2026-12-04T00:35:01Z",
                "set_name": "Secrets of Strixhaven",
                "status": {"scryfall": "acquired", "17lands": "acquired", "wizards": "evidence_acquired_unreviewed"},
                "wizards_guide": {"url": "https://magic.wizards.com/en/news/feature/secrets-of-strixhaven-prerelease-guide"},
                "files": [{"path": "scryfall/sos-cards.json", "records": 271}]
            }))
            (set_root / "scryfall/sos-cards.json").write_text("{}")
            (set_root / "wizards/guide-evidence.json").write_text(json.dumps({
                "source_url": "https://magic.wizards.com/en/news/feature/secrets-of-strixhaven-prerelease-guide",
                "article_title": "Secrets of Strixhaven Prerelease Guide",
                "review_status": "source_evidence_only_not_reviewed",
                "overview_images": [{"url": "https://media.wizards.com/example.jpg"}]
            }))
            report = {"sets": [{"code": "SOS", "name": "Secrets of Strixhaven", "17lands": []}]}
            item = build_ops_inventory.build_inventory(root, report, runs=[])["sets"][0]
            self.assertEqual(item["wizards_guide"]["status"], "found_in_acquisition_evidence")
            self.assertEqual(item["wizards_guide"]["url"], "https://magic.wizards.com/en/news/feature/secrets-of-strixhaven-prerelease-guide")
            self.assertEqual(item["archetype_image"]["status"], "present")
            self.assertEqual(item["next_step"]["label"], "Review archetype logic")
            self.assertEqual(item["next_step"]["url"], "/ops/")
            self.assertEqual(item["next_step"]["link_label"], "Review set details")


    def test_routes_sos_to_metrics_publication_after_pipeline_support_is_added(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            set_root = root / "website/static/data/sets/SOS"
            (set_root / "scryfall").mkdir(parents=True)
            (set_root / "manifest.json").write_text(json.dumps({
                "generated_at": "2026-12-04T00:35:01Z",
                "status": {"scryfall": "acquired"},
                "files": [{"path": "scryfall/sos-cards.json", "records": 271}]
            }))
            (set_root / "scryfall/sos-cards.json").write_text("{}")
            archetypes = root / "scripts/data"
            archetypes.mkdir(parents=True)
            (archetypes / "reviewed_archetypes.json").write_text(json.dumps({
                "sets": {"SOS": {"source_url": "https://magic.wizards.com/en/news/feature/secrets-of-strixhaven-prerelease-guide"}}
            }))
            (archetypes / "reviewed_cards.json").write_text(json.dumps({"sets": {"SOS": {"cards": []}}}))
            event_root = root / "website/static/data/17lands/SOS/PremierDraft"
            event_root.mkdir(parents=True)
            (event_root / "manifest.json").write_text(json.dumps({
                "set_code": "SOS", "event_type": "PremierDraft",
                "archives": {
                    "draft": {"url": "https://example.test/draft.csv.gz", "bytes": 100, "sha256": "a", "gzip_valid": True},
                    "game": {"url": "https://example.test/game.csv.gz", "bytes": 100, "sha256": "b", "gzip_valid": True}
                }
            }))
            synergy = root / "website/data/archetype-synergy"
            synergy.mkdir(parents=True)
            (synergy / "SOS.json").write_text(json.dumps({
                "schema_version": 2, "policy_bundle_version": "1.0.0", "set_code": "SOS", "review_status": "reviewed",
                "evaluation_contract": {"purpose": "test", "positive_credit": "only when connected",
                    "downside": "record costs", "modality": "alternatives are separate",
                    "evidence": "use sources", "missing_data": "unknown, not zero", "scope": "set-specific"},
                "policy_contract": {"engine": "urzas-oculus-archetype-synergy-policy",
                    "engine_version": "1.0.0", "watermark_policy": {"scoring_effect": 0},
                    "text_normalization": {"strip_parenthetical_reminder_text": True}},
                "validation_audit": {"source_file": "fixture.json", "card_count": 1,
                    "archetypes": {"silverquill": {"example": {"matched_card_count": 1}}}},
                "archetypes": [{"name": "Silverquill", "archetype_id": "silverquill",
                    "policy_assessment": {"coverage_status": "enabler_only"}, "strategy_basis": "target creatures",
                    "positive_enablers": "targeting spells", "positive_payoffs": "repartee triggers",
                    "interaction": "the spell targets a creature and triggers repartee",
                    "downside_and_constraints": "target restrictions", "modality_rule": "alternatives",
                    "scoring_policy": {"engine": "urzas-oculus-archetype-synergy-policy",
                        "signals": [{"id": "example", "role": "enabler", "points": 1,
                            "selector": {"field": "oracle_text", "op": "contains", "value": "target"},
                            "rationale": "test"}],
                        "role_caps": {"enabler": 2, "payoff": 2, "bridge": 1, "support": 1},
                        "score_bands": [{"min_points": 0, "max_points": 99, "score": 1}],
                        "modal_policy": {"aggregation": "best_legal_mode_selection", "selection_rules": [{"default": {"min_modes": 1, "max_modes": 1}}]}}}],
            }))
            page = root / "website/content/archetypes/sos"
            page.mkdir(parents=True)
            (page / "_index.md").write_text("---\ncontent_status: \"reviewed\"\n---\n")
            card_pages = root / "website/content/cards"
            card_pages.mkdir(parents=True)
            (card_pages / "sos.md").write_text("---\nset_code: \"SOS\"\n---\n")
            report = {"sets": [{"code": "SOS", "name": "Secrets of Strixhaven", "17lands": []}]}
            item = build_ops_inventory.build_inventory(root, report, runs=[])["sets"][0]
            self.assertEqual(item["next_step"]["label"], "Publish canonical card metrics")
            self.assertIn("import retained public archives", item["next_step"]["detail"])
            self.assertIn("publish-card-metrics.yml", item["next_step"]["url"])
            self.assertEqual(item["next_step"]["link_label"], "Open metrics workflow")


    def test_confirmed_environment_with_only_covered_candidates_is_not_review_required(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            reconciliation = root / "website/static/data/reconciliation/SOS"
            reconciliation.mkdir(parents=True)
            (reconciliation / "current.json").write_text(json.dumps({
                "generatedAt": "2026-12-05T00:00:00Z",
                "summary": {"metricRecordCount": 10, "identityResolvedCount": 0,
                            "unmatchedCount": 2, "ambiguousCount": 0},
                "records": [
                    {"cardName": "Abrade", "status": "unmatched"},
                    {"cardName": "Big Score", "status": "unmatched"}
                ]
            }))
            environment = root / "website/static/data/draft-environments/SOS"
            environment.mkdir(parents=True)
            (environment / "current.json").write_text(json.dumps({
                "artifactType": "urzas-oculus-draft-environment",
                "primarySetCode": "SOS", "setCodes": ["SOS", "SOA", "SPG"],
                "generatedAt": "2026-12-05T00:00:00Z",
                "cardMembership": {
                    "SOA": {"matchedCardNames": ["Abrade", "Big Score"]},
                    "SPG": {"matchedCardNames": []}
                }
            }))
            result = build_ops_inventory.draft_environment_status(root, {"code": "SOS"}, {
                "status": "candidates_covered_by_confirmed_environment",
                "candidateSetCodes": [],
                "coveredCandidateSetCodes": [{"code": "SOC", "matchingCardCount": 2}]
            })
            self.assertEqual(result["status"], "confirmed")
            self.assertEqual(result["unconfirmed_candidate_set_codes"], [])
            self.assertEqual(result["covered_candidate_set_codes"][0]["code"], "SOC")
            self.assertIn("no additional expansion is indicated", result["note"])

    def test_missing_card_explorer_route_is_not_confused_with_metrics_publication(self):
        item = {
            "code": "TLA",
            "acquisition": {"card_file_present": True},
            "wizards_guide": {"status": "found_in_reviewed_catalog"},
            "archetype_page": {"status": "published"},
            "reviewed_content": {"status": "reviewed"},
            "card_explorer": {"status": "missing", "url": None},
            "17lands": [],
            "metrics_publication": {"state": "current", "predictive_status": "available"},
            "prediction": {"artifacts": ["website/static/data/metrics/TLA/current.json"]},
        }
        next_step = build_ops_inventory.recommended_next_step(item)
        self.assertEqual(next_step["label"], "Build Card Explorer route")
        self.assertEqual(next_step["url"], build_ops_inventory.BUILD_SET_PAGE_WORKFLOW)
        self.assertEqual(next_step["link_label"], "Generate Card Explorer")

    def test_routes_new_predictive_only_set_to_dynamic_metrics_workflow(self):
        item = {
            "code": "TLA",
            "acquisition": {"card_file_present": True},
            "wizards_guide": {"status": "found_in_reviewed_catalog"},
            "archetype_page": {"status": "published"},
            "reviewed_content": {"status": "reviewed"},
            "17lands": [],
            "metrics_publication": {"state": "not_yet_eligible", "predictive_status": "missing"},
            "prediction": {"artifacts": []},
        }
        next_step = build_ops_inventory.recommended_next_step(item)
        self.assertEqual(next_step["label"], "Generate predictive baseline")
        self.assertEqual(next_step["url"], build_ops_inventory.METRICS_WORKFLOW)
        self.assertEqual(next_step["link_label"], "Open metrics workflow")

    def test_prerelease_search_fallback_uses_search_engine_not_broken_wizards_route(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            report = {"sets": [{"code": "ZZZ", "name": "Unknown Set", "17lands": []}]}
            item = build_ops_inventory.build_inventory(root, report, runs=[])["sets"][0]
            self.assertEqual(item["wizards_guide"]["status"], "search_available")
            self.assertIn("google.com/search", item["wizards_guide"]["url"])
            self.assertNotIn("magic.wizards.com/en/search", item["wizards_guide"]["url"])
            self.assertEqual(item["next_step"]["label"], "Acquire source data")

    def test_missing_sources_are_explicit_not_success(self):
        with tempfile.TemporaryDirectory() as directory:
            result = build_ops_inventory.build_inventory(directory,
                {"sets": [{"code": "ZZZ", "name": "Unknown", "17lands": []}]}, runs=[])
            item = result["sets"][0]
            self.assertEqual(item["acquisition"]["status"], "not_run")
            self.assertFalse(item["acquisition"]["card_file_present"])
            self.assertEqual(item["archetype_image"]["status"], "missing")
            self.assertEqual(item["prediction"]["status"], "not_generated")
            self.assertEqual(item["wizards_guide"]["status"], "search_available")

    def test_recommends_refresh_when_public_listing_is_newer_than_local_acquisition(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            set_root = root / "website/static/data/sets/TRK"
            set_root.mkdir(parents=True)
            (set_root / "manifest.json").write_text(json.dumps({
                "generated_at": "2026-11-01T12:00:00Z",
                "event_type": "PremierDraft",
                "status": {"scryfall": "acquired"}
            }))
            local_dir = root / "website/static/data/17lands/TRK/PremierDraft"
            local_dir.mkdir(parents=True)
            (local_dir / "draft.csv.gz").write_bytes(b"fixture")
            report = {"sets": [{"code": "TRK", "name": "Star Trek", "17lands": [{
                "event_type": "PremierDraft", "last_updated": "2026-11-20",
                "archives": {"draft": "https://example.test/draft.csv.gz"}
            }]}]}
            result = build_ops_inventory.build_inventory(root, report, runs=[])
            event = result["sets"][0]["17lands"][0]
            self.assertTrue(event["refresh_recommended"])
            self.assertEqual(event["refresh_reason"], "no retained acquisition manifest")
            self.assertEqual(event["days_since_update"], (build_ops_inventory.datetime.now(build_ops_inventory.timezone.utc).date() - build_ops_inventory.date(2026, 11, 20)).days)


    def test_merges_retained_17lands_manifest_when_catalog_is_unavailable(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            event_root = root / "website/static/data/17lands/HOB/PremierDraft"
            event_root.mkdir(parents=True)
            (event_root / "manifest.json").write_text(json.dumps({
                "set_code": "HOB", "event_type": "PremierDraft",
                "generated_at": "2026-11-24T22:08:22Z",
                "archives": {
                    "draft": {"url": "https://example.test/draft.csv.gz", "bytes": 100,
                              "sha256": "abc", "physical_lines": 20, "gzip_valid": True},
                    "game": {"url": "https://example.test/game.csv.gz", "bytes": 200,
                             "sha256": "def", "physical_lines": 30, "gzip_valid": True}
                },
                "archive_retention": "ci_ephemeral_not_committed_or_published"
            }))
            report = {"source_status": {"17lands": {"status": "unavailable"}},
                      "sets": [{"code": "HOB", "name": "The Hobbit", "released_at": "2026-08-30", "17lands": []}]}
            item = build_ops_inventory.build_inventory(root, report, runs=[])["sets"][0]
            self.assertEqual([e["event_type"] for e in item["17lands"]], ["PremierDraft"])
            event = item["17lands"][0]
            self.assertEqual(event["provenance_archive_count"], 2)
            self.assertEqual(event["local_raw_archive_count"], 0)
            self.assertFalse(event["refresh_recommended"])
            self.assertEqual(event["processed_data"]["status"], "not_generated")
            self.assertEqual(item["processed_data"]["status"], "not_generated")
            self.assertEqual(item["17lands_status"], "catalog_unavailable_acquisition_retained")
            self.assertEqual(item["17lands_expectation"]["status"], "acquired_both")
            self.assertEqual(item["17lands_expectation"]["local_acquired_at"], "2026-11-24T22:08:22Z")

    def test_processed_data_requires_manifest_and_valid_declared_json(self):
        with tempfile.TemporaryDirectory() as directory:
            event_root = Path(directory) / "PremierDraft"
            event_root.mkdir()
            self.assertEqual(build_ops_inventory.processed_data_status(event_root)["status"],
                             "not_generated")
            processed = event_root / "processed"
            processed.mkdir()
            (processed / "summary.json").write_text('{"rows": 12}')
            (processed / "manifest.json").write_text(json.dumps({
                "schema_version": 1, "artifacts": [{"path": "processed/summary.json", "records": 12}]
            }))
            status = build_ops_inventory.processed_data_status(event_root)
            self.assertEqual(status["status"], "available")
            self.assertEqual(status["artifact_count"], 1)
            (processed / "manifest.json").write_text(json.dumps({
                "schema_version": 1, "artifacts": [{"path": "processed/missing.json"}]
            }))
            status = build_ops_inventory.processed_data_status(event_root)
            self.assertEqual(status["status"], "invalid")
            self.assertEqual(status["artifact_count"], 0)
            self.assertTrue(status["invalid_artifacts"])

    def test_unavailable_catalog_without_acquisition_is_not_not_applicable(self):
        with tempfile.TemporaryDirectory() as directory:
            report = {"source_status": {"17lands": {"status": "unavailable"}},
                      "sets": [{"code": "ZZZ", "name": "Unknown", "17lands": []}]}
            item = build_ops_inventory.build_inventory(directory, report, runs=[])["sets"][0]
            self.assertEqual(item["processed_data"]["status"], "not_checked")
            self.assertNotEqual(item["processed_data"]["status"], "not_applicable")

    def test_metrics_publication_states_distinguish_unavailable_and_unimported(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            not_eligible = build_ops_inventory.metrics_publication_status(root, "TRK")
            self.assertEqual(not_eligible["state"], "not_yet_eligible")
            event = root / "website/static/data/17lands/HOB/PremierDraft"
            event.mkdir(parents=True)
            (event / "manifest.json").write_text(json.dumps({
                "generated_at": "2026-11-24T12:00:00Z",
                "archives": {
                    "game": {"url": "https://example.test/game.csv.gz", "sha256": "a" * 64, "gzip_valid": True, "bytes": 10},
                    "draft": {"url": "https://example.test/draft.csv.gz", "sha256": "b" * 64, "gzip_valid": True, "bytes": 20}
                }
            }))
            unimported = build_ops_inventory.metrics_publication_status(root, "HOB")
            self.assertEqual(unimported["state"], "missing")
            self.assertEqual(unimported["observed_status"], "not_imported")
            self.assertEqual(unimported["archive_count"], 2)

    def test_metrics_publication_reports_current_provenance_and_coverage(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            path = root / "website/static/data/metrics/ECL/current.json"
            path.parent.mkdir(parents=True)
            artifact = {
                "schemaVersion": 1, "artifactType": "urzas-oculus-card-metrics",
                "generatedAt": "2026-12-01T12:00:00Z", "set": {"code": "ECL", "cardCount": 1},
                "predictive": {"runID": "run-1", "modelVersion": "rules-1", "cutoff": "2026-11-01T00:00:00Z"},
                "observed": {"snapshotID": "snapshot-1", "scope": {"eventType": "PremierDraft", "userGroup": "all"},
                             "manifest": {"coverage": {"metricsWithGIHSample": 42, "metricsWithDraftSample": 39, "metricsWithoutGIHSample": 0, "metricsWithoutDraftSample": 0}}},
                "cards": [{"printingID": "p1", "observed": {}}, {"printingID": "p2", "observed": None}]
            }
            path.write_text(json.dumps(artifact))
            status = build_ops_inventory.metrics_publication_status(root, "ECL")
            self.assertEqual(status["state"], "current")
            self.assertEqual(status["predictive_run_id"], "run-1")
            self.assertEqual(status["observed_snapshot_id"], "snapshot-1")
            self.assertEqual(status["observed_card_count"], 1)
            self.assertEqual(status["sample_coverage"]["metricsWithGIHSample"], 42)

    def test_canonical_metrics_artifact_counts_as_predictive_baseline(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            set_root = root / "website/static/data/sets/TRK"
            (set_root / "scryfall").mkdir(parents=True)
            (set_root / "manifest.json").write_text(json.dumps({
                "generated_at": "2026-12-02T20:32:20Z",
                "status": {"scryfall": "acquired"},
                "files": [{"path": "scryfall/trk-cards.json", "records": 311}]
            }))
            (set_root / "scryfall/trk-cards.json").write_text("{}")
            metrics_path = root / "website/static/data/metrics/TRK/current.json"
            metrics_path.parent.mkdir(parents=True)
            metrics_path.write_text(json.dumps({
                "schemaVersion": 1,
                "artifactType": "urzas-oculus-card-metrics",
                "generatedAt": "2026-12-02T20:32:20Z",
                "set": {"code": "TRK", "cardCount": 311},
                "predictive": {"runID": "run-1", "modelVersion": "predictive-rules-0.1.0"},
                "observed": None,
                "cards": []
            }))
            catalogs = root / "scripts/data"
            catalogs.mkdir(parents=True)
            (catalogs / "reviewed_archetypes.json").write_text(json.dumps({"sets": {"TRK": {"source_url": "https://magic.wizards.com/en/news/feature/star-trek-prerelease-guide"}}}))
            (catalogs / "reviewed_cards.json").write_text(json.dumps({"sets": {"TRK": {"cards": []}}}))
            page = root / "website/content/archetypes/trk"
            page.mkdir(parents=True)
            (page / "_index.md").write_text('---\ncontent_status: "reviewed"\nsource_url: "https://magic.wizards.com/en/news/feature/star-trek-prerelease-guide"\n---\n')
            card_pages = root / "website/content/cards"
            card_pages.mkdir(parents=True)
            (card_pages / "trk.md").write_text('---\nset_code: "TRK"\n---\n')
            report = {"sets": [{"code": "TRK", "name": "Star Trek", "17lands": []}]}
            with patch.dict(build_ops_inventory.SET_TAXONOMY, {"TRK": {"Spacecraft": "WU"}}):
                item = build_ops_inventory.build_inventory(root, report, runs=[])["sets"][0]
            self.assertEqual(item["metrics_publication"]["predictive_status"], "available")
            self.assertEqual(item["prediction"]["status"], "available")
            self.assertEqual(item["prediction"]["source"], "canonical_metrics")
            self.assertEqual(item["prediction"]["artifacts"],
                ["website/static/data/metrics/TRK/current.json"])
            self.assertNotEqual(item["next_step"]["label"], "Generate predictive baseline")
            self.assertEqual(item["next_step"]["label"], "Review archetype logic")

    def test_missing_archetype_page_points_to_build_set_page_workflow(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            set_root = root / "website/static/data/sets/SOS"
            (set_root / "scryfall").mkdir(parents=True)
            (set_root / "wizards").mkdir()
            (set_root / "manifest.json").write_text(json.dumps({
                "set_code": "SOS", "set_name": "Secrets of Strixhaven",
                "generated_at": "2026-12-04T00:35:01Z",
                "status": {"scryfall": "acquired", "wizards": "evidence_acquired_unreviewed"},
                "files": [{"path": "scryfall/sos-cards.json", "records": 271}]
            }))
            (set_root / "scryfall/sos-cards.json").write_text('{"cards": []}')
            (set_root / "wizards/guide-evidence.json").write_text(json.dumps({
                "set_code": "SOS",
                "source_url": "https://magic.wizards.com/en/news/feature/secrets-of-strixhaven-prerelease-guide",
                "review_status": "source_evidence_only_not_reviewed",
                "overview_images": [{"url": "https://media.wizards.com/example.jpg"}]
            }))
            report = {"sets": [{"code": "SOS", "name": "Secrets of Strixhaven", "17lands": []}]}
            item = build_ops_inventory.build_inventory(root, report, runs=[])["sets"][0]
            self.assertEqual(item["archetype_page"]["status"], "missing")
            self.assertEqual(item["next_step"]["label"], "Review archetype logic")
            self.assertEqual(item["next_step"]["url"], "/ops/")
            self.assertEqual(item["next_step"]["link_label"], "Review set details")

    def test_inventory_refresh_timestamp_is_distinct_from_discovery_timestamp(self):
        with tempfile.TemporaryDirectory() as directory:
            discovery_time = "2026-12-04T00:35:16Z"
            report = build_ops_inventory.build_inventory(
                directory,
                {"generated_at": discovery_time, "sets": []},
                runs=[]
            )
            self.assertEqual(report["discovery_generated_at"], discovery_time)
            self.assertNotEqual(report["generated_at"], discovery_time)
            refreshed = build_ops_inventory.datetime.fromisoformat(
                report["generated_at"].replace("Z", "+00:00")
            )
            self.assertIsNotNone(refreshed.tzinfo)

    def test_inventory_output_is_valid_json_with_real_trailing_newline(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "inventory.json"
            payload = {"schema_version": 3, "sets": []}
            build_ops_inventory.write_inventory(output, payload)
            raw = output.read_text(encoding="utf-8")
            self.assertTrue(raw.endswith("\n"))
            self.assertFalse(raw.endswith(chr(92) + "n"))
            self.assertEqual(json.loads(raw), payload)

    def test_recommends_integration_before_building_a_new_set(self):
        item = {
            "code": "SOS",
            "acquisition": {"card_file_present": True},
            "wizards_guide": {"status": "found_in_acquisition_evidence"},
            "reviewed_content": {"archetypes": "missing", "card_relationships": "missing", "status": "missing"},
            "archetype_page": {"status": "missing"},
            "card_explorer": {"status": "missing"},
            "17lands": [],
            "metrics_publication": {"state": "not_yet_eligible"}
        }
        next_step = build_ops_inventory.recommended_next_step(item)
        self.assertEqual(next_step["label"], "Review archetype logic")
        self.assertEqual(next_step["link_label"], "Review set details")

    def test_reviewed_content_gate_is_visible_before_page_generation(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            set_root = root / "website/static/data/sets/SOS"
            (set_root / "scryfall").mkdir(parents=True)
            (set_root / "manifest.json").write_text(json.dumps({
                "set_code": "SOS", "status": {"scryfall": "acquired"}
            }))
            (set_root / "scryfall/sos-cards.json").write_text('{"cards": [{"name": "Sample"}]}')
            catalog = root / "scripts/data"
            catalog.mkdir(parents=True)
            (catalog / "reviewed_archetypes.json").write_text(json.dumps({
                "sets": {"SOS": {"source_url": "https://example.test/guide"}}
            }))
            (catalog / "reviewed_cards.json").write_text(json.dumps({
                "sets": {"SOS": {"cards": []}}
            }))
            synergy_dir = root / "website/data/archetype-synergy"
            synergy_dir.mkdir(parents=True)
            (synergy_dir / "SOS.json").write_text(json.dumps({
                "schema_version": 2, "policy_bundle_version": "1.0.0", "set_code": "SOS", "review_status": "reviewed",
                "evaluation_contract": {"purpose": "test", "positive_credit": "only when connected",
                    "downside": "record costs", "modality": "alternatives are separate",
                    "evidence": "use sources", "missing_data": "unknown, not zero", "scope": "set-specific"},
                "policy_contract": {"engine": "urzas-oculus-archetype-synergy-policy", "engine_version": "1.0.0",
                    "text_normalization": {"strip_parenthetical_reminder_text": True}, "watermark_policy": {"scoring_effect": 0}},
                "validation_audit": {"source_file": "fixture.json", "card_count": 10,
                    "archetypes": {"example": {"example": {"matched_card_count": 1}}}},
                "archetypes": [{"name": "Example", "archetype_id": "example",
                    "policy_assessment": {"coverage_status": "enabler_only"},
                    "strategy_basis": "plan", "positive_enablers": "enabler", "positive_payoffs": "payoff",
                    "interaction": "enabler supplies state checked by payoff",
                    "downside_and_constraints": "cost", "modality_rule": "alternatives",
                    "scoring_policy": {"engine": "urzas-oculus-archetype-synergy-policy",
                        "signals": [{"id": "example", "role": "enabler", "points": 1,
                            "selector": {"field": "oracle_text", "op": "contains", "value": "target"},
                            "rationale": "test"}],
                        "role_caps": {"enabler": 2, "payoff": 2, "bridge": 1, "support": 1},
                        "score_bands": [{"min_points": 0, "max_points": 0, "score": 1}],
                        "modal_policy": {"aggregation": "best_legal_mode_selection", "selection_rules": [{"default": {"min_modes": 1, "max_modes": 1}}]}}}],
            }))
            report = {"sets": [{"code": "SOS", "name": "Example", "17lands": []}]}
            item = build_ops_inventory.build_inventory(root, report, runs=[])["sets"][0]
            self.assertEqual(item["reviewed_content"]["status"], "reviewed")
            self.assertEqual(item["archetype_page"]["status"], "missing")
            self.assertEqual(item["archetype_page"]["content_status"], "reviewed")

    def test_completed_review_flags_are_independent_of_policy_validation(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            set_root = root / "website/static/data/sets/SOS"
            (set_root / "scryfall").mkdir(parents=True)
            (set_root / "manifest.json").write_text(json.dumps({
                "set_code": "SOS", "status": {"scryfall": "acquired"}
            }))
            (set_root / "scryfall/sos-cards.json").write_text('{"cards": [{"name": "Sample"}]}')
            page = root / "website/content/archetypes/sos"
            page.mkdir(parents=True)
            (page / "_index.md").write_text(
                '---\\ncontent_status: "reviewed"\\narchetype_review_status: "reviewed"\\n'
                'detection_review_status: "reviewed"\\n---\\n', encoding="utf-8")
            synergy = root / "website/data/archetype-synergy"
            synergy.mkdir(parents=True)
            (synergy / "SOS.json").write_text(json.dumps({
                "schema_version": 2, "set_code": "SOS", "review_status": "reviewed"
            }))
            report = {"sets": [{"code": "SOS", "name": "Example", "17lands": []}]}
            item = build_ops_inventory.build_inventory(root, report, runs=[])["sets"][0]
            self.assertEqual(item["reviewed_content"]["archetypes"], "reviewed")
            self.assertEqual(item["reviewed_content"]["detection_review"], "reviewed")
            self.assertEqual(item["reviewed_content"]["status"], "reviewed")
            self.assertEqual(item["reviewed_content"]["synergy_spec"], "invalid")
            self.assertEqual(item["synergy_spec"]["review_status"], "reviewed")

    def test_reviewed_content_gate_stays_blocked_until_both_catalogs_exist(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            catalog = root / "scripts/data"
            catalog.mkdir(parents=True)
            (catalog / "reviewed_archetypes.json").write_text(json.dumps({
                "sets": {"SOS": {"source_url": "https://example.test/guide"}}
            }))
            report = {"sets": [{"code": "SOS", "name": "Example", "17lands": []}]}
            item = build_ops_inventory.build_inventory(root, report, runs=[])["sets"][0]
            self.assertEqual(item["reviewed_content"]["archetypes"], "reviewed")
            self.assertEqual(item["reviewed_content"]["card_relationships"], "not_curated")
            self.assertEqual(item["reviewed_content"]["status"], "needs_review")

    def test_workflow_estimates_use_successful_action_runs_only(self):
        estimates = build_ops_inventory.workflow_duration_estimates([
            {"workflow": "publish-card-metrics.yml", "conclusion": "success", "duration_seconds": 3300},
            {"workflow": "publish-card-metrics.yml", "conclusion": "success", "duration_seconds": 3900},
            {"workflow": "publish-card-metrics.yml", "conclusion": "failure", "duration_seconds": 10},
            {"workflow": "acquire-set-data-bundle.yml", "conclusion": "cancelled", "duration_seconds": 8},
        ])
        self.assertEqual(estimates["publish-card-metrics.yml"]["median_seconds"], 3600)
        self.assertEqual(estimates["publish-card-metrics.yml"]["sample_count"], 2)
        self.assertNotIn("acquire-set-data-bundle.yml", estimates)

    def test_ops_reports_reconciliation_gaps_and_candidate_codes(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            recon = root / "website/static/data/reconciliation/SOS"
            recon.mkdir(parents=True)
            (recon / "current.json").write_text(json.dumps({
                "artifactType": "urzas-oculus-17lands-reconciliation",
                "generatedAt": "2026-12-05T00:00:00Z",
                "summary": {"metricRecordCount": 10, "identityResolvedCount": 6,
                            "unmatchedCount": 4, "ambiguousCount": 0},
                "records": [],
            }))
            analysis = {"status": "candidate_codes_found", "candidateSetCodes": [{
                "code": "SPG", "name": "Special Guests", "matchingCardCount": 4,
                "matchingCardNames": ["Card A", "Card B", "Card C", "Card D"],
                "strength": "strong", "catalogAcquired": False,
            }]}
            report = {
                "generated_at": "2026-12-05T01:00:00Z",
                "sets": [{"code": "SOS", "name": "Secrets of Strixhaven",
                          "released_at": "2026-04-24", "age_days": 225,
                          "17lands": [], "17lands_candidates": {
                              "draft": {"status": "available", "checked_at": "2026-12-05T01:00:00Z"},
                              "game": {"status": "available", "checked_at": "2026-12-05T01:00:00Z"},
                          }, "17lands_initial_analysis": True}],
                "draft_environment_analysis": {"SOS": analysis},
            }
            item = build_ops_inventory.build_inventory(root, report, runs=[])["sets"][0]
            self.assertEqual(item["draft_environment"]["status"], "review_required")
            self.assertEqual(item["draft_environment"]["unmatched_count"], 4)
            self.assertEqual(item["draft_environment"]["unconfirmed_candidate_set_codes"][0]["code"], "SPG")
            self.assertEqual(item["next_step"]["label"], "Acquire source data")
            self.assertEqual(item["17lands_expectation"]["status"], "verified_both_available")
            self.assertEqual(item["17lands_expectation"]["draft_expected_at"], "2026-05-08")
            self.assertEqual(item["17lands_expectation"]["game_expected_at"], "2026-05-15")
            self.assertEqual(item["17lands_expectation"]["last_checked_at"], "2026-12-05T01:00:00Z")

    def test_environment_expansion_becomes_next_step_after_set_pipeline_is_complete(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            set_root = root / "website/static/data/sets/SOS"
            (set_root / "scryfall").mkdir(parents=True)
            (set_root / "manifest.json").write_text(json.dumps({
                "generated_at": "2026-12-04T00:00:00Z",
                "status": {"scryfall": "acquired"},
                "files": [{"path": "scryfall/sos-cards.json", "records": 10}],
            }))
            (set_root / "scryfall/sos-cards.json").write_text("[]")
            for name in ("reviewed_archetypes.json", "reviewed_cards.json"):
                path = root / "scripts/data" / name
                path.parent.mkdir(parents=True, exist_ok=True)
                entry = {"cards": []}
                if name == "reviewed_archetypes.json":
                    entry["source_url"] = "https://magic.wizards.com/en/news/feature/secrets-of-strixhaven-prerelease-guide"
                path.write_text(json.dumps({"sets": {"SOS": entry}}))
            synergy_dir = root / "website/data/archetype-synergy"
            synergy_dir.mkdir(parents=True)
            (synergy_dir / "SOS.json").write_text(json.dumps({
                "schema_version": 2, "policy_bundle_version": "1.0.0", "set_code": "SOS", "review_status": "reviewed",
                "evaluation_contract": {"purpose": "test", "positive_credit": "only when connected",
                    "downside": "record costs", "modality": "alternatives are separate",
                    "evidence": "use sources", "missing_data": "unknown, not zero", "scope": "set-specific"},
                "policy_contract": {"engine": "urzas-oculus-archetype-synergy-policy", "engine_version": "1.0.0",
                    "text_normalization": {"strip_parenthetical_reminder_text": True}, "watermark_policy": {"scoring_effect": 0}},
                "validation_audit": {"source_file": "fixture.json", "card_count": 10,
                    "archetypes": {"silverquill": {"example": {"matched_card_count": 1}}}},
                "archetypes": [{"name": "Silverquill", "archetype_id": "silverquill",
                    "policy_assessment": {"coverage_status": "enabler_only"},
                    "strategy_basis": "target creatures", "positive_enablers": "targeting spells", "positive_payoffs": "repartee triggers",
                    "interaction": "the spell targets a creature and triggers repartee",
                    "downside_and_constraints": "target restrictions", "modality_rule": "alternatives",
                    "scoring_policy": {"engine": "urzas-oculus-archetype-synergy-policy",
                        "signals": [{"id": "example", "role": "enabler", "points": 1,
                            "selector": {"field": "oracle_text", "op": "contains", "value": "target"},
                            "rationale": "test"}],
                        "role_caps": {"enabler": 2, "payoff": 2, "bridge": 1, "support": 1},
                        "score_bands": [{"min_points": 0, "max_points": 0, "score": 1}],
                        "modal_policy": {"aggregation": "best_legal_mode_selection", "selection_rules": [{"default": {"min_modes": 1, "max_modes": 1}}]}}}],
            }))
            page = root / "website/content/archetypes/sos"
            page.mkdir(parents=True)
            (page / "_index.md").write_text('---\ncontent_status: "reviewed"\nsource_url: "https://magic.wizards.com/en/news/feature/secrets-of-strixhaven-prerelease-guide"\n---\n')
            card_pages = root / "website/content/cards"
            card_pages.mkdir(parents=True)
            (card_pages / "sos.md").write_text("---\nset_code: SOS\n---\n")
            metrics = root / "website/static/data/metrics/SOS"
            metrics.mkdir(parents=True)
            (metrics / "current.json").write_text(json.dumps({
                "schemaVersion": 1, "artifactType": "urzas-oculus-card-metrics",
                "generatedAt": "2026-12-04T00:00:00Z",
                "set": {"code": "SOS", "cardCount": 10},
                "predictive": {"runID": "run-1"}, "observed": None, "cards": [],
            }))
            recon = root / "website/static/data/reconciliation/SOS"
            recon.mkdir(parents=True)
            (recon / "current.json").write_text(json.dumps({
                "generatedAt": "2026-12-05T00:00:00Z",
                "summary": {"metricRecordCount": 10, "identityResolvedCount": 6,
                            "unmatchedCount": 4, "ambiguousCount": 0},
            }))
            report = {"sets": [{"code": "SOS", "name": "Secrets of Strixhaven",
                                "released_at": "2026-04-24", "17lands": []}],
                      "draft_environment_analysis": {"SOS": {
                          "status": "candidate_codes_found",
                          "candidateSetCodes": [{"code": "SPG", "matchingCardCount": 4,
                                                 "strength": "strong"}]}}}
            with patch.dict(build_ops_inventory.SET_TAXONOMY, {"SOS": {"WU": "WU"}}):
                item = build_ops_inventory.build_inventory(root, report, runs=[])["sets"][0]
            self.assertEqual(item["draft_environment"]["status"], "review_required")
            self.assertEqual(item["next_step"]["label"], "Review companion set codes")
            self.assertIn("expand-draft-environment.yml", item["next_step"]["url"])

    def test_confirmed_companion_membership_resolves_stale_reconciliation_gaps(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            recon = root / "website/static/data/reconciliation/SOS"
            recon.mkdir(parents=True)
            (recon / "current.json").write_text(json.dumps({
                "generatedAt": "2026-12-05T11:10:34Z",
                "summary": {"metricRecordCount": 10, "identityResolvedCount": 4,
                            "unmatchedCount": 3, "ambiguousCount": 1},
                "records": [
                    {"cardName": "Companion Card A", "status": "unmatched"},
                    {"cardName": "Companion Card B", "status": "unmatched"},
                    {"cardName": "Still Missing", "status": "unmatched"},
                    {"cardName": "Companion Ambiguous", "status": "ambiguous"},
                ],
            }))
            env = root / "website/static/data/draft-environments/SOS"
            env.mkdir(parents=True)
            (env / "current.json").write_text(json.dumps({
                "artifactType": "urzas-oculus-draft-environment",
                "primarySetCode": "SOS",
                "setCodes": ["SOS", "SPG", "SOA"],
                "cardMembership": {
                    "SPG": {"matchedCardNames": ["Companion Card A", "Companion Card B"]},
                    "SOA": {"matchedCardNames": ["Companion Ambiguous"]},
                },
            }))
            status = build_ops_inventory.draft_environment_status(root, {"code": "SOS"}, {
                "status": "candidate_codes_found", "candidateSetCodes": [
                    {"code": "SPG"}, {"code": "SOA"}
                ],
            })
            self.assertEqual(status["status"], "confirmed_with_gaps")
            self.assertEqual(status["raw_unmatched_count"], 3)
            self.assertEqual(status["raw_ambiguous_count"], 1)
            self.assertEqual(status["environment_resolved_count"], 3)
            self.assertEqual(status["unmatched_count"], 1)
            self.assertEqual(status["ambiguous_count"], 0)
            self.assertEqual(status["confirmed_set_codes"], ["SOS", "SPG", "SOA"])

    def test_unconfirmed_companion_candidate_does_not_resolve_reconciliation_gaps(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            recon = root / "website/static/data/reconciliation/SOS"
            recon.mkdir(parents=True)
            (recon / "current.json").write_text(json.dumps({
                "summary": {"unmatchedCount": 1, "ambiguousCount": 0},
                "records": [{"cardName": "Candidate Only", "status": "unmatched"}],
            }))
            env = root / "website/static/data/draft-environments/SOS"
            env.mkdir(parents=True)
            (env / "current.json").write_text(json.dumps({
                "setCodes": ["SOS"],
                "cardMembership": {"SPG": {"matchedCardNames": ["Candidate Only"]}},
            }))
            status = build_ops_inventory.draft_environment_status(root, {"code": "SOS"}, {
                "status": "candidate_codes_found", "candidateSetCodes": [{"code": "SPG"}],
            })
            self.assertEqual(status["status"], "review_required")
            self.assertEqual(status["unmatched_count"], 1)
            self.assertEqual(status["environment_resolved_count"], 0)

    def test_single_set_with_no_reconciliation_gaps_does_not_need_expansion(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            recon = root / "website/static/data/reconciliation/ABC"
            recon.mkdir(parents=True)
            (recon / "current.json").write_text(json.dumps({
                "generatedAt": "2026-12-05T00:00:00Z",
                "summary": {"metricRecordCount": 5, "identityResolvedCount": 5,
                            "unmatchedCount": 0, "ambiguousCount": 0},
            }))
            item = {"code": "ABC"}
            status = build_ops_inventory.draft_environment_status(root, item, {})
            self.assertEqual(status["status"], "not_needed")
            self.assertEqual(status["candidate_set_codes"], [])

    def test_discovery_timestamp_is_preserved_separately_from_inventory_build(self):
        with tempfile.TemporaryDirectory() as directory:
            report = {"generated_at": "2026-12-04T21:19:18Z",
                      "sets": [{"code": "ZZZ", "name": "Unknown", "17lands": []}]}
            result = build_ops_inventory.build_inventory(directory, report, runs=[])
            self.assertEqual(result["discovery_generated_at"], "2026-12-04T21:19:18Z")
            self.assertNotEqual(result["generated_at"], result["discovery_generated_at"])


    def test_completed_archetype_and_detection_reviews_are_independent_of_source_and_card_catalog(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            set_root = root / "website/static/data/sets/SOS"
            (set_root / "scryfall").mkdir(parents=True)
            (set_root / "manifest.json").write_text(json.dumps({
                "status": {"scryfall": "acquired"}
            }))
            (set_root / "scryfall/sos-cards.json").write_text("{}")
            page = root / "website/content/archetypes/sos"
            page.mkdir(parents=True)
            (page / "_index.md").write_text(
                '---\ncontent_status: "source_based"\narchetype_source: "official_wizards_guide"\narchetype_review_status: "reviewed"\ndetection_review_status: "reviewed"\n---\n'
            )
            report = {"sets": [{"code": "SOS", "name": "Secrets of Strixhaven", "17lands": []}]}
            reviewed_spec = {"status": "reviewed", "review_status": "reviewed",
                             "archetype_count": 5, "note": "Human review complete."}
            with patch("build_ops_inventory.archetype_synergy_spec_status", return_value=reviewed_spec):
                item = build_ops_inventory.build_inventory(root, report, runs=[])["sets"][0]
            self.assertEqual(item["reviewed_content"]["status"], "reviewed")
            self.assertEqual(item["reviewed_content"]["archetypes"], "reviewed")
            self.assertEqual(item["reviewed_content"]["detection_review"], "reviewed")
            self.assertEqual(item["reviewed_content"]["card_relationships"], "not_curated")
            self.assertEqual(item["archetype_page"]["content_status"], "reviewed")
            self.assertEqual(item["archetype_page"]["source"], "official_wizards_guide")

    def test_completed_review_reports_missing_17lands_as_external_wait(self):
        item = {
            "code": "TRK",
            "reviewed_content": {"status": "reviewed"},
            "acquisition": {"card_file_present": True},
            "archetype_page": {"status": "published"},
            "card_explorer": {"status": "published"},
            "metrics_publication": {
                "predictive_status": "available",
                "observed_status": "not_yet_eligible",
                "state": "not_yet_eligible",
            },
            "17lands": [],
        }
        next_step = build_ops_inventory.recommended_next_step(item)
        self.assertEqual(next_step["label"], "Await 17Lands data")
        self.assertIn("external data dependency", next_step["detail"])
        self.assertIn("17lands.com/public_datasets", next_step["url"])
if __name__ == "__main__":
    unittest.main()
