# SPY volatility forecasting

Forecast the next five trading sessions of realised SPY volatility from past returns and the previous VIX close. A random forest with VIX reached **7.53 RMSE** on 747 holdout forecasts, compared with **7.64** without VIX and **7.88** for GARCH(1,1).

The VIX gain was small: its paired block-bootstrap interval included zero. Adding VIX also increased error when the SPY forest was applied to QQQ and IWM without retraining.

![Holdout forecasts and model errors](results/forecast_summary.svg)

## Offline results dashboard

Open `results/dashboard.html` in a browser to compare the saved holdout predictions and model errors. Select a model to update the chart and summary. Choose a comparison model for paired RMSE/MAE differences and absolute-error wins on the same selected origins. These descriptive comparisons do not replace the saved block-bootstrap analysis. Filter the largest-error list by underprediction or overprediction and export its displayed up-to-20 rows with full-precision errors. This diagnostic filter does not change model metrics or other charts. Select a largest-error origin to inspect its neighbourhood of up to 21 saved origins, retaining the sampling offset. Realised-volatility bands compare model error across 0–10, 10–20, 20–30 and 30+ annualised percentage-point targets. Band membership uses future realised data and is strictly retrospective. Monthly diagnostics include origin counts and drill down to a complete UTC calendar month without changing the sampling offset. Export rolling error CSV to retain full-precision 21-selected-origin RMSE values, start/end dates and the sampling offset. Fewer than 21 selected origins disables that export. A zero-centred signed-error chart shows periods of overprediction and underprediction. Export analysis JSON to retain the original source SHA-256, selected rows, model metrics and bookmarked view settings together. Restore a saved analysis JSON to reopen validated models, dates and sampling settings on the same source fingerprint. Invalid settings and mismatched sources leave the current view unchanged. Imported predictions and metrics are never used. The five-offset comparison uses original row-index modulo five before applying dates. It displays and exports every offset independently of the selected sampling control, without claiming serial independence. Paired-loss diagnostics show where selected-model minus comparison-model squared errors accumulate, with a complete contribution CSV and the ten largest absolute contributions. Negative values favour the selected model. They are squared volatility points, not P&L or a significance test. Absolute-error bands and nearest-rank P50/P90 show error concentration beyond RMSE. Bands partition the selected origins once, and directional error-list filters do not change this distribution. Grouped diagnostics CSV retains full-precision yearly, monthly and realised-band statistics, origin counts, view filters and source SHA-256. Each group family partitions the same selected sample, so totals must not be added across families. Realised bands remain explicitly retrospective. The page works offline and does not refit models.

Rebuild it with the Python standard library only:

```sh
python -m volatility.dashboard
python -m unittest tests.test_dashboard -v
```

RMSE and MAE are recomputed from the saved forecast CSV. All values are annualised volatility percentage points. The page is a historical diagnostic, not a live forecasting service. CSV validation rejects duplicate column names and missing/extra row fields before replacing an existing page. The exporter reads the CSV once, so a concurrent source rewrite cannot mix predictions from one version with the fingerprint of another. It embeds the exact forecast CSV’s SHA-256 and original row count so exported views remain traceable to their source. The date and sampling controls affect displayed metrics, not the saved experiment.

## Run

Use Python 3.12. Run these commands from the repository root:

```sh
python -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m unittest discover -s tests -v
python -m volatility.forecast
```

The input CSVs are included, so the experiment runs without a data service or API key. Results are written to `results/`. On Windows, activate the environment with `.venv\Scripts\activate`.

## Experiment

| Stage | Forecast origins | Use |
|---|---|---|
| Training | 2015–2020 | Fit each candidate forest |
| Validation | 2021–2022 | Choose depth and minimum leaf size |
| Final fit | 2015–2022 | Refit both forests with the chosen settings |
| Holdout | 3 January 2023–23 December 2025 | 747 forecasts; no tuning |

Labels that reach the next split are removed. Each target uses returns from sessions `t+1` through `t+5`; the last five dates have no complete target. The source snapshot ends on 31 December 2025, so the final valid origin is 23 December.

Returns are log returns in percentage points. The target is `sqrt(252 × mean(next five squared returns))`, in annualised volatility percentage points. Features are historical volatility over 5, 10, 21 and 63 sessions, the current return and its absolute value, and recent return averages. The VIX variant adds the previous trading session's VIX close and its five-session change.

Three forest settings are compared on validation data. Both final forests use 250 trees, maximum depth 4, minimum leaf size 10 and seed 42. GARCH parameters are fitted once before the holdout; its conditional variance updates as each return arrives.

## Results

| Model | SPY RMSE | QQQ RMSE | IWM RMSE |
|---|---:|---:|---:|
| Forest + VIX | 7.53 | 9.31 | 10.61 |
| Forest | 7.64 | 8.78 | 9.73 |
| GARCH(1,1) | 7.88 | 9.22 | 9.38 |
| Five-session historical volatility | 8.60 | 10.33 | 11.10 |
| 21-session historical volatility | 8.74 | 9.97 | 10.01 |

The QQQ and IWM forests reuse the SPY models. GARCH is fitted separately for each ETF. These correlated equity ETFs are a narrow transfer test.

Daily five-session targets overlap. The saved results include paired moving-block bootstrap intervals at block lengths 5, 20 and 60, with 2,000 resamples, and RMSE for each of five non-overlapping offsets. The 20-session interval for **forest + VIX minus forest** is **[−0.385, 0.121]** volatility points.

## Files

- `volatility/forecast.py`: features, purged splits, fitting, scoring and timing checks.
- `tests/test_forecast.py`: target alignment, future-data perturbation, split boundaries, GARCH recursion and paired resampling.
- `results/forecasts.csv`: all holdout targets and predictions.
- `results/metrics.csv`, `transfer_rmse.csv`: model errors.
- `results/run_summary.json`: sample counts, selected settings and fitted parameters.
- `data/README.md`: sources and checksums.

The code checks the source snapshot before fitting and verifies that changing future prices cannot alter earlier features or forecasts.

To redraw the saved figure, install `requirements-plots.txt` and run `python -m volatility.plot`.





Use **Print / save analysis as PDF** to produce a report of the current view. The print layout preserves the model, comparison, requested dates, actual selected range, sampling offset, largest-error direction and source fingerprint while hiding input controls. Charts and diagnostic tables remain visible. The five-offset comparison always covers all offsets within the requested dates, as labelled. The ranked error and loss-contribution tables remain capped at 20 and 10 rows; export CSV/JSON for complete records and full precision.


Browse selected forecast origins pages through every selected row in chronological order, 25 per page, with realised values, both model predictions and signed errors. Filters reset to the first page. CSV/JSON still export every selected row at full precision. Printed reports include only the explicitly labelled current forecast page.

Prediction-band diagnostics group selected origins by the selected model’s saved prediction in fixed [0,10), [10,20), [20,30), and 30+ volatility-point bands. Counts partition the sample once. Mean prediction, mean realised target, signed bias and RMSE are descriptive holdout diagnostics, not a recalibration or significance test. CSV retains full precision and source identity.

Rolling forecast error overlays selected and comparison models on identical trailing 21-selected-origin windows. The CSV adds comparison RMSE, selected-minus-comparison RMSE and the source fingerprint while retaining existing window fields. This is descriptive paired analysis with potentially overlapping targets, not statistical significance or a trading return.

Model error similarity reports Pearson correlations of signed forecast errors on exactly the same selected origins. Fewer than two origins or zero variance returns undefined, including the diagonal. CSV retains full precision and selection/source context. Shared errors and overlapping targets limit interpretation; these correlations do not establish independence, statistical significance or an ensemble improvement.

Historical model wins compare saved full-precision absolute errors on each selected origin. Exact ties receive shared-win counts and equal fractional credit summing to one per origin. Shared counts can overlap. The CSV retains full precision and source context. Realised outcomes are used retrospectively, so these rankings are not a deployable model-selection rule or significance test.

Origin-period comparison partitions the active selected sample strictly before versus on/after a user-chosen date. Both model RMSEs and their difference use identical origins within each group. Empty groups remain undefined. The CSV records the boundary, actual endpoints, filters and source. This local panel setting is not saved in bookmarks/analysis JSON. It is descriptive exploration, not a new training split; realised target windows can overlap across the boundary.

Undo last view change restores one prior configuration of model, comparison, dates, sampling offset and error-list direction, including Clear dates and origin/month drilldowns. Repeated updates with unchanged settings do not erase the prior view. Undo is page-local and clears after use/reload. Auxiliary period-boundary controls are independent.

Choose analysis sections focuses the long page on forecast overview, model comparisons, error diagnostics or selected forecast rows. This page-local navigation setting changes no underlying selection, metrics, exports or stored predictions. It resets on reload. Print output includes every analysis section regardless of display focus; row pagination remains explicitly scoped.


Inspect one selected origin compares all five saved model predictions and signed/absolute errors without changing filters. Exact unavailable dates show no rows. Previous/next follows the current selected sample. CSV retains full precision, source fingerprint and filter context. Inspection is page-local and retrospective.

Rolling error windows can use 5, 21 (default) or 63 selected origins. Both models retain identical window endpoints; CSV records the actual window length. The window is a page-local chart setting, independent of saved view filters. Five selected origins can span more than five sessions under sampling/date gaps.

Selected-row and model-metric CSVs include the exact forecast-source SHA-256. Row exports additionally retain comparison model, sampling offset and requested date filters, so separately shared CSVs remain traceable without their original page. Existing numeric columns retain full precision and order.

Error decomposition shows each model’s mean signed error, squared bias, population error variance and MSE on identical selected origins. Squared bias plus variance equals MSE. Empty samples stay undefined. This descriptive identity is not an estimate of training-procedure bias/variance or an authorised model adjustment. CSV includes full precision and source/view context.

Forecast row browsing supports 25/50/100 rows and descending absolute selected-model error with date tie-breaks. Paging reaches the full selected sample, while charts, metrics and existing selection exports keep their original population/order. These display settings are page-local. Analysis-section focus also includes the origin inspector and bias table.

Error-tolerance comparison partitions each model’s selected errors into within an inclusive non-negative point threshold, under beyond it and over beyond it. CSV retains full precision and source/filter context. This is retrospective coverage of point errors, not a confidence level or forecast interval. The tolerance is page-local.

Prediction disagreement ranks selected origins by the range across all five saved predictions. It shows 20 rows and exports the complete ranking, with exact source and filter metadata. Selecting a date opens the independent inspector without narrowing the sample. Prediction spread is not a calibrated uncertainty estimate or an ensemble performance claim.

The main forecast chart can overlay the selected comparison model on the same axis as realised and selected-model volatility. Identical models produce one model line, and the axis includes all visible values. The display switch is page-local and changes no scores or stored predictions.
