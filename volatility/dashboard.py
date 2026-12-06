"""Build an offline dashboard from saved holdout predictions without refitting models."""
import argparse
import csv
import hashlib
from datetime import date
import json
import math
from pathlib import Path

MODELS = ("Random forest + VIX", "Random forest", "GARCH(1,1)", "HV5", "HV21")
TEMPLATE = Path(__file__).with_name("web") / "dashboard.html"


def load_forecasts(path):
    with Path(path).open(encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream)
        required = {"Date", "actual", *MODELS}
        if not required.issubset(reader.fieldnames or []):
            raise ValueError("Forecast CSV must contain Date, actual and all five model columns")
        rows = []
        for raw in reader:
            stamp = date.fromisoformat(raw["Date"]).isoformat()
            values = {name: float(raw[name]) for name in ("actual", *MODELS)}
            if not all(math.isfinite(value) and value >= 0 for value in values.values()):
                raise ValueError("Forecasts and actual volatility must be finite and non-negative")
            if rows and stamp <= rows[-1]["Date"]:
                raise ValueError("Forecast dates must be unique and increasing")
            rows.append({"Date": stamp, **values})
    if not rows:
        raise ValueError("Forecast CSV has no observations")
    return rows


def export(source, output):
    rows = load_forecasts(source)
    payload = json.dumps({"models": MODELS, "rows": rows, "source": {"filename": Path(source).name, "sha256": hashlib.sha256(Path(source).read_bytes()).hexdigest(), "origins": len(rows)}}, separators=(",", ":"), allow_nan=False).replace("<", "\\u003c")
    html = TEMPLATE.read_text(encoding="utf-8").replace("/*__FORECAST_DATA__*/", payload)
    output = Path(output)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(html, encoding="utf-8")
    return len(rows)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, default=Path("results/forecasts.csv"))
    parser.add_argument("--output", type=Path, default=Path("results/dashboard.html"))
    args = parser.parse_args()
    count = export(args.source, args.output)
    print(f"Exported {count:,} saved forecasts to {args.output}")


if __name__ == "__main__":
    main()

