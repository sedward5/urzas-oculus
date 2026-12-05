import json
import tempfile
import unittest
from pathlib import Path

from scripts.validate_card_explorer_output import validate_page


class ValidateCardExplorerOutputTests(unittest.TestCase):
    def test_allows_route_before_metrics_are_published(self):
        with tempfile.TemporaryDirectory() as tmp:
            public = Path(tmp)
            page = public / "cards/tla/index.html"
            page.parent.mkdir(parents=True)
            page.write_text(
                '<script id="card-explorer-data" type="application/json">{"cards":[{"id":"p1"}]}</script>'
                '<script id="card-explorer-scores" type="application/json">{}</script>',
                encoding="utf-8",
            )
            self.assertEqual(validate_page(public, "TLA", allow_unscored=True), (1, 0))
            with self.assertRaisesRegex(ValueError, "canonical score lookup is empty"):
                validate_page(public, "TLA")

    def test_requires_card_catalog_even_when_unscored_is_allowed(self):
        with tempfile.TemporaryDirectory() as tmp:
            public = Path(tmp)
            page = public / "cards/tla/index.html"
            page.parent.mkdir(parents=True)
            page.write_text(
                '<script id="card-explorer-data" type="application/json">{"cards":[]}</script>'
                '<script id="card-explorer-scores" type="application/json">{}</script>',
                encoding="utf-8",
            )
            with self.assertRaisesRegex(ValueError, "no card records"):
                validate_page(public, "TLA", allow_unscored=True)


if __name__ == "__main__":
    unittest.main()
