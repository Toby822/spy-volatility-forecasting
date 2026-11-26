# Input data

`daily_adjclose.csv` is the adjusted-close snapshot from [manisahni/marketdata](https://github.com/manisahni/marketdata/blob/a6adad6c94f2f26551707d0f117a08f6bccd8d8c/daily_adjclose.csv), pinned to commit `a6adad6c94f2f26551707d0f117a08f6bccd8d8c`. The experiment reads SPY, QQQ and IWM for 2013–2025. Earlier observations supply rolling features and initialise GARCH.

SHA-256 of the complete CSV:

```text
361efb287116fc8200582c15fcd315bcce2e218fa1e50b416bacc5acebff37b9
```

`VIX_History.csv` is the saved [Cboe VIX daily history](https://cdn.cboe.com/api/global/us_indices/daily_prices/VIX_History.csv). Only the 2013–2025 close series is used. Its canonical CSV, with ISO dates and six decimal places, has SHA-256:

```text
5405482546f5d745b7467eaac23287e219c09c3ff3e13e4b2d1f330deaac03cd
```

The code validates that research-window checksum rather than the entire VIX download, which continues to grow. VIX measures 30-day implied SPX volatility; it is a predictor here for five-session realised ETF volatility.
