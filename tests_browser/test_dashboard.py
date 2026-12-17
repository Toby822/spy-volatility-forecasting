"""Exercise the actual offline page in Chromium, including downloads and mobile layout."""
import json
import csv
import io
from pathlib import Path
import tempfile
import unittest

from playwright.sync_api import sync_playwright


class BrowserDashboardTests(unittest.TestCase):
    def test_models_filters_download_and_mobile_layout(self):
        with sync_playwright() as pw:
            browser=pw.chromium.launch(args=["--no-sandbox"])
            page=browser.new_page(viewport={"width":390,"height":844}, accept_downloads=True)
            errors=[]
            page.on("pageerror",lambda error: errors.append(str(error)))
            page.goto(Path("results/dashboard.html").resolve().as_uri())
            self.assertEqual(page.locator("#count").inner_text(),"747")
            page.locator("#model").select_option("GARCH(1,1)")
            self.assertEqual(page.locator("#rmse").inner_text(),"7.88")
            page.locator("#sample").select_option("0")
            self.assertEqual(page.locator("#count").inner_text(),"150")
            page.locator("#from").fill("2025-01-01")
            expected=int(page.locator("#count").inner_text())
            with page.expect_download() as download:
                page.locator("#export").click()
            with tempfile.TemporaryDirectory() as folder:
                path=Path(folder)/"selection.csv"
                download.value.save_as(path)
                with path.open(encoding="utf-8-sig",newline="") as stream:
                    rows=list(csv.DictReader(stream))
            self.assertEqual(len(rows),expected)
            self.assertTrue(all(row["Date"]>="2025-01-01" for row in rows))
            self.assertTrue(all(row["Selected model"]=="GARCH(1,1)" for row in rows))
            page.reload()
            self.assertEqual(page.locator("#sample").input_value(),"0")
            self.assertEqual(page.locator("#from").input_value(),"2025-01-01")
            self.assertEqual(page.evaluate("document.documentElement.scrollWidth"),390)
            page.locator("#to").fill("2024-01-01")
            self.assertTrue(page.locator("#export").is_disabled())
            self.assertEqual(page.locator("#series polyline").count(),0)
            self.assertEqual(errors,[])
            browser.close()

    def test_single_origin_has_visible_markers(self):
        with sync_playwright() as pw:
            browser=pw.chromium.launch(args=["--no-sandbox"])
            page=browser.new_page()
            page.goto(Path("results/dashboard.html").resolve().as_uri()+"#from=2023-01-03&to=2023-01-03")
            self.assertEqual(page.locator("#count").inner_text(),"1")
            self.assertEqual(page.locator("#series circle").count(),2)
            browser.close()

    def test_model_metrics_download_has_full_precision(self):
        with sync_playwright() as pw:
            browser=pw.chromium.launch(args=["--no-sandbox"])
            page=browser.new_page(accept_downloads=True)
            page.goto(Path("results/dashboard.html").resolve().as_uri())
            with page.expect_download() as download:
                page.locator("#export-metrics").click()
            with tempfile.TemporaryDirectory() as folder:
                path=Path(folder)/"metrics.csv";download.value.save_as(path)
                with path.open(encoding="utf-8-sig",newline="") as stream:rows=list(csv.DictReader(stream))
            self.assertEqual(len(rows),5)
            self.assertEqual(rows[0]["Selected origins"],"747")
            self.assertAlmostEqual(float(rows[0]["RMSE"]),7.52575947,places=6)
            browser.close()


    def test_paired_model_comparison_and_bookmark(self):
        with sync_playwright() as pw:
            browser=pw.chromium.launch(args=["--no-sandbox"])
            page=browser.new_page()
            page.goto(Path("results/dashboard.html").resolve().as_uri())
            page.locator("#benchmark").select_option("Random forest + VIX")
            self.assertIn("RMSE 0.00",page.locator("#paired").inner_text())
            self.assertIn("747 ties",page.locator("#paired").inner_text())
            page.reload()
            self.assertEqual(page.locator("#benchmark").input_value(),"Random forest + VIX")
            browser.close()

    def test_signed_errors_follow_date_selection(self):
        with sync_playwright() as pw:
            browser=pw.chromium.launch(args=["--no-sandbox"])
            page=browser.new_page(viewport={"width":390,"height":844})
            page.goto(Path("results/dashboard.html").resolve().as_uri())
            self.assertEqual(page.locator("#residual circle").count(),747)
            page.locator("#from").fill("2023-01-03")
            page.locator("#to").fill("2023-01-03")
            self.assertEqual(page.locator("#residual circle").count(),1)
            self.assertEqual(page.evaluate("document.documentElement.scrollWidth"),390)
            browser.close()

    def test_monthly_diagnostics_drilldown(self):
        with sync_playwright() as pw:
            browser=pw.chromium.launch(args=["--no-sandbox"])
            page=browser.new_page()
            page.goto(Path("results/dashboard.html").resolve().as_uri())
            self.assertEqual(page.locator("#monthly tr").count(),36)
            page.get_by_role("button",name="2024-02",exact=True).click()
            self.assertEqual(page.locator("#from").input_value(),"2024-02-01")
            self.assertEqual(page.locator("#to").input_value(),"2024-02-29")
            self.assertEqual(page.locator("#monthly tr").count(),1)
            browser.close()

    def test_largest_error_opens_context(self):
        with sync_playwright() as pw:
            browser=pw.chromium.launch(args=["--no-sandbox"])
            page=browser.new_page()
            page.goto(Path("results/dashboard.html").resolve().as_uri())
            origin=page.locator("#worst button").first.inner_text()
            page.locator("#worst button").first.click()
            self.assertLessEqual(page.locator("#from").input_value(),origin)
            self.assertGreaterEqual(page.locator("#to").input_value(),origin)
            self.assertLessEqual(int(page.locator("#count").inner_text()),21)
            browser.close()

    def test_rolling_error_csv(self):
        with sync_playwright() as pw:
            browser=pw.chromium.launch(args=["--no-sandbox"])
            page=browser.new_page(accept_downloads=True)
            page.goto(Path("results/dashboard.html").resolve().as_uri())
            with page.expect_download() as download:
                page.locator("#export-rolling").click()
            with tempfile.TemporaryDirectory() as folder:
                path=Path(folder)/"rolling.csv"
                download.value.save_as(path)
                with path.open(encoding="utf-8-sig",newline="") as stream:rows=list(csv.DictReader(stream))
            self.assertEqual(len(rows),727)
            self.assertEqual(rows[0]["From origin"],"2023-01-03")
            self.assertTrue(all(row["Window origins"]=="21" for row in rows))
            browser.close()

    def test_realised_volatility_bands_preserve_counts(self):
        with sync_playwright() as pw:
            browser=pw.chromium.launch(args=["--no-sandbox"])
            page=browser.new_page()
            page.goto(Path("results/dashboard.html").resolve().as_uri())
            self.assertEqual(page.locator("#regimes tr").count(),4)
            counts=page.locator("#regimes tr td:nth-child(2)").all_text_contents()
            self.assertEqual(sum(map(int,counts)),747)
            browser.close()

    def test_analysis_json_download(self):
        with sync_playwright() as pw:
            browser=pw.chromium.launch(args=["--no-sandbox"])
            page=browser.new_page(accept_downloads=True)
            page.goto(Path("results/dashboard.html").resolve().as_uri())
            page.locator("#sample").select_option("0")
            with page.expect_download() as download:
                page.locator("#export-analysis").click()
            with tempfile.TemporaryDirectory() as folder:
                path=Path(folder)/"analysis.json"
                download.value.save_as(path)
                payload=json.loads(path.read_text())
            self.assertEqual(payload["origins"],150)
            self.assertEqual(payload["view"]["sample"],"0")
            self.assertEqual(len(payload["rows"]),150)
            self.assertEqual(len(payload["source"]["sha256"]),64)
            browser.close()

    def test_directional_error_export_does_not_change_metrics(self):
        with sync_playwright() as pw:
            browser=pw.chromium.launch(args=["--no-sandbox"])
            page=browser.new_page(accept_downloads=True)
            page.goto(Path("results/dashboard.html").resolve().as_uri())
            page.locator("#error-direction").select_option("under")
            self.assertEqual(page.locator("#count").inner_text(),"747")
            self.assertEqual(page.locator("#rmse").inner_text(),"7.53")
            with page.expect_download() as download:
                page.locator("#export-errors").click()
            with tempfile.TemporaryDirectory() as folder:
                path=Path(folder)/"errors.csv"
                download.value.save_as(path)
                with path.open(encoding="utf-8-sig",newline="") as stream:rows=list(csv.DictReader(stream))
            self.assertEqual(len(rows),20)
            self.assertTrue(all(float(row["Error"])<0 for row in rows))
            page.reload()
            self.assertEqual(page.locator("#error-direction").input_value(),"under")
            browser.close()


    def test_saved_analysis_file_restores_only_valid_view(self):
        with sync_playwright() as pw:
            browser=pw.chromium.launch(args=["--no-sandbox"])
            page=browser.new_page(accept_downloads=True)
            page.goto(Path("results/dashboard.html").resolve().as_uri())
            page.locator("#sample").select_option("0")
            with page.expect_download() as download:
                page.locator("#export-analysis").click()
            with tempfile.TemporaryDirectory() as folder:
                path=Path(folder)/"analysis.json"
                download.value.save_as(path)
                page.locator("#sample").select_option("")
                page.locator("#restore-analysis").set_input_files(path)
                page.wait_for_function("id('restore-status').textContent.startsWith('Restored')")
                self.assertEqual(page.locator("#count").inner_text(),"150")
                payload=json.loads(path.read_text());payload["source"]["sha256"]="wrong"
                path.write_text(json.dumps(payload))
                page.locator("#restore-analysis").set_input_files(path)
                page.wait_for_function("id('restore-status').textContent.includes('Different')")
                self.assertEqual(page.locator("#sample").input_value(),"0")
            browser.close()

    def test_offset_comparison_preserves_global_anchor(self):
        with Path("results/forecasts.csv").open(newline="") as stream:
            saved=list(csv.DictReader(stream))
        expected=[sum(index%5==offset and row["Date"]>="2024-01-01" for index,row in enumerate(saved)) for offset in range(5)]
        with sync_playwright() as pw:
            browser=pw.chromium.launch(args=["--no-sandbox"])
            page=browser.new_page()
            page.goto(Path("results/dashboard.html").resolve().as_uri())
            page.locator("#from").fill("2024-01-01")
            counts=page.locator("#offsets td:nth-child(2)").all_text_contents()
            self.assertEqual(list(map(int,counts)),expected)
            page.locator("#offsets button").nth(4).click()
            self.assertEqual(page.locator("#sample").input_value(),"4")
            browser.close()

    def test_paired_loss_export_and_identical_models(self):
        with sync_playwright() as pw:
            browser=pw.chromium.launch(args=["--no-sandbox"])
            page=browser.new_page(accept_downloads=True)
            page.goto(Path("results/dashboard.html").resolve().as_uri())
            page.locator("#benchmark").select_option("Random forest + VIX")
            self.assertIn("difference 0.00",page.locator("#loss-summary").inner_text())
            with page.expect_download() as download:
                page.locator("#export-loss").click()
            with tempfile.TemporaryDirectory() as folder:
                path=Path(folder)/"loss.csv";download.value.save_as(path)
                with path.open(encoding="utf-8-sig",newline="") as stream:rows=list(csv.DictReader(stream))
            self.assertEqual(len(rows),747)
            self.assertTrue(all(float(row["Difference"])==0 for row in rows))
            browser.close()

    def test_error_distribution_preserves_selected_population(self):
        with sync_playwright() as pw:
            browser=pw.chromium.launch(args=["--no-sandbox"])
            page=browser.new_page()
            page.goto(Path("results/dashboard.html").resolve().as_uri())
            page.locator("#sample").select_option("4")
            counts=page.locator("#error-distribution td:nth-child(2)").all_text_contents()
            self.assertEqual(sum(map(int,counts)),149)
            before=page.locator("#error-percentiles").inner_text()
            page.locator("#error-direction").select_option("under")
            self.assertEqual(page.locator("#error-percentiles").inner_text(),before)
            browser.close()

    def test_grouped_diagnostics_export_population_counts(self):
        with sync_playwright() as pw:
            browser=pw.chromium.launch(args=["--no-sandbox"])
            page=browser.new_page(accept_downloads=True)
            page.goto(Path("results/dashboard.html").resolve().as_uri())
            with page.expect_download() as download:
                page.locator("#export-diagnostics").click()
            with tempfile.TemporaryDirectory() as folder:
                path=Path(folder)/"groups.csv";download.value.save_as(path)
                with path.open(encoding="utf-8-sig",newline="") as stream:rows=list(csv.DictReader(stream))
            self.assertEqual(len(rows),43)
            for kind in ["forecast year","forecast month","realised band"]:
                self.assertEqual(sum(int(row["Origins"]) for row in rows if row["Group type"]==kind),747)
            self.assertTrue(all(len(row["Source SHA-256"])==64 for row in rows))
            browser.close()

    def test_printable_analysis_keeps_context_and_chart_data(self):
        with sync_playwright() as pw:
            browser=pw.chromium.launch(args=["--no-sandbox"])
            page=browser.new_page()
            page.goto(Path("results/dashboard.html").resolve().as_uri()+"#sample=4&error-direction=under")
            page.emulate_media(media="print")
            self.assertFalse(page.locator('[aria-label="Forecast controls"]').is_visible())
            self.assertFalse(page.locator("#restore-panel").is_visible())
            self.assertFalse(page.locator("#worst-controls").is_visible())
            self.assertFalse(page.locator("#export-loss").is_visible())
            summary=page.locator("#view-summary").inner_text()
            self.assertIn("149 selected origins",summary)
            self.assertIn("Random forest + VIX",summary)
            self.assertIn("GARCH(1,1)",summary)
            self.assertIn("offset 4",summary)
            self.assertIn("Underprediction only",summary)
            self.assertTrue(page.locator("#series").is_visible())
            self.assertTrue(page.locator("#monthly tr").first.is_visible())
            self.assertTrue(page.locator("#loss-contributions button").first.is_visible())
            self.assertIn("SHA-256",page.locator("#source").inner_text())
            pdf=page.pdf(print_background=True)
            self.assertTrue(pdf.startswith(b"%PDF-"))
            self.assertGreater(len(pdf),1000)
            browser.close()


    def test_selected_origin_pages_cover_last_row_and_reset(self):
        with sync_playwright() as pw:
            browser=pw.chromium.launch(args=["--no-sandbox"]);page=browser.new_page(viewport={"width":390,"height":844})
            page.goto(Path("results/dashboard.html").resolve().as_uri())
            self.assertEqual(page.locator("#origins tr").count(),25)
            page.locator("#origins-last").click();self.assertEqual(page.locator("#origins tr").count(),22)
            self.assertIn("726–747",page.locator("#origins-status").inner_text())
            self.assertTrue(page.locator("#origins-next").is_disabled())
            page.locator("#sample").select_option("0")
            self.assertIn("1–25 of 150",page.locator("#origins-status").inner_text())
            self.assertEqual(page.evaluate("document.documentElement.scrollWidth"),390)
            browser.close()

    def test_prediction_bands_conserve_selected_origins(self):
        with sync_playwright() as pw:
            browser=pw.chromium.launch(args=["--no-sandbox"]);page=browser.new_page()
            page.goto(Path("results/dashboard.html").resolve().as_uri()+"#sample=4")
            self.assertEqual(sum(int(x) for x in page.locator("#calibration td:nth-child(2)").all_text_contents()),149)
            page.locator("#from").fill("2099-01-01")
            self.assertTrue(page.locator("#export-calibration").is_disabled())
            self.assertEqual(sum(int(x) for x in page.locator("#calibration td:nth-child(2)").all_text_contents()),0)
            browser.close()

    def test_rolling_comparison_aligns_identical_models(self):
        with sync_playwright() as pw:
            browser=pw.chromium.launch(args=["--no-sandbox"]);page=browser.new_page(accept_downloads=True)
            page.goto(Path("results/dashboard.html").resolve().as_uri())
            page.locator("#benchmark").select_option("Random forest + VIX")
            self.assertEqual(page.locator("#rolling polyline").count(),2)
            with page.expect_download() as download:page.locator("#export-rolling").click()
            with tempfile.TemporaryDirectory() as folder:
                path=Path(folder)/"rolling.csv";download.value.save_as(path)
                rows=list(csv.DictReader(io.StringIO(path.read_text(encoding="utf-8-sig"))))
            self.assertEqual(len(rows),727)
            self.assertTrue(all(float(row["RMSE difference"])==0 for row in rows))
            self.assertTrue(all(row["RMSE"]==row["Comparison RMSE"] for row in rows))
            browser.close()

    def test_error_correlations_handle_single_origin(self):
        with sync_playwright() as pw:
            browser=pw.chromium.launch(args=["--no-sandbox"]);page=browser.new_page()
            page.goto(Path("results/dashboard.html").resolve().as_uri())
            self.assertEqual(page.locator("#correlations tr").count(),5)
            page.locator("#from").fill("2023-01-03");page.locator("#to").fill("2023-01-03")
            self.assertTrue(all(x=="—" for x in page.locator("#correlations td").all_text_contents()))
            browser.close()

    def test_model_win_export_conserves_origin_credit(self):
        with sync_playwright() as pw:
            browser=pw.chromium.launch(args=["--no-sandbox"]);page=browser.new_page(accept_downloads=True)
            page.goto(Path("results/dashboard.html").resolve().as_uri())
            with page.expect_download() as download:page.locator("#export-winners").click()
            with tempfile.TemporaryDirectory() as folder:
                path=Path(folder)/"wins.csv";download.value.save_as(path)
                rows=list(csv.DictReader(io.StringIO(path.read_text(encoding="utf-8-sig"))))
            self.assertEqual(len(rows),5)
            self.assertAlmostEqual(sum(float(row["Fractional origin credit"]) for row in rows),747)
            self.assertTrue(all(row["Selected origins"]=="747" for row in rows))
            browser.close()

    def test_period_split_partitions_selected_offset(self):
        with sync_playwright() as pw:
            browser=pw.chromium.launch(args=["--no-sandbox"]);page=browser.new_page()
            page.goto(Path("results/dashboard.html").resolve().as_uri()+"#sample=4")
            page.locator("#period-split").fill("2024-01-01")
            self.assertEqual(sum(int(x) for x in page.locator("#periods td:nth-child(2)").all_text_contents()),149)
            self.assertEqual(page.locator("#count").inner_text(),"149")
            page.locator("#period-split").fill("")
            self.assertTrue(page.locator("#export-periods").is_disabled())
            self.assertEqual(page.locator("#periods tr").count(),0)
            browser.close()

    def test_view_undo_restores_sample_and_dates_after_drilldown(self):
        with sync_playwright() as pw:
            browser=pw.chromium.launch(args=["--no-sandbox"]);page=browser.new_page()
            page.goto(Path("results/dashboard.html").resolve().as_uri())
            self.assertTrue(page.locator("#undo-view").is_disabled())
            page.locator("#sample").select_option("4");page.locator("#from").fill("2024-01-01")
            before=page.locator("#count").inner_text();page.locator("#reset").click();page.locator("#undo-view").click()
            self.assertEqual(page.locator("#from").input_value(),"2024-01-01")
            self.assertEqual(page.locator("#sample").input_value(),"4")
            self.assertEqual(page.locator("#count").inner_text(),before)
            self.assertTrue(page.locator("#undo-view").is_disabled())
            browser.close()

    def test_analysis_focus_preserves_data_and_prints_all_sections(self):
        with sync_playwright() as pw:
            browser=pw.chromium.launch(args=["--no-sandbox"]);page=browser.new_page(viewport={"width":390,"height":844})
            page.goto(Path("results/dashboard.html").resolve().as_uri())
            page.locator("#analysis-focus").select_option("errors")
            self.assertFalse(page.locator("#series").is_visible())
            self.assertTrue(page.locator("#calibration").is_visible())
            self.assertEqual(page.locator("#count").inner_text(),"747")
            page.locator("#analysis-focus").select_option("origins")
            self.assertTrue(page.locator("#origins").is_visible())
            self.assertEqual(page.evaluate("document.documentElement.scrollWidth"),390)
            page.emulate_media(media="print")
            self.assertTrue(page.locator("#series").is_visible())
            self.assertTrue(page.locator("#calibration").is_visible())
            self.assertFalse(page.locator("#analysis-focus").is_visible())
            browser.close()


    def test_exact_origin_inspection_preserves_sample_and_exports(self):
        with sync_playwright() as pw:
            browser=pw.chromium.launch(args=["--no-sandbox"]);page=browser.new_page(accept_downloads=True)
            page.goto(Path("results/dashboard.html").resolve().as_uri())
            page.locator("#sample").select_option("2")
            dates=page.evaluate("selectedRows.map(row=>row.Date)")
            count=page.locator("#count").inner_text()
            page.locator("#inspect-date").fill(dates[0])
            self.assertEqual(page.locator("#inspected-models tr").count(),5)
            self.assertTrue(page.locator("#inspect-previous").is_disabled())
            page.locator("#inspect-next").click()
            self.assertEqual(page.locator("#inspect-date").input_value(),dates[1])
            self.assertEqual(page.locator("#count").inner_text(),count)
            with page.expect_download() as pending:page.locator("#export-origin").click()
            with tempfile.TemporaryDirectory() as folder:
                path=Path(folder)/"origin.csv";pending.value.save_as(path)
                with path.open(encoding="utf-8-sig",newline="") as stream:rows=list(csv.DictReader(stream))
            self.assertEqual(len(rows),5)
            self.assertTrue(all(row["Origin"]==dates[1] and row["Sampling offset"]=="2" and len(row["Source SHA-256"])==64 for row in rows))
            page.locator("#inspect-date").fill("2000-01-01")
            self.assertEqual(page.locator("#inspected-models tr").count(),0)
            self.assertTrue(page.locator("#export-origin").is_disabled())
            browser.close()

    def test_selected_rolling_window_exports_actual_length(self):
        with sync_playwright() as pw:
            browser=pw.chromium.launch(args=["--no-sandbox"]);page=browser.new_page(accept_downloads=True)
            page.goto(Path("results/dashboard.html").resolve().as_uri())
            page.locator("#rolling-window").select_option("5")
            with page.expect_download() as pending:page.locator("#export-rolling").click()
            with tempfile.TemporaryDirectory() as folder:
                path=Path(folder)/"rolling.csv";pending.value.save_as(path)
                with path.open(encoding="utf-8-sig",newline="") as stream:rows=list(csv.DictReader(stream))
            self.assertEqual(len(rows),743)
            self.assertTrue(all(row["Window origins"]=="5" for row in rows))
            page.locator("#rolling-window").select_option("63");page.locator("#from").fill("2025-12-01")
            self.assertTrue(page.locator("#export-rolling").is_disabled())
            browser.close()

    def test_bias_decomposition_csv_conserves_mse(self):
        with sync_playwright() as pw:
            browser=pw.chromium.launch(args=["--no-sandbox"]);page=browser.new_page(accept_downloads=True)
            page.goto(Path("results/dashboard.html").resolve().as_uri());page.locator("#sample").select_option("3")
            with page.expect_download() as pending:page.locator("#export-bias").click()
            with tempfile.TemporaryDirectory() as folder:
                path=Path(folder)/"bias.csv";pending.value.save_as(path)
                with path.open(encoding="utf-8-sig",newline="") as stream:rows=list(csv.DictReader(stream))
            self.assertEqual(len(rows),5)
            for row in rows:
                self.assertAlmostEqual(float(row["Squared bias"])+float(row["Population error variance"]),float(row["MSE"]),places=8)
                self.assertEqual(row["Sampling offset"],"3")
            browser.close()

    def test_forecast_table_size_and_error_order(self):
        with sync_playwright() as pw:
            browser=pw.chromium.launch(args=["--no-sandbox"]);page=browser.new_page()
            page.goto(Path("results/dashboard.html").resolve().as_uri());page.locator("#origins-size").select_option("100")
            self.assertEqual(page.locator("#origins tr").count(),100)
            page.locator("#origins-last").click();self.assertEqual(page.locator("#origins tr").count(),47)
            page.locator("#origins-order").select_option("error")
            expected=page.evaluate("orderedOrigins()[0].Date")
            self.assertEqual(page.locator("#origins button").first.inner_text(),expected)
            self.assertEqual(page.locator("#count").inner_text(),"747")
            page.locator("#analysis-focus").select_option("origins")
            self.assertTrue(page.locator("#origin-inspector").is_visible());self.assertFalse(page.locator("#bias-decomposition").is_visible())
            browser.close()

    def test_tolerance_partition_and_invalid_values(self):
        with sync_playwright() as pw:
            browser=pw.chromium.launch(args=["--no-sandbox"]);page=browser.new_page()
            page.goto(Path("results/dashboard.html").resolve().as_uri());page.locator("#error-tolerance").fill("2")
            self.assertEqual(page.locator("#tolerance-models tr").count(),5)
            for row in page.locator("#tolerance-models tr").all():
                values=row.locator("td").all_text_contents();self.assertEqual(sum(int(values[i]) for i in [1,3,4]),747)
            page.locator("#error-tolerance").fill("-1");self.assertTrue(page.locator("#export-tolerance").is_disabled())
            self.assertEqual(page.locator("#tolerance-models tr").count(),0)
            browser.close()

    def test_disagreement_inspection_does_not_change_selection(self):
        with sync_playwright() as pw:
            browser=pw.chromium.launch(args=["--no-sandbox"]);page=browser.new_page()
            page.goto(Path("results/dashboard.html").resolve().as_uri())
            expected=page.locator("#disagreements button").first.inner_text()
            page.locator("#disagreements button").first.click()
            self.assertEqual(page.locator("#inspect-date").input_value(),expected)
            self.assertEqual(page.locator("#inspected-models tr").count(),5)
            self.assertEqual(page.locator("#count").inner_text(),"747")
            browser.close()

    def test_forecast_comparison_overlay_preserves_metrics(self):
        with sync_playwright() as pw:
            browser=pw.chromium.launch(args=["--no-sandbox"]);page=browser.new_page()
            page.goto(Path("results/dashboard.html").resolve().as_uri())
            rmse=page.locator("#rmse").inner_text();page.locator("#series-comparison").select_option("show")
            self.assertEqual(page.locator("#series polyline").count(),3)
            self.assertEqual(page.locator("#rmse").inner_text(),rmse)
            page.locator("#benchmark").select_option(page.locator("#model").input_value())
            self.assertEqual(page.locator("#series polyline").count(),2)
            browser.close()
