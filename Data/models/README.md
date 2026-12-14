---
license: mit
language:
- en
library_name: xgboost
pipeline_tag: tabular-regression
tags:
- energy
- ev-charging
- load-forecasting
- demand-forecasting
- probabilistic-forecasting
- energy-communities
- enertef
---

# Service 3 — EV-driven household and community demand (Dingle, Ireland)

## Model description

Two gradient-boosted regressors forecast the electricity demand of EV-owning households **split into household
base load and EV charging**: the expected kWh of each half-hour, for every lead from 30 minutes to 24 hours, from
features known at the forecast's issue time. Total demand is base + EV and a community is the sum of its homes;
P10/P90 bands come from out-of-sample residual quantiles stored in `model_config.json`. Built for the EnerTEF TEF-EV
Service 3, EV-driven demand forecasting in energy communities (D2.2 §2.5.3); the service adds peaks,
self-consumption indicators and smart-charging scenarios on top.

| Field | Value |
|---|---|
| Algorithm | XGBoost, 2 regressors (base, EV), squared-error objective: `{"objective": "reg:squarederror", "tree_method": "hist", "n_estimators": 300, "max_depth": 4, "learning_rate": 0.05, "min_child_weight": 40, "subsample": 0.85, "random_state": 42}`. Chosen by the bake-off below |
| Target | expected kWh per 30-min slot (base load, EV charging) |
| Features | 30 (base model), 28 (EV model: no day-of-year) |
| Training window | base load 2019-01-01 → 2022-02-01; EV 2021-02-01 → 2022-02-01; 150,000 + 150,000 rows |
| Version | 1.0.0 (2026-10-25) |

### Features (order matters; `model_config.json` lists each model's order)

Missing values are -999. A row is one issue time × one target half-hour.

| Feature | Meaning |
|---|---|
| `lead_h` | hours from the issue time to the end of the target half-hour (0.5–24) |
| `slot_sin` | time of day of the target slot, Irish local time (sine) |
| `slot_cos` | time of day (cosine) |
| `dow` | day of week of the target slot (Monday 0) |
| `is_weekend` | 1 on Saturday / Sunday |
| `is_holiday` | 1 on an Irish public holiday |
| `doy_sin` | day of year (sine; base model only) |
| `doy_cos` | day of year (cosine; base model only) |
| `base_lag_24h` | base load of the same slot one day earlier (kWh) |
| `base_lag_7d` | same slot one week earlier |
| `base_mean_4w` | mean of the same slot over the previous 4 weeks |
| `base_last` | base load of the last observed slot |
| `base_mean_24h` | mean base load over the 24 h before the issue |
| `ev_lag_24h` | EV load of the same slot one day earlier (kWh) |
| `ev_lag_7d` | same slot one week earlier |
| `ev_mean_4w` | mean of the same slot over the previous 4 weeks |
| `ev_last` | EV load of the last observed slot |
| `ev_mean_24h` | mean EV load over the 24 h before the issue |
| `base_mean_28d` | mean base load over the 28 days before the issue (household level) |
| `ev_kwh_day_28d` | EV kWh per day over the 28 days before the issue |
| `ev_kwh_7d` | EV kWh over the last 7 days |
| `hours_since_session` | hours since the last charging session ended (capped at 336) |
| `km_since_session` | km driven since the last session ended |
| `session_in_progress` | 1 if the car is plugged in at the issue time |
| `session_elapsed_h` | hours since that session started |
| `price` | tariff at the target slot (€/kWh) |
| `price_rel_day` | tariff relative to that day's mean |
| `temperature_c` | air temperature at the target slot (°C) |
| `heating_degree_h` | max(15.5 − temperature, 0) |
| `cloud_cover_pct` | cloud cover at the target slot (%) |

## Repository contents

| File | Content |
|---|---|
| `demand_base.json`, `demand_ev.json` | the two XGBoost models (XGBoost JSON) |
| `model_config.json` | feature order per model, band table (residual quantiles by series × level × lead block × prediction size × resolution), rules, training windows, data fingerprint, library versions |
| `example.py` | short script: loads the sample data and runs the models (see *Installation and inference*) |
| `example_features.csv` | small open sample data set (see *Inputs and data*) |
| `requirements.txt` | the pinned environment in which the models run |
| `metrics.json` | walk-forward evaluation, acceptance targets, scenarios |
| `benchmark.json` | algorithm bake-off: per-seed results, rule, verdicts |
| `LICENSE` | MIT licence of the models and code (the sample data keeps its own licence, below) |

## Inputs and data

### Training data (open, CC BY 4.0, not included)

**Residential energy dataset with electric vehicles, PV generation and tariff variability in Ireland**: 30-min
import, export, PV, battery and tariff, plus annotated home-charging sessions and journeys of four "ambassador"
households (`id01`–`id04`) of the ESB Networks Dingle Electrification Project. No EV sub-meter exists: the EV series
is derived from the session logs, placed where the meter shows the load inside each plug-in window
(2.3 % of
the logged energy could not be placed). Weather: Open-Meteo historical archive (ERA5, CC BY 4.0), used as a perfect forecast.

Avgoloupis, D. et al. Residential Energy Dataset with Electric Vehicles, Photovoltaic Generation and Tariff Variability in Ireland. Scientific Data 13:834 (2026). https://doi.org/10.1038/s41597-026-07186-3

**Openly available on figshare under CC BY 4.0 ([doi:10.6084/m9.figshare.30294478.v7](https://doi.org/10.6084/m9.figshare.30294478.v7)), not bundled here.** Household identifiers are pseudonymous; do not attempt re-identification.

### Sample data (open): `example_features.csv`

384 ready-made feature rows of 2 simulated households from NREL's *Uncoordinated
PEV charging profiles* (200 US Midwest homes, 10-min load and EV-charging profiles, **CC BY 4.0**; Muratori, NREL,
[data.nlr.gov/submissions/69](https://data.nlr.gov/submissions/69)), aggregated to 30 min and put in this model's input
schema by `EV_Demand_External_Validation.ipynb` of the project repository. Timestamps are removed.

| Column | Meaning |
|---|---|
| `sample_home` | pseudonymous id of the simulated household |
| the features | as above; tariff, weather and driving distance do not exist in the source and are -999 (missing) |
| `base_kwh`, `ev_kwh`, `total_kwh` | the actual base load, EV charging and total of the target half-hour |
| `seasonal_naive_kwh` | the same slot one week earlier (the no-model reference) |

The sample is **out of domain**: simulated US homes, no tariff, weather or driving data. It shows how to load and
run the models, not how accurate they are (see *How good is it?*).

## Installation and inference

### Requirements

The models are XGBoost JSON files, a portable format: newer XGBoost releases load them too. The pins are the
reference run (Python 3.11):

```
# Environment in which the models run. They are XGBoost JSON files (portable: newer XGBoost releases load them),
# pinned to the reference run. Python 3.9–3.12 have wheels for these pins; 3.13 does not (numpy 1.26.4).
xgboost==2.1.3
numpy==1.26.4
pandas==2.2.3
```

### Run the bundled example

```bash
pip install -r requirements.txt
python example.py
```

It prints the first rows (actual, expected, P10, P90) and the error against seasonal-naive:

```
sample_home  lead_h  total_kwh  expected  p10  p90
   nrel_004     0.5       0.25      1.63 0.00 3.71
   nrel_004     1.0       0.13      1.42 0.39 2.71
   nrel_004     1.5       0.13      1.50 0.00 3.58
   nrel_004     2.0       0.13      1.57 0.00 3.65
   nrel_004     2.5       0.26      1.69 0.00 3.77
   nrel_004     3.0       0.14      1.58 0.00 3.66
   nrel_004     3.5       0.14      1.64 0.00 3.73
   nrel_004     4.0       0.26      1.88 0.03 3.97

n=384 | model MAE 0.987 kWh/30 min | seasonal-naive MAE 0.593 | P10-P90 coverage 84 %
```

### Forecast your own homes

Build one row per home × issue time × half-hour ahead, with the columns of `model_config.json` (`features.base`,
`features.ev`) from data available at the issue time; missing values are -999. With such rows (here the sample):

```python
import json
import numpy as np
import pandas as pd
import xgboost as xgb

config = json.load(open("model_config.json"))
rows = pd.read_csv("example_features.csv")  # your rows: the same columns
base_model = xgb.Booster(model_file="demand_base.json")
ev_model = xgb.Booster(model_file="demand_ev.json")
base = np.maximum(base_model.inplace_predict(rows[config["features"]["base"]].to_numpy(dtype=float)), 0)
ev = np.maximum(ev_model.inplace_predict(rows[config["features"]["ev"]].to_numpy(dtype=float)), 0)
total = base + ev  # expected kWh per half-hour
```

The band of a total is `total + offset`, with the offsets of its prediction-size bin in
`config["bands"]["total|household|<lead block>|30"]` (see `example.py`).

## Evaluation

### Walk-forward accuracy (pilot households)

Monthly expanding folds, May 2021 → Jan 2022: each month is forecast by models trained on everything before it,
issued every hour for every lead up to 24 h. Community of four homes, kWh per half-hour; the error-change columns
are relative to each no-model reference (negative = lower error).

| Series | MAE | RMSE | vs 4-week same-slot mean (MAE / RMSE) | vs 28-day mean (MAE) | vs seasonal-naive (MAE) | P10–P90 coverage |
|---|---|---|---|---|---|---|
| total | 1.634 | 2.174 | -6.3 % / -9.1 % | -10.0 % | -23.2 % | 78.9 % |
| base load | 0.721 | 0.976 | -10.9 % / -11.4 % | -13.0 % | -26.2 % | 79.0 % |
| EV | 1.402 | 1.975 | +3.2 % / -7.0 % | -22.3 % | -11.4 % | 77.9 % |

Acceptance targets of the service:

| # | Target | Result | Met |
|---|---|---|---|
| A1 | Community total MAE ≥ 15 % below seasonal-naive; daily energy nMAE < 25 % | 23.2 % below; daily energy nMAE 20.2 % | yes |
| A2 | Household total MAE ≥ 10 % below seasonal-naive for every home | lowest home 7.2 % below | **no** |
| A3 | P10–P90 coverage 80 ± 5 % (community and household) | community 78.9 %, household 79.1 % | yes |
| A4 | Daily peak timing within ±1 h on ≥ 40 % of days; peak-size MAE < 2.2 kWh/30-min | 29.3 % of days; size MAE 2.27 | **no** |
| A5 | Community EV RMSE below the best no-model reference | 1.975 vs 2.123 | yes |
| A6 | Monthly self-consumption-rate error < 10 pp (months with valid PV) | max 15.4 pp (6 of 9 months within) | **no** |

### How good is it?

A demonstrator that learns something real about EV-driven demand in four homes. It is not a validated general
predictor.

- **The real gain is modest:** against the strongest no-model reference (the 4-week same-slot mean) the MAE of
  community demand is 6.3 % lower, and that of base load
  10.9 % lower. Seasonal-naive is a weak yardstick, so the larger
  number against it overstates the skill.
- **Daily energy is an aggregation effect:** nMAE 20.2 % against
  19.7 % for a plain 28-day mean.
- **Peaks are under-forecast:** the expected value is smoother than reality (peak size
  -2.03 kWh on average); use the P90 peak, which covers the actual peak on
  63 % of days. Peak timing is within ±1 h on
  29 % of days.
- **Household half-hours are close to the noise floor**, and the heaviest EV user (id02) gains least.
- **The EV component** beats the references on RMSE but not on MAE: the model estimates the mean of a mostly-zero
  series, which MAE penalises.
- **No demonstrated transfer of this model** beyond these four homes: on the open sample (simulated US homes, out of
  domain) it is worse than seasonal-naive (example output above). `EV_Demand_External_Validation.ipynb` shows that
  the *method*, refitted on 200 simulated homes, beats the 4-week mean at household and transformer scale, and that
  this model, applied to them unchanged, does not. The refitted model is published as a reference model on simulated homes: [EnerTEF/EV-Service3-EV-Driven-Demand-Forecasting-NREL-Simulated-Homes](https://huggingface.co/EnerTEF/EV-Service3-EV-Driven-Demand-Forecasting-NREL-Simulated-Homes).

### Model selection — why XGBoost

scikit-learn GBR, LightGBM and XGBoost were trained on the same rows and features, with the same capacity translated
to each library and no per-library tuning, over three seeds and two folds (test Aug–Oct 2021 and Nov 2021–Jan 2022).
The rule was fixed before the run: lowest community total RMSE, but algorithms within the seed-to-seed range of the
best tie; a tie is decided in the order LightGBM, XGBoost, scikit-learn GBR (portable model files first).

| Algorithm | Community total RMSE (kWh/slot) [seed range] | Household EV RMSE | Interval score | Fit time per fold | Verdict |
|---|---|---|---|---|---|
| scikit-learn GBR | 2.157 [0.009] | 0.925 | 7.15 | 679 s | lowest RMSE |
| XGBoost | 2.175 [0.037] | 0.923 | 7.20 | 7 s | selected by the tie-break; RMSE +0.9 % vs scikit-learn GBR; within seed noise |
| LightGBM | 2.207 [0.029] | 0.936 | 7.20 | 6 s | RMSE +2.3 % vs scikit-learn GBR; outside seed noise |

**XGBoost is selected.** The data, not the algorithm, is the limit: the three are within about 2 %. Per-seed
results: `benchmark.json`.

## Reproduce the workflow

The models, the bake-off and this card are produced by `EV_Demand_Forecasting_Model.ipynb` in the project
repository ([TEF-EV-Service-3----EV-Driven-Demand-Forecasting-in-Energy-Communities](https://github.com/ENERTEF/TEF-EV-Service-3----EV-Driven-Demand-Forecasting-in-Energy-Communities));
`EV_Demand_Analysis.ipynb` holds the analysis behind the service and `EV_Demand_External_Validation.ipynb` the
validation on open data and this sample. The first two need the Dingle data (on figshare, above); the validation notebook
downloads its open data itself. Use Python 3.11 and the repository's pinned `requirements.txt`; the model notebook runs in about
80 minutes (the scikit-learn bake-off fits).

## Intended uses and limitations

**Intended use:** research and demonstration of EV-aware demand forecasts for residential energy communities:
expected demand with an uncertainty band, split into base load and EV charging, as input to peak management,
self-consumption and smart-charging studies. **Not intended for:** billing, safety-critical or grid-operational
control, or communities unlike the pilot's without re-validation.

- Four households only: household results are close to the noise floor and transformer-level accuracy is not shown
  on real data.
- The EV series is derived from session logs, not metered.
- Peaks are under-forecast by construction (expected values).
- Backtests use reanalysis weather as a perfect forecast; live use needs a weather forecast.
- The EV model needs about nine months of history (six gave a clear over-forecast in the bake-off).

## License and project references

Models and code: MIT (`LICENSE`). Part of the EnerTEF project ([huggingface.co/EnerTEF](https://huggingface.co/EnerTEF)),
TEF-EV experimentation facility, Service 3 (EV-Driven Demand Forecasting in Energy Communities, D2.2 §2.5.3).
Code and the full experiment: [TEF-EV-Service-3----EV-Driven-Demand-Forecasting-in-Energy-Communities](https://github.com/ENERTEF/TEF-EV-Service-3----EV-Driven-Demand-Forecasting-in-Energy-Communities). Data and attribution: the Dingle dataset
(figshare, CC BY 4.0, see above); the sample, NREL submission 69 (CC BY 4.0); weather, Open-Meteo (CC BY 4.0).

## Citation

- Avgoloupis, D. et al. Residential Energy Dataset with Electric Vehicles, Photovoltaic Generation and Tariff Variability in Ireland. *Scientific Data* 13:834 (2026). https://doi.org/10.1038/s41597-026-07186-3
- Avgoloupis, D. et al. Residential Energy Dataset with Electric Vehicles, Photovoltaic Generation and Tariff Variability in Ireland [data set], v7. figshare (2025). https://doi.org/10.6084/m9.figshare.30294478.v7 (CC BY 4.0)
- Muratori, M. Impact of uncoordinated plug-in electric vehicle charging on residential power demand — supplementary data. NREL (2017). https://data.nlr.gov/submissions/69
