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
        self.assertIn("reflect.IsSlice $primaryRecords", layout)
        self.assertIn("reflect.IsSlice $companionRecords", layout)
        self.assertNotIn("{{ $cards := $raw }}", layout)

    def test_companion_scores_do_not_import_cross_format_observations(self):
        layout = (ROOT / "website/layouts/cards/set.html").read_text(encoding="utf-8")
        self.assertIn('merge . (dict "observed" (dict))', layout)
        self.assertIn("range $scoreSetCodes", layout)

    def test_explorer_labels_companion_printings_and_environment_scope(self):
        layout = (ROOT / "website/layouts/cards/set.html").read_text(encoding="utf-8")
        script = (ROOT / "website/static/js/card-explorer.js").read_text(encoding="utf-8")
        self.assertIn("data-primary-set", layout)
        self.assertIn("Expanded draft environment", script)
        self.assertIn("sourceSet", script)
        self.assertIn("expanded draft environment", script)


if __name__ == "__main__":
    unittest.main()
