import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


class CardExplorerEnvironmentContractTests(unittest.TestCase):
    def test_layout_uses_expansion_membership_not_full_companion_catalogs(self):
        layout = (ROOT / "website/layouts/cards/set.html").read_text(encoding="utf-8")
        self.assertIn("static/data/draft-environments/%s/current.json", layout)
        self.assertIn("cardMembership", layout)
        self.assertIn("includedPrintingIDs", layout)
        self.assertIn("in $includedIDs .id", layout)
        self.assertIn("Expanded Card Explorer is missing companion catalog", layout)
        self.assertIn("{{ $cards := slice }}", layout)
        self.assertIn("{{ $cards = $cards | append . }}", layout)
        self.assertIn("{{ $environmentSets = $environmentSets | append (dict", layout)
        self.assertIn("{{ $scoreSetCodes = $scoreSetCodes | append .code }}", layout)
        self.assertIn("range $printingID, $observed := .reconciledObserved", layout)
        self.assertIn('"reconciliation" .reconciliation', layout)
        self.assertIn("reflect.IsSlice $primaryRecords", layout)
        self.assertIn("reflect.IsSlice $companionRecords", layout)
        self.assertNotIn("{{ $cards := $raw }}", layout)

    def test_companion_scores_do_not_import_cross_format_observations(self):
        layout = (ROOT / "website/layouts/cards/set.html").read_text(encoding="utf-8")
        self.assertIn('merge . (dict "observed" (dict))', layout)
        self.assertIn("range $scoreSetCodes", layout)

    def test_card_explorer_index_joins_verified_front_face_observations(self):
        script = (ROOT / "scripts/build_card_scores_index.py").read_text(encoding="utf-8")
        self.assertIn("resolvedScryfallID", script)
        self.assertIn('candidate.get("setCode", "")', script)
        self.assertIn('record.get("status") != "identity_resolved"', script)
        self.assertIn("reconciledObserved", script)
        self.assertIn("faceNameJoinedCount", script)

    def test_cards_index_lists_expanded_environments_from_manifests(self):
        layout = (ROOT / "website/layouts/cards/list.html").read_text(encoding="utf-8")
        self.assertIn('readDir "static/data/draft-environments"', layout)
        self.assertIn("Expanded draft environments", layout)
        self.assertIn("includedCardCount", layout)
        self.assertIn("environmentPrimaryCodes", layout)

    def test_explorer_labels_companion_printings_and_environment_scope(self):
        layout = (ROOT / "website/layouts/cards/set.html").read_text(encoding="utf-8")
        script = (ROOT / "website/static/js/card-explorer.js").read_text(encoding="utf-8")
        self.assertIn("data-primary-set", layout)
        self.assertIn("Expanded draft environment", script)
        self.assertIn("sourceSet", script)
        self.assertIn("expanded draft environment", script)
        self.assertIn("face-name matches", script)


if __name__ == "__main__":
    unittest.main()
