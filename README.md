# EV-Driven Demand Forecasting in Energy Communities

**Service:** EV-Driven Demand Forecasting in Energy Communities  
**Service ID:** Service3  
**Version:** 1.0  
**Document Type:** Technical Manual

---

# Overview

This repository builds, evaluates and publishes models that forecast the electricity demand of EV-owning households
and of their community, **split into household base load and EV charging**, for every lead from 30 minutes to 24 hours
at 30- or 60-minute resolution. A forecast comes with a P10/P90 band, the expected daily peak (and a P90 peak),
self-consumption, import and export indicators, and smart-charging scenarios.

The models are trained and evaluated on four real Irish households (the ESB Networks Dingle Electrification Project:
rooftop PV, a home battery and a heat pump metered from mid-2021, and an EV with a 7.4 kW home charger) and validated on 200 simulated homes with EV
charging (NREL). Inputs are the homes' 30-minute electricity streams, their EV charging-session and journey logs, the
tariff, the calendar, and temperature and cloud cover. The same models are also trained on 100 of the simulated homes,
where the base/EV split is known exactly, and published in the same Hugging Face package as a reference model on simulated
homes (`Data/models/simulated_homes/`) that the validation notebook rebuilds end to end from data it downloads itself.

EV charging changes the demand of a community. In the analysis notebook, EV charging is 20–45 % of each home's demand,
the mean daily community peak rises from 4.74 to 8.32 kWh per half-hour against 2019–2020, and the share of daily peaks
in the cheap night band (00:00–08:00 UTC) rises from 9 % to 59 %. This is why the forecast separates base load from EV
charging.

**What this repository is not:** a running service. It contains three notebooks, the exported models (a Hugging Face
package) and a technical description. There is no API, scheduler or container; see [§7.2](#72-what-version-10-does-not-do).

---

# 1. Context & Definitions

| Term | Definition (as used in this repository) |
|---|---|
| **Energy Community** | A group of consumers that is forecast together. Here, the four Dingle homes; community demand is the sum of the homes' demand |
| **Base load** | A home's electricity demand without EV charging: `base = load − EV` |
| **EV charging load** | The EV's share of a home's demand. There is no EV sub-meter: the series is derived from the charging-session logs and the meter (§3.3) |
| **Aggregate (community) demand** | Total demand of the four homes: base load plus EV charging |
| **Disaggregated demand** | The split of demand into base load and EV charging. A home's heat pump is part of its base load |
| **EV Charging Session** | A charging event from the session log, with plug-in time, unplug time, active charging time and energy delivered |
| **Slot / timestamp** | One 30-minute interval on a regular UTC grid. Energy values are kWh per slot |
| **Issue time** | The moment a forecast is made. Only information before it is used |
| **Lead / Forecast horizon** | Time from the issue time to the end of the target slot: 0.5 h to 24 h |
| **Resolution** | Time step of the forecast: 30 or 60 minutes |
| **Self-Consumption Rate** | Share of PV energy consumed rather than exported. Here each home's PV is netted against that home's own demand, slot by slot |
| **Daily peak** | The largest half-hour demand (kWh per slot) of a UTC day |
| **Smart-charging scenario** | A what-if: a window's expected EV energy re-placed into other slots (§4). It does not control any charger |

## 1.1 Intended users

The forecasts are decision-support inputs for energy community managers, aggregators and distribution system operators,
for example to see when an evening or night peak is likely and what a smart-charging strategy would do to cost and
peak. This repository stops at the forecast and the scenario comparison: it does not control chargers, optimise
schedules, trade in markets or run grid operations. Those remain with the relevant stakeholders.

---

# 2. Scope of Version 1.0

**What is forecast.** The expected energy (kWh per 30-minute slot) of each home's base load and EV charging. Total demand
is their sum and a community is the sum of its homes, so the parts always add up.

**Horizons and resolution.** Every lead from 0.5 h to 24 h from any issue time, at 30- or 60-minute resolution.

**Levels.** One household, or the community of the four homes.

**Scenarios.** `baseline`, `smart_tariff` (EV energy re-placed into the cheapest slots) and `pv_aligned` (first into slots
with forecast PV surplus), with a participation share and three tariffs: `observed`, `flat` and `two_band`.

**Inputs.** 30-minute grid import, export, PV and battery flows and the tariff of each home, its EV session and journey
logs, the calendar (Irish local time and Irish public holidays), and temperature and cloud cover. The EV–PV interaction
enters through the self-consumption indicators and the `pv_aligned` scenario. Only 19.8 % of the EV energy falls in
daylight half-hours (analysis notebook).

**Outside this scope** (not implemented in version 1.0): see [§7.2](#72-what-version-10-does-not-do).

---

# 3. Data Description

## 3.1 Data sources

| Source | Use | Access |
|---|---|---|
| *Residential Energy Dataset with Electric Vehicles, Photovoltaic Generation and Tariff Variability in Ireland* (Scientific Data 13:834, 2026, [doi:10.1038/s41597-026-07186-3](https://doi.org/10.1038/s41597-026-07186-3)) | Training, evaluation and analysis: four real households | Open, CC BY 4.0, on figshare ([doi:10.6084/m9.figshare.30294478.v7](https://doi.org/10.6084/m9.figshare.30294478.v7)); not bundled here (§7) |
| Open-Meteo historical archive (ERA5 reanalysis, CC BY 4.0) | Hourly temperature and cloud cover at Dingle (52.14 °N, −10.27 °E), interpolated to 30 minutes | Downloaded on the first run, cached under `Data/weather-cache/` |
| NREL submission 69, *Uncoordinated PEV charging profiles* (Muratori, 2017, [data.nlr.gov/submissions/69](https://data.nlr.gov/submissions/69), CC BY 4.0) | External validation, and the training data of the reference model on simulated homes (`Data/models/simulated_homes/`): 200 simulated US Midwest homes and the Level-2 charging of their 348 vehicles | Downloaded and MD5-verified by the validation notebook into `Data/external/` |

## 3.2 Inputs read from the Dingle dataset

| File | Column | Content |
|---|---|---|
| `EnergyStreams/id0X_merged_30min*.csv` | `timestamp` | Slot timestamp (UTC) |
| | `as230_import_kWh`, `as230_export_kWh` | Grid import and export per 30 minutes |
| | `solar_kWh` | PV generation per 30 minutes |
| | `battery_charge_kWh`, `battery_discharge_kWh` | Home-battery flows per 30 minutes |
| | `elec_price` | Tariff at the slot (€/kWh) |
| | `heatpump_kWh` | Heat-pump consumption, metered from mid-2021 only; used only for the heat-pump share in the analysis notebook, not by the model |
| `open_meteo_dingle1.csv`, `open_meteo_dingle2.csv` | `date`, `allsky_sum` | Daily all-sky irradiance (Wh/m²); used only by the PV-logger outage rule (§3.3) |
| `JourneyCharge/idXX_Sorted_Mobility.csv` | `event_type` | `charging` (session) or `journey` |
| | `start_time`, `end_time` | Plug-in and unplug time of a session, or start and end of a journey (naive timestamps, read as UTC) |
| | `CHARGING_TIME`, `ENERGY` | Active charging time (hh:mm:ss) and energy delivered (kWh) of a session |
| | `Distance` | Distance of a journey (km) |

## 3.3 Derived series and quality rules

- **Load** = import + PV − export + battery discharge − battery charge, per home and slot.
- **EV series.** Each session's energy is placed as one block of its active charging time inside its plug-in window,
  **where the metered load is highest**. Energy the meter cannot host in a slot is moved to spare load elsewhere in the
  same window; energy that finds no room is dropped and counted (2.3 % of the logged energy). Before this move the meter
  covers 93.7 % of the session energy (80.5 % if placed at plug-in).
- **Base load** = load − EV series.
- **Time zone.** The session logs are read as UTC, which fits the meter better than Irish local time for every home
  (91.2 % against 93.7 %).
- **PV-logger outages.** A day with PV ≤ 0.1 kWh while the all-sky irradiance was ≥ 500 Wh/m² is an outage; only that
  day's daylight half-hours are masked. A missing export at night is taken as 0.
- **Unlogged charging.** Before a home's mobility log starts, half-hours importing ≥ 3 kWh are masked from base-load
  training.

## 3.4 Model features

A forecast row is one home, one issue time and one target slot. Every metered value used lies before the issue time; a
leakage check changes all later data and verifies that no feature moves. There are **30 features for the base-load
model and 28 for the EV model**, which has no day-of-year (with under a year of EV history the trees extrapolate it).

| Group | Features |
|---|---|
| Lead | `lead_h` |
| Calendar (Irish local time) | `slot_sin`, `slot_cos`, `dow`, `is_weekend`, `is_holiday`; base model only: `doy_sin`, `doy_cos` |
| Lags of base and EV load | `base_` and `ev_` + `lag_24h`, `lag_7d`, `mean_4w` (same slot, previous 4 weeks), `last`, `mean_24h` |
| Household levels | `base_mean_28d`, `ev_kwh_day_28d`, `ev_kwh_7d` |
| EV state at the issue time | `hours_since_session`, `km_since_session`, `session_in_progress`, `session_elapsed_h` |
| Tariff | `price`, `price_rel_day` (the published tariff at the target slot; dynamic days are assumed published day-ahead) |
| Weather | `temperature_c`, `heating_degree_h` (below 15.5 °C), `cloud_cover_pct` |

The model card in [`Data/models/README.md`](Data/models/README.md) defines each feature.

## 3.5 Data availability & format

| Parameter | Description |
|---|---|
| **Dingle data** | 4 homes, 2019-01-01 to 2022-02-02 (54,144 half-hours), 738 charging sessions (19,626 kWh) and 18,603 journeys from the mobility logs (February 2021 to January 2022); CSV |
| **Resolution** | 30-minute streams; session and journey events; hourly weather interpolated to 30 minutes |
| **Open validation data** | 200 simulated homes, 348 vehicles, 10-minute steps for 2010, aggregated to 30 minutes; Excel workbooks |
| **Published models** | One Hugging Face package: XGBoost JSON files, `model_config.json` and a small CSV sample (§6) for the service model; the same in `simulated_homes/` for the reference model |

---

# 4. Forecast Scope & Output Package

## Temporal scope

| Item | Version 1.0 |
|---|---|
| Leads | 0.5 h to 24 h |
| Resolution | 30 minutes or 60 minutes |
| Issue times | Any time, floored to the slot start. The evaluation issues every hour |

## Spatial scope

- **household level**: one of the four homes
- **community level**: the four homes together

Transformer-level groups of 20, 50 and 100 homes are evaluated only on the simulated NREL homes (validation notebook).

## How a forecast is produced

`forecast_package()` in [`EV_Demand_Forecasting_Model.ipynb`](EV_Demand_Forecasting_Model.ipynb) §8 returns one forecast
package for an issue time. Its parameters are `issue_time`, `horizon_hours` (up to 24), `level` (`community` or
`household`) with `household`, `resolution` (30 or 60), `strategy` (`baseline`, `smart_tariff`, `pv_aligned`),
`participation` and `tariff` (`observed`, `flat`, `two_band`). It depends on that notebook's state and is not a packaged
library or an API. Nothing depends on the wall clock, so equal requests give equal packages. There is no scheduler.

## Forecast output package

| Field | Content |
|---|---|
| `issue_time`, `valid_to`, `resolution_minutes`, `level`, `households` | Issue time and validity window of the forecast |
| `series` | Per interval: `total`, `base` and `ev`, each with `expected`, `p10` and `p90` (kWh per slot); `pv_kwh`; expected `import_kwh` and `export_kwh` |
| `peaks` | Per UTC day of the window: timestamp of the largest expected half-hour, its `expected_kwh`, and `p90_kwh` (the highest P90 value among that day's slots) |
| `self_consumption` | PV, self-consumed, import and export energy of the window and the self-consumption `rate` |
| `scenario` | Strategy, participation and tariff; EV energy and cost with the scenario and in the baseline; peak with the scenario and in the baseline |
| `data_quality` | `status` (`ok`, `degraded` or `insufficient_history`) and `warnings` |
| `traceability` | `forecast_id`, `model` (algorithm and version) and `inputs` (data sources) |

**Aggregate and disaggregated demand.** `total` is base load plus EV charging; the community series is the sum of the
homes.

**Peak demand.** The daily peak is the largest expected half-hour of the day in the window; `p90_kwh` is the value to use
for risk. The expected peak is under-forecast by construction (§7.1).

**Self-consumption.** The PV forecast of a home is the mean of the same slot over the previous 7 days. Import, export and
self-consumption are averaged over the household demand distribution (the band table's residual quantiles centred on the
expected value), because netting the expected demand alone overstates self-consumption (Jensen's inequality).

**Uncertainty.** P10/P90 is the prediction plus residual quantiles from 8 weeks the model did not train on
(split-conformal), by series, level, lead block, resolution and prediction size, so a slot where charging is likely gets
a wide band and a quiet slot a narrow one.

---

# 5. Evaluation Protocol & Metrics

## 5.1 Forecasting protocol

- **Walk-forward evaluation.** Monthly expanding folds, May 2021 to January 2022: each month is forecast by models
  trained on everything before it, issued every hour for every lead up to 24 h, scored at 30 and 60 minutes, per
  household and for the community. Daily energy, daily peaks and monthly self-consumption use the windows issued at
  00:00 UTC; the smart-charging scenarios use the windows issued at 12:00 UTC.
- **Issue-time information only.** Metered series, sessions and journeys before the issue time; the calendar, the
  published tariff and the weather for the target slot. The weather is the ERA5 reanalysis used as a *perfect forecast*,
  because archived forecasts do not reach back to 2021 at this site.
- **References, all available at the issue time:** persistence (same slot yesterday), seasonal-naive (same slot last
  week), the 4-week same-slot mean and the 28-day trailing mean. The 4-week mean is the strongest.
- **Determinism.** A repeated request gives an identical package, with the same `forecast_id`.

## 5.2 Data gaps and exceptions

- Slots with a missing observed or forecast value are not scored.
- PV-logger outages, night-time export gaps and unlogged charging are handled by the rules in §3.3.
- A home with under 28 days of history at the issue time gets the 4-week same-slot mean and the status
  `insufficient_history`.
- A package gets the status `degraded` with a warning when a home has meter readings for under 80 % of the last 24 h, or
  a PV-logger outage in the last 24 h.
- Gaps are masked, not imputed: there is no interpolation or seasonal averaging.

## 5.3 Metrics & acceptance targets

**Accuracy.** MAE, RMSE, bias, normalised MAE and the Winkler interval score, for total demand, base load and EV
charging, per household and for the community, overall and by lead block (0–6 h, 6–12 h, 12–24 h). Skill is the change
in MAE and RMSE against each reference.

**Daily metrics (community).** Daily energy nMAE, peak timing within ±1 h, peak-size MAE and bias, and how often the P90
peak covers the actual peak.

**Interval quality.** Coverage of the P10–P90 band.

**Self-consumption.** Monthly error of the self-consumption rate (percentage points) and of the import volume.

**Acceptance targets** (defined in the model notebook §6; the full results are in [§7.1](#71-results-external-validation-and-known-limitations)):

| # | Target | Result | |
|---|---|---|---|
| A1 | Community total MAE ≥ 15 % below seasonal-naive; daily energy nMAE < 25 % | 23.2 % below; 20.2 % | Met |
| A2 | Household total MAE ≥ 10 % below seasonal-naive for every home | lowest home (id02) 7.2 % below | Missed |
| A3 | P10–P90 coverage 80 ± 5 % (community and household) | community 78.9 %, household 79.1 % | Met |
| A4 | Daily peak timing within ±1 h on ≥ 40 % of days; peak-size MAE < 2.2 kWh per slot | 29.3 % of days; 2.27 | Missed |
| A5 | Community EV RMSE below the best no-model reference | 1.975 against 2.123 | Met |
| A6 | Monthly self-consumption-rate error < 10 pp (months with valid PV) | max 15.4 pp (6 of 9 months within) | Missed |

**Run time.** In the stored run of the model notebook, a 24 h community package took 33 ms and a repeat was identical.
Longer horizons are not produced, and availability is not measured because nothing is running as a service.

---

# 6. Deliverables of this Repository

## 6.1 Contents

- three notebooks (analysis, model, external validation) and [`Technical Description.md`](Technical%20Description.md);
- the Hugging Face package in `Data/models/`: the two XGBoost models (`demand_base.json`, `demand_ev.json`),
  `model_config.json`, `metrics.json`, `benchmark.json`, the model card, `example.py` with `example_features.csv`, a pinned
  `requirements.txt` and the `LICENSE`; its folder `simulated_homes/` holds the reference model on simulated homes (its two
  models, `model_config.json`, `metrics.json` and sample), built by the validation notebook from open data only;
- the pinned root `requirements.txt`.

`example.py` runs both variants on their samples of ready-made feature rows and predicts the expected demand with a
P10–P90 band; it does not build features from raw data. The service model's sample is 359 rows of the four Dingle homes,
two forecasts issued in January 2022. The model is trained on all the data, so these rows are in-sample: they show how
to run it, not how accurate it is (the walk-forward evaluation does that). The reference model's sample is two simulated
NREL homes it did not see, so its errors there are hold-out errors.

## 6.2 Configuration, versioning and retraining

`model_config.json` records the model version (1.0.0), the algorithm and hyperparameters, the feature order of each model,
the band table, the preprocessing rules, the training windows, the library versions and a data fingerprint. Retraining
means re-running `EV_Demand_Forecasting_Model.ipynb` on new data: it refits both models, recalibrates the bands and
re-exports `Data/models/` (§9 of the notebook). Monitoring and drift detection are not automated.

## 6.3 Data protection

The Dingle data is openly available on figshare (CC BY 4.0) but not bundled here: `Data/` is git-ignored except
`Data/models/`. Its household identifiers are pseudonymous; do not attempt re-identification. The package in `Data/models/` holds the trained models, the band tables, aggregate label statistics
and checksums, and its sample: 359 feature rows derived from the Dingle data (pseudonymous home ids, no timestamps), shared
under the dataset's CC BY 4.0 licence with attribution. `simulated_homes/` is built from open data only
(NREL submission 69, CC BY 4.0).

---

# 7. Implementation in this Repository (version 1.0)

| Path | Content |
| ---- | ------- |
| [`EV_Demand_Analysis.ipynb`](EV_Demand_Analysis.ipynb) | Analysis and research record: data quality and PV-logger outages, the session time zone, the EV series derived from the session logs, base load and EV charging, what the EVs did to demand (2019–2020 against the EV year), EV charging against local PV, the no-model references to beat |
| [`EV_Demand_Forecasting_Model.ipynb`](EV_Demand_Forecasting_Model.ipynb) | The model: issue-time features → algorithm selection → walk-forward evaluation and acceptance targets → smart-charging scenarios → one forecast package → export and the Hugging Face package |
| [`EV_Demand_External_Validation.ipynb`](EV_Demand_External_Validation.ipynb) | Validation on open data (200 simulated homes with EV charging, NREL): base/EV separation against the true split, transformer scale, the Dingle model zero-shot, and the reference model on simulated homes in `Data/models/simulated_homes/` — see [§7.1](#71-results-external-validation-and-known-limitations) |
| [`Technical Description.md`](Technical%20Description.md) | What was built, the algorithm selection and the results |
| `Data/models/` | The Hugging Face package: the two XGBoost models (portable JSON), `model_config.json` (feature order, band table, rules, data fingerprint), model card, `example.py` + `example_features.csv` (a short script that runs both variants, and a small Dingle sample), pinned `requirements.txt`, `LICENSE`, `metrics.json`, the algorithm bake-off `benchmark.json`, and in `simulated_homes/` the reference model on simulated homes (written by `EV_Demand_External_Validation.ipynb` §7) — for Hugging Face as [`EnerTEF/EV-Service3-EV-Driven-Demand-Forecasting-in-Energy-Communities`](https://huggingface.co/EnerTEF/EV-Service3-EV-Driven-Demand-Forecasting-in-Energy-Communities) (upload is opt-in, `EV_Demand_Forecasting_Model.ipynb` §10) |
| `requirements.txt` | Python dependencies (pinned, see Quickstart) |

**Data:** the model and analysis notebooks use the *Residential Energy Dataset with Electric Vehicles, Photovoltaic
Generation and Tariff Variability in Ireland* (Scientific Data 13:834, 2026,
[doi:10.1038/s41597-026-07186-3](https://doi.org/10.1038/s41597-026-07186-3)). It describes four real households and is
openly available on figshare under CC BY 4.0
([doi:10.6084/m9.figshare.30294478.v7](https://doi.org/10.6084/m9.figshare.30294478.v7)) but not bundled here: copy
`EnergyStreams/`, `JourneyCharge/` and `open_meteo_dingle*.csv` from figshare's `Scientific Data/Dataset/` folder
into `Data/` (git-ignored; skip `RawData/`, which duplicates `EnergyStreams/`), or set `DINGLE_DATASET_ROOT` to
that folder. Hourly weather comes from the
Open-Meteo historical archive (ERA5, CC BY 4.0), cached under `Data/weather-cache/`. The validation notebook needs
none of the Dingle data: it downloads NREL submission 69 (CC BY 4.0, about 125 MB, MD5-verified) into
`Data/external/` and builds `Data/models/simulated_homes/` from it.

**What it forecasts.** Household and community electricity demand **split into household base load and EV
charging**, for every lead from 30 minutes to 24 hours at 30- or 60-minute resolution, with P10/P90 bands, daily peaks,
self-consumption indicators and smart-charging scenarios (§4).

**Quickstart**

```bash
py -3.11 -m venv C:\venvs\s3          # Python 3.11; on Windows keep the venv path short (see below)
C:\venvs\s3\Scripts\activate          # macOS / Linux: python3.11 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
jupyter lab                           # open a notebook and run all cells from the repository root
```

The libraries are pinned to the reference run (Python 3.11.9 · numpy 1.26.4 · pandas 2.2.3 · scikit-learn 1.5.2 ·
lightgbm 4.5.0 · xgboost 2.1.3 · matplotlib 3.9.2). The published models are XGBoost JSON files, a portable format that
newer XGBoost releases also load; the pins make the notebooks reproduce the published numbers exactly. On Windows,
JupyterLab's files exceed the 260-character path limit inside a repository with this long name: create the virtual
environment at a short path (as above) or enable long paths. Runtime: the model notebook about 80 minutes (almost all
of it the scikit-learn fits of the bake-off), the analysis notebook a few minutes, the validation notebook about five
minutes on the first run. To rebuild the Hugging Face package, run the validation notebook first, then the model
notebook (it writes the card and the example, which cover both variants).

## 7.1 Results, external validation and known limitations

| Question | Result |
|---|---|
| **Which algorithm?** scikit-learn GBR vs LightGBM vs XGBoost, same rows and capacity, 3 seeds, 2 folds, rule fixed before the run | **XGBoost.** GBR scored lowest (community RMSE 2.157 kWh per half-hour) but XGBoost (2.175) is within seed noise of it, and the pre-agreed tie-break prefers its portable model files (LightGBM 2.207, outside seed noise). The data, not the algorithm, is the limit. |
| **How good is the forecast?** Walk-forward May 2021 → Jan 2022, every lead up to 24 h | Against the strongest no-model reference, the 4-week same-slot mean: community demand −6.3 % MAE and −9.1 % RMSE, base load −10.9 % MAE. Against seasonal-naive (a weak yardstick) −23.2 %. Daily energy is no better than a 28-day average (20.2 % vs 19.7 % nMAE), an aggregation effect. P10–P90 coverage 78.9 % (community) and 79.1 % (household). |
| **Acceptance targets** (§5.3) | Met: A1 (≥ 15 % below seasonal-naive; daily energy nMAE < 25 %), A3 (coverage 80 ± 5 %), A5 (EV RMSE below every reference). Missed: A2 (id02, the heaviest EV user, 7.2 % below seasonal-naive against 10 %), A4 (peak timing within ±1 h on 29.3 % of days against 40 %; peak-size MAE 2.27 against 2.2 kWh, better than every reference), A6 (worst monthly self-consumption error 15.4 pp against 10; 6 of 9 months within). |
| **What did the EVs do to demand?** (analysis notebook) | EV charging is 20–45 % of each home's demand. Against 2019–2020, the mean daily community peak rose from 4.74 to 8.32 kWh per half-hour and the share of daily peaks in the cheap night band (00:00–08:00 UTC) from 9 % to 59 %. Only 19.8 % of the EV energy falls in daylight half-hours. |
| **Can the method separate base load from EV charging when the truth is known?** 200 simulated NREL homes (true split known), refitted on 100, tested on 100 others | Yes: household error against the 4-week mean −10.0 % (total, MAE), −11.2 % (base), −10.4 % (EV, RMSE). Labels derived from session logs and the meter, the Dingle way, cost the EV model nothing measurable (−0.1 % RMSE). |
| **Does it hold at transformer and community scale?** Groups of 20, 50 and 100 of the unseen homes | The normalised error of total demand falls from 68 % (one home) to 18 % (20), 13 % (50) and 10 % (100); the lead over the 4-week mean holds at about 9–10 % RMSE at every size. |
| **Does the Dingle model transfer?** Zero-shot on the 100 NREL homes | **No.** Household nMAE 130 % against 67 % for the 4-week mean (other country, decade and tariff; no weather or driving data). The method transfers when refitted; the Dingle model does not. |
| **Is there a model anyone can rebuild?** The refitted models published in `Data/models/simulated_homes/`, open data only | Yes, as a reference for simulated homes. On the 100 unseen homes the household total error is −8.8 % (MAE) and −6.8 % (RMSE) against the strongest reference, the 28-day mean. P10–P90 coverage is 83.0 % per household and 88.0 % for the 100-home group (too wide). On its sample, two of those homes, its MAE is 0.365 against 0.593 for seasonal-naive. It cannot use tariff, weather or driving data, which this data lacks. |
| **What is smart charging worth?** All EV energy re-placed, observed tariff, 276 forecast windows | EV charging cost −26 % (cheapest slots) and −25 % (PV first), but the community peak **rises by about 34 %** in 87 % of windows: every home moves to the same cheap night slots (a rebound peak). |

**Known limitations**

- **Four households only.** Household half-hours are close to the noise floor; transformer and community scale is
  shown on simulated open data, not on real EU homes.
- **The EV series is derived**, not metered: placed where the meter shows the load inside each plug-in window
  (2.3 % of the logged energy could not be placed).
- **Peaks are under-forecast by construction**: the forecast is an expected value, smoother than reality (about
  −2 kWh per half-hour on the daily peak). Use the P90 peak for risk.
- **Six months of EV history is too few**: the bake-off's first fold, trained on February–July 2021, over-forecast
  autumn charging; with nine months the bias disappears.
- **Weather** in the backtests is ERA5 reanalysis used as a perfect forecast; live use needs a weather forecast.
- **The PV forecast** behind the self-consumption indicators is the mean of the same slot over the previous 7 days; it
  does not use the weather.
- **Public holidays** are a fixed list of Irish holidays from 2019 to January 2022.
- **Mobility-log gaps** (no journeys logged for id01 in Aug–Sep 2021 and id02 in Aug 2021) make "km since the last
  session" read 0 there.
- **No demonstrated transfer** of the Dingle model to other homes (see the table).

## 7.2 What version 1.0 does not do

- **No running service.** No API, authentication, rate limits, scheduler, batch upload, MQTT or other streaming input,
  container image, or cloud or cluster deployment. The forecast package is built by `forecast_package()` inside the
  model notebook; the Hugging Face package contains the models, not that function.
- **No horizon beyond 24 h** (no 24–48 h or week-ahead forecast) and **no 15-minute resolution**.
- **No transformer-level output.** Only household and community forecasts; transformer-sized groups are evaluated on
  simulated data only.
- **Only two components: base load and EV charging.** Heat-pump and other flexible loads are part of base load.
- **Inputs not used:** household profile or demographic data, local events, weather forecasts (ERA5 reanalysis stands in),
  and solar irradiance, wind or precipitation as model features.
- **Not measured:** week-ahead latency and service availability.
- **No control or market functions:** the scenarios re-place expected EV energy; nothing schedules chargers, optimises a
  portfolio or bids in a flexibility market.
- **Not provided:** lifecycle reports, API documentation, security or data-retention documentation, automated drift
  monitoring, federated learning.
