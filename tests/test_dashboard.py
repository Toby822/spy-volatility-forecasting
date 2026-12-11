"""Checks for the saved-results dashboard; no model fitting or data downloads."""
from unittest import mock
from contextlib import contextmanager
import csv
import hashlib
import io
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



    def test_export_hash_and_predictions_use_one_snapshot(self):
        original=Path("results/forecasts.csv").read_bytes()
        changed=original.replace(b"2023-01-03",b"2023-01-02",1)
        with tempfile.TemporaryDirectory() as root:
            source,output=Path(root)/"forecasts.csv",Path(root)/"dashboard.html"
            source.write_bytes(original)
            open_file=Path.open
            swapped=False
            @contextmanager
            def swap_after_read(path,*args,**kwargs):
                nonlocal swapped
                with open_file(path,*args,**kwargs) as stream:
                    yield stream
                mode=args[0] if args else kwargs.get("mode","r")
                if path==source and "r" in mode and not swapped:
                    swapped=True
                    with open_file(source,"wb") as stream:stream.write(changed)
            with mock.patch.object(Path,"open",swap_after_read):
                export(source,output)
            payload=json.loads(output.read_text().split("const data = ",1)[1].split(";\nconst id",1)[0])
            self.assertTrue(swapped)
            self.assertEqual(source.read_bytes(),changed)
            self.assertEqual(payload["rows"][0]["Date"],"2023-01-03")
            self.assertEqual(payload["source"]["sha256"],hashlib.sha256(original).hexdigest())

    def test_ambiguous_or_truncated_rows_preserve_existing_output(self):
        header=["Date","actual",*MODELS]
        row=["2025-01-01",10,11,12,13,14,15]
        cases=[(header+["actual"],row+[20]),(header,row[:-1]),(header,row+[99]),(header,[*row[:2],"",*row[3:]])]
        with tempfile.TemporaryDirectory() as root:
            source,output=Path(root)/"malformed.csv",Path(root)/"keep.html"
            output.write_text("existing result")
            for columns,values in cases:
                stream=io.StringIO(newline="")
                writer=csv.writer(stream)
                writer.writerow(columns)
                writer.writerow(values)
                source.write_text(stream.getvalue())
                with self.assertRaises(ValueError):export(source,output)
                self.assertEqual(output.read_text(),"existing result")
