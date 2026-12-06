"""Checks for the saved-results dashboard; no model fitting or data downloads."""
import csv
import hashlib
import json
import math
from pathlib import Path
import tempfile
import unittest

from volatility.dashboard import MODELS, export, load_forecasts


class DashboardTests(unittest.TestCase):
    def test_saved_metrics_are_reproduced(self):
        rows = load_forecasts(Path("results/forecasts.csv"))
        self.assertEqual(len(rows), 747)
        with Path("results/metrics.csv").open() as stream:
            for metric in csv.DictReader(stream):
                errors = [row[metric["model"]] - row["actual"] for row in rows]
                self.assertAlmostEqual(math.sqrt(sum(x*x for x in errors)/len(errors)), float(metric["RMSE"]), places=6)
                self.assertAlmostEqual(sum(abs(x) for x in errors)/len(errors), float(metric["MAE"]), places=6)

    def test_export_contains_only_finite_saved_predictions(self):
        with tempfile.TemporaryDirectory() as root:
            output = Path(root)/"nested/dashboard.html"
            self.assertEqual(export(Path("results/forecasts.csv"), output), 747)
            html = output.read_text()
            raw = html.split("const data = ",1)[1].split(";\nconst id",1)[0]
            payload = json.loads(raw)
            self.assertEqual(payload["models"], list(MODELS))
            self.assertEqual(len(payload["rows"]),747)
            self.assertEqual(payload["source"]["sha256"],hashlib.sha256(Path("results/forecasts.csv").read_bytes()).hexdigest())
            self.assertNotIn("/*__FORECAST_DATA__*/",html)

    def test_invalid_csv_does_not_replace_output(self):
        with tempfile.TemporaryDirectory() as root:
            source, output = Path(root)/"bad.csv", Path(root)/"dashboard.html"
            output.write_text("keep existing output")
            for value in ["nan", "inf", "-1"]:
                source.write_text("Date,actual," + ",".join('"'+m+'"' for m in MODELS) + "\n2025-01-01," + value + ",1,1,1,1,1\n")
                with self.assertRaises(ValueError):
                    export(source, output)
                self.assertEqual(output.read_text(), "keep existing output")

