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
- simulated-data
- enertef
---

# Service 3 — EV-driven household demand, reference model on simulated homes (NREL)

## Model description

Two gradient-boosted regressors forecast the electricity demand of EV-owning households **split into household
base load and EV charging**: the expected kWh of each half-hour, for every lead from 30 minutes to 24 hours, from
features known at the forecast's issue time. Total demand is base + EV and a group of homes is the sum of its homes;
P10/P90 bands come from out-of-sample residual quantiles stored in `model_config.json`.

A **reference model on simulated homes** for EnerTEF TEF-EV Service 3 (EV-driven demand forecasting in energy
communities, D2.2 §2.5.3). It is trained on simulated homes whose base/EV split is known exactly, so its separation of EV charging from base load is checked against the truth; it is tested on 100 unseen homes, is rebuilt end to end by one notebook from data it downloads itself, and its sample is in domain.
It is a reference, not a better forecaster: the simulated data has no tariff, weather or driving, so 7 of its features are constant and unused (below).
The service's model, with the same features, parameters and band method, trained on four real Irish homes (the Dingle dataset), is [EnerTEF/EV-Service3-EV-Driven-Demand-Forecasting-in-Energy-Communities](https://huggingface.co/EnerTEF/EV-Service3-EV-Driven-Demand-Forecasting-in-Energy-Communities).

| Field | Value |
|---|---|
| Algorithm | XGBoost, 2 regressors (base, EV), squared-error objective: `{"objective": "reg:squarederror", "tree_method": "hist", "n_estimators": 300, "max_depth": 4, "learning_rate": 0.05, "min_child_weight": 40, "subsample": 0.85, "random_state": 42}`. Chosen by the bake-off of the deployed model and reused unchanged |
| Target | expected kWh per 30-min slot (base load, EV charging) |
| Features | 30 (base model), 28 (EV model: no day-of-year); 7 are constant in this data and unused (below) |
| Training window | 100 simulated homes, forecasts issued 2010-01-29 → 2010-09-29 at 00:00, 06:00, 12:00, 18:00; 150,000 rows per model |
| Version | 1.0.0 (2026-11-19) |

### Features (order matters; `model_config.json` lists each model's order)

Missing values are -999. A row is one issue time × one target half-hour.

| Feature | Meaning |
|---|---|
| `lead_h` | hours from the issue time to the end of the target half-hour (0.5–24) |
| `slot_sin` | time of day of the target slot (sine) |
| `slot_cos` | time of day (cosine) |
| `dow` | day of week of the target slot (Monday 0) |
| `is_weekend` | 1 on Saturday / Sunday |
| `is_holiday` | 1 on a public holiday — *constant in the training data, so unused* |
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
| `km_since_session` | km driven since the last session ended — *constant in the training data, so unused* |
| `session_in_progress` | 1 if the car is charging at the issue time |
| `session_elapsed_h` | hours since that session started |
| `price` | tariff at the target slot — *constant in the training data, so unused* |
| `price_rel_day` | tariff relative to that day's mean — *constant in the training data, so unused* |
| `temperature_c` | air temperature at the target slot (°C) — *constant in the training data, so unused* |
| `heating_degree_h` | max(15.5 − temperature, 0) — *constant in the training data, so unused* |
| `cloud_cover_pct` | cloud cover at the target slot (%) — *constant in the training data, so unused* |

## Repository contents

| File | Content |
|---|---|
| `demand_base.json`, `demand_ev.json` | the two XGBoost models (XGBoost JSON) |
| `model_config.json` | feature order per model, band table (residual quantiles by series × level × lead block × prediction size × resolution), training and test windows, library versions |
| `example.py` | short script: loads the sample data and runs the models (see *Installation and inference*) |
| `example_features.csv` | small sample data set of homes the models did not see (see *Inputs and data*) |
| `requirements.txt` | the pinned environment in which the models run |
| `metrics.json` | hold-out accuracy against no-model references, band coverage, the sample's numbers |
| `LICENSE` | MIT licence of the models and code (the data keeps its own licence, below) |

## Inputs and data

### Training data (open)

NREL's *Uncoordinated PEV charging profiles* (Muratori, NREL, submission 69, **CC BY 4.0**): 200 households drawn
from the 2009 RECS survey for the US Midwest, with 10-minute household demand and the Level-2 (6.6 kW) charging of
their 348 vehicles as separate series, for the simulated year 2010. Aggregated to 30 minutes; the household profile
is base load and the charging profile is the EV series, so the split is known exactly. The homes are split at random
into 100 for training and 100 for testing. The data has no tariff, weather,
PV, holidays or driving distances, and no plug-in times: continuous charging blocks stand in for sessions.

### Sample data: `example_features.csv`

384 ready-made feature rows of 2 test homes (nrel_004, nrel_005) that the models did not
see in training: four forecasts issued at 00:00 in October–December, every lead up to 24 h. Timestamps are removed.
CC BY 4.0, from NREL submission 69, put in the models' input schema by `EV_Demand_External_Validation.ipynb`. The
sample is **in domain**, so the example's errors are real hold-out errors, of a small sample.

| Column | Meaning |
|---|---|
| `sample_home` | pseudonymous id of the simulated household |
| the features | as above |
| `base_kwh`, `ev_kwh`, `total_kwh` | the actual base load, EV charging and total of the target half-hour |
| `seasonal_naive_kwh` | the same slot one week earlier (the no-model reference) |

## Installation and inference

### Requirements

The models are XGBoost JSON files, a portable format: newer XGBoost releases load them too. The pins are the
reference run (Python 3.11.9):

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
   nrel_004     0.5       0.25      0.34 0.16 0.53
   nrel_004     1.0       0.13      0.39 0.06 0.79
   nrel_004     1.5       0.13      0.38 0.05 0.78
   nrel_004     2.0       0.13      0.34 0.15 0.53
   nrel_004     2.5       0.26      0.31 0.12 0.49
   nrel_004     3.0       0.14      0.32 0.13 0.51
   nrel_004     3.5       0.14      0.29 0.10 0.47
   nrel_004     4.0       0.26      0.29 0.10 0.47

n=384 | model MAE 0.365 kWh/30 min | seasonal-naive MAE 0.593 | P10-P90 coverage 86 %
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
`config["bands"]["total|household|<lead block>|30"]` (see `example.py`). The community bands
(`total|community|…`) are calibrated on sums of 100 homes and do not fit groups of
another size.

## Evaluation

### Hold-out accuracy (homes the models did not see)

Protocol: trained on 100 simulated homes (issues Feb–Sep at 00, 06, 12 and 18 h); tested on the 100 other homes, Oct–Dec, issues 00:00 and 12:00, every lead 0.5–24 h, 30 min; bands from a twin model trained without the last 56 days before the cutoff. kWh per half-hour; the change columns are the change in error against each
no-model reference (negative = lower error).

**Household** (100 homes, each forecast on its own):

| Series | MAE | RMSE | vs 4-week same-slot mean (MAE / RMSE) | vs 28-day mean (MAE / RMSE) | vs seasonal-naive (MAE) | P10–P90 coverage |
|---|---|---|---|---|---|---|
| total | 0.512 | 0.841 | -10.0 % / -10.5 % | -8.8 % / -6.8 % | -24.0 % | 83.0 % |
| base load | 0.221 | 0.340 | -11.2 % / -10.3 % | -11.6 % / -9.0 % | -27.0 % | 84.9 % |
| EV | 0.417 | 0.769 | -1.2 % / -10.4 % | -6.7 % / -3.0 % | -6.2 % | 82.3 % |

**Group of 100 homes** (the sum, as a transformer or community would see it):

| Series | MAE | RMSE | vs 4-week same-slot mean (MAE / RMSE) | vs 28-day mean (MAE / RMSE) | vs seasonal-naive (MAE) | P10–P90 coverage |
|---|---|---|---|---|---|---|
| total | 8.738 | 11.447 | -9.0 % / -9.0 % | -68.1 % / -64.3 % | -25.4 % | 88.0 % |
| base load | 5.395 | 6.840 | -9.7 % / -8.4 % | -59.7 % / -56.7 % | -18.0 % | 90.9 % |
| EV | 6.674 | 9.029 | -5.8 % / -6.6 % | -58.3 % / -52.2 % | -26.3 % | 78.7 % |

### How good is it?

- **Against the strongest no-model reference** the household total error changes by -8.8 % in MAE
  (the 28-day mean) and -6.8 % in RMSE (the 28-day mean); the EV component by -3.0 % in RMSE (the 28-day mean).
- **Groups of homes:** summed over the 100 test homes, the normalised MAE of total demand
  is 10.2 %, against 11.2 % for the
  4-week same-slot mean; for one home it is 59.9 %. Half-hours of one home are close to the
  noise floor.
- **Bands** (nominal 80 %): P10–P90 coverage of the total is 83.0 % for a
  household (within 80 ± 5 %) and 88.0 % for
  the group (outside 80 ± 5 %: too wide). The bands are calibrated on August–September and
  applied to October–December.
- **On the bundled sample** the model's MAE is 0.365 kWh per half-hour against
  0.593 for seasonal-naive (example output above).
- **The EV component** is a mostly-zero series: the model estimates its mean, which RMSE rewards and MAE does not.
- **Not demonstrated:** real homes, other countries or years, homes with PV, batteries, tariffs or smart charging.
  The deployed Service 3 model, trained on Irish homes, does not transfer to these homes; this model is not
  expected to transfer to real homes without refitting either.

### Model selection

Not re-run here. The algorithm and its parameters are those the deployed Service 3 model selected in its bake-off
(scikit-learn GBR, LightGBM and XGBoost under a rule fixed before the run); they are reused unchanged, so the two
models differ only in their training data.

## Reproduce the workflow

`EV_Demand_External_Validation.ipynb` in the project repository
([TEF-EV-Service-3----EV-Driven-Demand-Forecasting-in-Energy-Communities](https://github.com/ENERTEF/TEF-EV-Service-3----EV-Driven-Demand-Forecasting-in-Energy-Communities)) builds this package (§2, §3 and §7). It needs only open data: it downloads
NREL submission 69 (about 125 MB, MD5-verified). Use Python 3.11 and the repository's pinned `requirements.txt`; the
notebook runs in about five minutes the first time.

## Intended uses and limitations

**Intended use:** research, teaching and benchmarking of EV-aware demand forecasting: a model, a feature contract and
an evaluation that anyone can reproduce from open data, and a starting point for refitting on other homes.
**Not intended for:** forecasting real homes without refitting and re-validation, billing, safety-critical or
grid-operational control.

- Simulated homes (US Midwest, 2010) with uncoordinated charging: real charging is less regular and responds to
  tariffs and smart charging, which this data does not contain.
- 7 features are constant in the training data (`is_holiday`, `km_since_session`, `price`, `price_rel_day`, `temperature_c`, `heating_degree_h`, `cloud_cover_pct`): the model
  cannot respond to tariffs, weather, holidays or driving.
- One simulated year: trained on forecasts issued in February–September and tested in October–December, so the base
  model's day of year has not seen the test months.
- Community bands are calibrated on sums of 100 homes only.

## License and project references

Models and code: MIT (`LICENSE`). Part of the EnerTEF project ([huggingface.co/EnerTEF](https://huggingface.co/EnerTEF)),
TEF-EV experimentation facility, Service 3 (EV-Driven Demand Forecasting in Energy Communities, D2.2 §2.5.3).
Code and the full experiment: [TEF-EV-Service-3----EV-Driven-Demand-Forecasting-in-Energy-Communities](https://github.com/ENERTEF/TEF-EV-Service-3----EV-Driven-Demand-Forecasting-in-Energy-Communities). Data and attribution: NREL submission 69
(CC BY 4.0), training data and sample.

## Citation

- Muratori, M. Impact of uncoordinated plug-in electric vehicle charging on residential power demand. *Nature Energy* 3 (2018). https://doi.org/10.1038/s41560-017-0074-z
- Muratori, M. Impact of uncoordinated plug-in electric vehicle charging on residential power demand — supplementary data. NREL (2017). https://data.nlr.gov/submissions/69
