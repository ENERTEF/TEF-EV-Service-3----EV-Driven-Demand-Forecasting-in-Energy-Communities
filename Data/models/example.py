"""Run the Service 3 demand models on the bundled open sample.

    pip install -r requirements.txt
    python example.py

Loads demand_base.json and demand_ev.json (XGBoost) and example_features.csv: ready-made feature rows of two homes from
open data (NREL, CC BY 4.0), out of domain for the model (simulated US homes, no tariff, weather or driving data). It
predicts the expected total demand per half-hour with its P10-P90 band and compares it with seasonal-naive. It shows how
to run the models, not how accurate they are.
"""
import json
from pathlib import Path

import numpy as np
import pandas as pd
import xgboost as xgb

here = Path(__file__).resolve().parent
config = json.loads((here / "model_config.json").read_text(encoding="utf-8"))
data = pd.read_csv(here / "example_features.csv")

expected = 0.0
for part in ("base", "ev"):  # each model has its own feature list (the EV model has no day-of-year)
    booster = xgb.Booster(model_file=str(here / f"demand_{part}.json"))
    expected = expected + np.maximum(booster.inplace_predict(data[config["features"][part]].to_numpy(dtype=float)), 0)

# P10-P90 of a household total: expected + residual quantiles of its prediction-size bin (the band table)
levels = config["band_levels"]
lo, hi = np.empty(len(data)), np.empty(len(data))
block = np.where(data.lead_h <= 6, "h0_6", np.where(data.lead_h <= 12, "h6_12", "h12_24"))
for b in ("h0_6", "h6_12", "h12_24"):
    entry, m = config["bands"][f"total|household|{b}|30"], block == b
    off = np.asarray(entry["offsets"])[np.searchsorted(entry["edges"], expected[m], side="right")]
    lo[m] = np.maximum(expected[m] + off[:, levels.index(0.1)], 0)
    hi[m] = np.maximum(expected[m] + off[:, levels.index(0.9)], lo[m])

table = data[["sample_home", "lead_h", "total_kwh"]].assign(expected=expected, p10=lo, p90=hi)
print(table.head(8).round(2).to_string(index=False))
print()
mae, naive = np.mean(np.abs(expected - data.total_kwh)), np.mean(np.abs(data.seasonal_naive_kwh - data.total_kwh))
inside = np.mean((data.total_kwh >= lo) & (data.total_kwh <= hi))
print(f"n={len(data)} | model MAE {mae:.3f} kWh/30 min | seasonal-naive MAE {naive:.3f} | P10-P90 coverage {100 * inside:.0f} %")
