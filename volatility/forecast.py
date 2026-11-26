"""Compare five-session ETF volatility forecasts with a VIX feature ablation."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
from urllib.request import urlopen

import numpy as np
import pandas as pd
from scipy.optimize import minimize
from scipy.signal import lfilter
from scipy.special import softmax
from sklearn.ensemble import RandomForestRegressor

HORIZON = 5
TRANSFER_ASSETS = ("QQQ", "IWM")
SEED = 42
WINDOWS = (5, 10, 21, 63)
FEATURES = [*(f"HV{window}" for window in WINDOWS),
            "abs_return", "return", "mean_return_5", "mean_return_21", "mean_abs_return_21"]
VIX_FEATURES = ["vix", "vix_5d_change"]
VIX_SHA256 = "5405482546f5d745b7467eaac23287e219c09c3ff3e13e4b2d1f330deaac03cd"
VIX_URL = "https://cdn.cboe.com/api/global/us_indices/daily_prices/VIX_History.csv"
CANDIDATES = [(4, 10), (8, 5), (None, 10)]
SOURCE = ("https://raw.githubusercontent.com/manisahni/marketdata/"
          "a6adad6c94f2f26551707d0f117a08f6bccd8d8c/daily_adjclose.csv")
SOURCE_SHA256 = "361efb287116fc8200582c15fcd315bcce2e218fa1e50b416bacc5acebff37b9"


def load_returns(path: Path, symbol="SPY") -> pd.Series:
    if path.exists():
        content = path.read_bytes()
    else:
        with urlopen(SOURCE, timeout=30) as response:
            content = response.read()
    if hashlib.sha256(content).hexdigest() != SOURCE_SHA256:
        raise ValueError("Market-data snapshot has an unexpected checksum")
    if not path.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(content)
    price = pd.read_csv(path, usecols=["Date", symbol], index_col="Date",
                        parse_dates=["Date"]).loc["2013":"2025", symbol]
    if not (price.index.is_unique and price.index.is_monotonic_increasing
            and np.isfinite(price).all() and (price > 0).all()):
        raise ValueError(f"Invalid {symbol} prices or trading dates")
    return 100 * np.log(price).diff().dropna()


def load_vix(path):
    if not path.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
        with urlopen(VIX_URL, timeout=30) as response:
            path.write_bytes(response.read())
    data = pd.read_csv(path, usecols=["DATE", "CLOSE"])
    data["DATE"] = pd.to_datetime(data["DATE"], format="%m/%d/%Y")
    vix = data.set_index("DATE")["CLOSE"].sort_index().loc["2013":"2025"]
    if not (vix.index.is_unique and np.isfinite(vix).all() and (vix > 0).all()):
        raise ValueError("Invalid VIX history")
    vix.index.name = "DATE"
    digest = hashlib.sha256(vix.to_csv(date_format="%Y-%m-%d", float_format="%.6f").encode()).hexdigest()
    if digest != VIX_SHA256:
        raise ValueError("VIX history changed for the 2013–2025 research window")
    return vix


def make_frame(returns: pd.Series, vix=None) -> pd.DataFrame:
    squared = returns.pow(2)
    frame = pd.DataFrame(index=returns.index)
    for window in WINDOWS:
        frame[f"HV{window}"] = np.sqrt(252 * squared.rolling(window).mean())
    frame["abs_return"] = returns.abs()
    frame["return"] = returns
    frame["mean_return_5"] = returns.rolling(5).mean()
    frame["mean_return_21"] = returns.rolling(21).mean()
    frame["mean_abs_return_21"] = returns.abs().rolling(21).mean()
    next_window = squared.rolling(HORIZON).mean().shift(-HORIZON)
    frame["actual"] = np.sqrt(252 * next_window)
    frame["label_end"] = returns.index.to_series().shift(-HORIZON)
    if vix is not None:
        aligned = vix.reindex(returns.index)
        if aligned.isna().any():
            raise ValueError(f"Missing VIX closes on ETF trading dates: {aligned[aligned.isna()].index.tolist()}")
        # Use yesterday's close so any small timing difference at today's close is irrelevant.
        frame["vix"] = aligned.shift(1)
        frame["vix_5d_change"] = aligned.diff(5).shift(1)
    return frame


def select_period(frame, start, end):
    return frame.loc[start:end].dropna(subset=[*FEATURES, "actual", "label_end"])


def garch_parameters(theta):
    omega = float(np.exp(theta[0]))
    alpha, beta, _ = softmax([theta[1], theta[2], 0])
    return omega, float(alpha), float(beta)


def next_variances(squared_returns, params, initial_variance):
    omega, alpha, beta = params
    return lfilter([1.0], [1.0, -beta], omega + alpha * squared_returns,
                   zi=[beta * initial_variance])[0]


def fit_garch(returns):
    squared = returns.to_numpy() ** 2
    initial = float(np.mean(squared))
    def loss(theta):
        variance = np.r_[initial, next_variances(squared[:-1], garch_parameters(theta), initial)]
        return float(np.mean(np.log(variance) + squared / variance))
    fits = [minimize(loss, start, method="L-BFGS-B",
                     bounds=[(-12, 3), (-12, 12), (-12, 12)])
            for start in [(-3, 2, 4), (-2, 1, 3), (-4, 2, 5)]]
    successful = [fit for fit in fits if fit.success and np.isfinite(fit.fun)]
    if not successful:
        raise RuntimeError("GARCH optimisation failed")
    return garch_parameters(min(successful, key=lambda fit: fit.fun).x), initial


def garch_predict(returns, params, initial_variance):
    omega, alpha, beta = params
    forecast = next_variances(returns.to_numpy() ** 2, params, initial_variance)
    total = forecast.copy()
    for _ in range(1, HORIZON):
        forecast = omega + (alpha + beta) * forecast
        total += forecast
    return pd.Series(np.sqrt(252 * total / HORIZON), index=returns.index)


def make_forest(depth, leaf):
    return RandomForestRegressor(n_estimators=250, max_depth=depth,
                                 min_samples_leaf=leaf, random_state=SEED, n_jobs=1)


def rmse(actual, prediction):
    return float(np.sqrt(np.mean((np.asarray(actual) - np.asarray(prediction)) ** 2)))


def scores(predictions):
    actual = predictions["actual"]
    rows = []
    for name in predictions.columns.drop("actual"):
        forecast = predictions[name]
        variance = forecast ** 2
        rows.append({"model": name, "MAE": float(np.mean(abs(actual - forecast))),
                     "RMSE": rmse(actual, forecast),
                     "QLIKE": float(np.mean(np.log(variance) + actual ** 2 / variance))})
    return pd.DataFrame(rows).sort_values("RMSE")


def paired_rmse_intervals(predictions, first="Random forest", second="GARCH(1,1)"):
    errors = predictions[[first, second]].sub(predictions["actual"], axis=0)
    squared = errors.to_numpy() ** 2
    n = len(squared)
    rng = np.random.default_rng(SEED)
    rows = []
    for length in (5, 20, 60):
        starts = rng.integers(0, n - length + 1, size=(2_000, int(np.ceil(n / length))))
        positions = (starts[:, :, None] + np.arange(length)).reshape(2_000, -1)[:, :n]
        sample_rmse = np.sqrt(squared[positions].mean(axis=1))
        lower, upper = np.quantile(sample_rmse[:, 0] - sample_rmse[:, 1], [0.025, 0.975])
        rows.append({"block_length": length, "resamples": len(starts),
                     "rf_minus_garch_lower": lower, "rf_minus_garch_upper": upper})
    return pd.DataFrame(rows).rename(columns={
        "rf_minus_garch_lower": "rmse_difference_lower",
        "rf_minus_garch_upper": "rmse_difference_upper",
    })


def verify_timing(returns, vix, frame, fit, validation, validation_fit, test):
    assert fit["label_end"].max() < validation.index.min()
    assert validation["label_end"].max() < test.index.min()
    assert validation_fit["label_end"].max() < test.index.min()
    pivot = test.index[100]
    position = returns.index.get_loc(pivot)
    future = returns.iloc[position + 1 : position + 1 + HORIZON]
    assert frame.loc[pivot, "label_end"] == future.index[-1]
    assert np.isclose(frame.loc[pivot, "actual"], np.sqrt(252 * np.mean(future ** 2)))
    changed = returns.copy()
    changed.iloc[position + 1 :] *= 2
    changed_vix = vix.copy()
    changed_vix.loc[pivot:] *= 2
    new_frame = make_frame(changed, changed_vix)
    pd.testing.assert_frame_equal(frame.loc[:pivot, FEATURES + VIX_FEATURES],
                                  new_frame.loc[:pivot, FEATURES + VIX_FEATURES])
    assert frame.loc[pivot, "vix"] == vix.loc[returns.index[position - 1]]
    return pivot, changed


def transfer_check(source_path, vix, model, vix_model):
    rows = []
    for symbol in TRANSFER_ASSETS:
        returns = load_returns(source_path, symbol)
        target = select_period(make_frame(returns, vix), "2023", "2025")
        params, initial = fit_garch(returns.loc[:"2022-12-31"])
        predictions = target[["actual", "HV5", "HV21"]].copy()
        predictions["GARCH(1,1)"] = garch_predict(returns, params, initial).reindex(target.index)
        predictions["SPY-trained random forest"] = model.predict(target[FEATURES])
        predictions["SPY-trained random forest + VIX"] = vix_model.predict(target[FEATURES + VIX_FEATURES])
        assert np.isfinite(predictions).all().all() and (predictions > 0).all().all()
        rows.append(scores(predictions).assign(symbol=symbol, forecast_count=len(target)))
    return pd.concat(rows, ignore_index=True)[["symbol", "forecast_count", "model", "MAE", "RMSE", "QLIKE"]]


def run(returns, vix, output, source_path):
    frame = make_frame(returns, vix)
    fit = select_period(frame, "2015", "2020")
    validation = select_period(frame, "2021", "2022")
    test = select_period(frame, "2023", "2025")
    fit = fit.loc[fit["label_end"] < validation.index.min()]
    validation = validation.loc[validation["label_end"] < test.index.min()]
    validation_fit = select_period(frame, "2015", "2022")
    validation_fit = validation_fit.loc[validation_fit["label_end"] < test.index.min()]
    pivot, changed = verify_timing(returns, vix, frame, fit, validation, validation_fit, test)

    tuning = []
    for depth, leaf in CANDIDATES:
        model = make_forest(depth, leaf).fit(fit[FEATURES], fit["actual"])
        tuning.append((rmse(validation["actual"], model.predict(validation[FEATURES])), depth, leaf))
    _, depth, leaf = min(tuning, key=lambda trial: trial[0])
    model = make_forest(depth, leaf).fit(validation_fit[FEATURES], validation_fit["actual"])
    vix_model = make_forest(depth, leaf).fit(validation_fit[FEATURES + VIX_FEATURES], validation_fit["actual"])
    params, initial = fit_garch(returns.loc[:"2022-12-31"])
    garch = garch_predict(returns, params, initial)
    pd.testing.assert_series_equal(garch.loc[:pivot],
                                   garch_predict(changed, params, initial).loc[:pivot])

    predictions = test[["actual", "HV5", "HV21"]].copy()
    predictions["GARCH(1,1)"] = garch.reindex(test.index)
    predictions["Random forest"] = model.predict(test[FEATURES])
    predictions["Random forest + VIX"] = vix_model.predict(test[FEATURES + VIX_FEATURES])
    assert np.isfinite(predictions).all().all() and (predictions > 0).all().all()
    metrics = scores(predictions)
    offsets = pd.DataFrame([{"offset": offset, **scores(predictions.iloc[offset::HORIZON])
                            .set_index("model")["RMSE"].to_dict()} for offset in range(HORIZON)])
    summary = {
        "forecast_count": len(predictions),
        "test_start": str(predictions.index.min().date()),
        "test_end": str(predictions.index.max().date()),
        "train_count": len(fit), "validation_count": len(validation),
        "refit_count": len(validation_fit),
        "random_forest": {"max_depth": depth, "min_samples_leaf": leaf, "trees": 250},
        "validation_grid": [{"rmse": loss, "max_depth": d, "min_samples_leaf": l}
                            for loss, d, l in tuning],
        "garch": dict(zip(("omega", "alpha", "beta"), params)),
    }
    output.mkdir(parents=True, exist_ok=True)
    metrics.to_csv(output / "metrics.csv", index=False, float_format="%.8f")
    predictions.to_csv(output / "forecasts.csv", float_format="%.8f")
    offsets.to_csv(output / "nonoverlap_rmse.csv", index=False, float_format="%.8f")
    paired_rmse_intervals(predictions).to_csv(output / "paired_bootstrap.csv", index=False, float_format="%.8f")
    paired_rmse_intervals(predictions, "Random forest + VIX", "Random forest").to_csv(
        output / "vix_ablation_bootstrap.csv", index=False, float_format="%.8f")
    (output / "run_summary.json").write_text(json.dumps(summary, indent=2) + "\n")
    transfer = transfer_check(source_path, vix, model, vix_model)
    transfer.to_csv(output / "transfer_rmse.csv", index=False, float_format="%.8f")
    print(transfer.round(4).to_string(index=False))
    print(f"Forecasts: {len(predictions)} ({summary['test_start']} to {summary['test_end']})")
    print(metrics.to_string(index=False, float_format=lambda value: f"{value:.4f}"))
    print("\nNon-overlapping five-session samples, by start offset:")
    print(offsets.round(4).to_string(index=False))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", type=Path, default=Path("data/daily_adjclose.csv"))
    parser.add_argument("--vix", type=Path, default=Path("data/VIX_History.csv"))
    parser.add_argument("--output", type=Path, default=Path("results"))
    args = parser.parse_args()
    run(load_returns(args.data), load_vix(args.vix), args.output, args.data)
