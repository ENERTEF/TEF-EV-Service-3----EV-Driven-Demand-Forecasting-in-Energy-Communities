"""Run the two Service 3 demand models on their bundled samples.

    pip install -r requirements.txt
    python example.py

Each model is a pair of XGBoost files (demand_base.json, demand_ev.json) with its model_config.json and a sample of
ready-made feature rows (example_features.csv): the service model at the package root, the reference model on simulated
homes in simulated_homes/. For each, it predicts the expected total demand per half-hour with its P10-P90 band and
compares it with seasonal-naive (the same slot one week earlier). The service model's rows come from its training
period (in-sample: realistic inputs, not a test of accuracy); the reference model's rows are homes it did not see.
"""
import json
from pathlib import Path

import numpy as np
import pandas as pd
import xgboost as xgb


def run(folder, label):
    config = json.loads((folder / "model_config.json").read_text(encoding="utf-8"))
    data = pd.read_csv(folder / "example_features.csv")
    expected = 0.0
    for part in ("base", "ev"):  # each model has its own feature list (the EV model has no day-of-year)
        booster = xgb.Booster(model_file=str(folder / f"demand_{part}.json"))
        expected = expected + np.maximum(booster.inplace_predict(data[config["features"][part]].to_numpy(dtype=float)), 0)
    # P10-P90 of a household total: expected + residual quantiles of its prediction-size bin (the band table)
    levels, lo, hi = config["band_levels"], np.empty(len(data)), np.empty(len(data))
    block = np.where(data.lead_h <= 6, "h0_6", np.where(data.lead_h <= 12, "h6_12", "h12_24"))
    for b in ("h0_6", "h6_12", "h12_24"):
        entry, m = config["bands"][f"total|household|{b}|30"], block == b
        off = np.asarray(entry["offsets"])[np.searchsorted(entry["edges"], expected[m], side="right")]
        lo[m] = np.maximum(expected[m] + off[:, levels.index(0.1)], 0)
        hi[m] = np.maximum(expected[m] + off[:, levels.index(0.9)], lo[m])
    print(label)
    print(data[["sample_home", "lead_h", "total_kwh"]].assign(expected=expected, p10=lo, p90=hi).head(6).round(2).to_string(index=False))
    mae, naive = np.mean(np.abs(expected - data.total_kwh)), np.mean(np.abs(data.seasonal_naive_kwh - data.total_kwh))
    inside = np.mean((data.total_kwh >= lo) & (data.total_kwh <= hi))
    print(f"n={len(data)} | model MAE {mae:.3f} kWh/30 min | seasonal-naive MAE {naive:.3f} | P10-P90 coverage {100 * inside:.0f} %")


here = Path(__file__).resolve().parent
run(here, "Service model (four Dingle homes), rows from its training period: in-sample")
print()
run(here / "simulated_homes", "Reference model on simulated homes, two homes it did not see: hold-out")
