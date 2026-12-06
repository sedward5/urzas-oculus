from __future__ import annotations

import csv
import subprocess
import sys
import tempfile
import unittest
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "analyze_predictive_retrospective.py"


class PredictiveRetrospectiveTests(unittest.TestCase):
    def test_midrank_percentiles_preserve_ties(self) -> None:
        sys.path.insert(0, str(ROOT / "scripts"))
        try:
            import analyze_predictive_retrospective as exporter
        finally:
            sys.path.pop(0)

        values = exporter.midrank_percentiles([1.0, 1.0, 2.0, 3.0])
        self.assertEqual(len(values), 4)
        self.assertAlmostEqual(values[0], 16.6666667, places=5)
        self.assertAlmostEqual(values[1], 16.6666667, places=5)
        self.assertAlmostEqual(values[2], 66.6666667, places=5)
        self.assertAlmostEqual(values[3], 100.0, places=5)

    def test_exporter_preserves_paired_and_unlinked_populations(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            output = Path(temporary) / "retrospective.csv"
            result = subprocess.run(
                [
                    sys.executable,
                    str(SCRIPT),
                    "--repo-root",
                    str(ROOT),
                    "--output",
                    str(output),
                ],
                check=True,
                capture_output=True,
                text=True,
            )
            self.assertIn("Wrote 1546 rows", result.stdout)

            with output.open(newline="", encoding="utf-8") as handle:
                rows = list(csv.DictReader(handle))

        self.assertEqual(len(rows), 1546)
        counts = Counter(row["comparison_status"] for row in rows)
        self.assertEqual(counts["paired"], 1218)
        self.assertEqual(counts["predictive_only"], 81)
        self.assertEqual(counts["observed_unlinked"], 247)

    def test_primary_rank_gap_uses_raw_gih_and_keeps_smoothing_separate(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            output = Path(temporary) / "retrospective.csv"
            subprocess.run(
                [
                    sys.executable,
                    str(SCRIPT),
                    "--repo-root",
                    str(ROOT),
                    "--output",
                    str(output),
                ],
                check=True,
                capture_output=True,
                text=True,
            )
            with output.open(newline="", encoding="utf-8") as handle:
                rows = list(csv.DictReader(handle))

        samples = {
            (row["set_code"], row["card_name"]): row
            for row in rows
        }
        gleaming = samples[("HOB", "Gleaming Splendor")]
        self.assertEqual(gleaming["comparison_status"], "paired")
        self.assertAlmostEqual(
            float(gleaming["seventeenlands_raw_gih_win_rate"]), 0.39047619, places=8
        )
        self.assertAlmostEqual(
            float(gleaming["oculus_regularized_gih_win_rate"]), 0.40535818, places=8
        )
        self.assertAlmostEqual(
            float(gleaming["rank_gap_percentile_points"]), 91.14, places=2
        )

        gloom = samples[("ECL", "Gloom Ripper")]
        self.assertAlmostEqual(
            float(gloom["rank_gap_percentile_points"]), -93.02, places=2
        )

        unlinked = next(row for row in rows if row["comparison_status"] == "observed_unlinked")
        self.assertEqual(unlinked["oculus_paired_percentile"], "")
        self.assertEqual(unlinked["rank_gap_percentile_points"], "")


if __name__ == "__main__":
    unittest.main()
