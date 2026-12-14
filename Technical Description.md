TEF_EV-EV_DRIVEN_DEMAND_FORECASTING
===================================

**EV-driven household and community demand forecasting for residential energy communities**

Overview (version 1.0)
----------------------

**TEF_EV-EV_DRIVEN_DEMAND_FORECASTING** forecasts the electricity demand of EV-owning households and of their
community, **split into household base load and EV charging**, for every lead from 30 minutes to 24 hours, with an
80 % uncertainty band, daily peaks, self-consumption indicators and smart-charging scenarios (D2.2 §2.5.3). It is built
on four real Irish households (ESB Networks Dingle Electrification Project: rooftop PV, a home battery from mid-2021,
a heat pump, an EV with a 7.4 kW home charger): 30-minute grid import and export, PV and tariff from 2019, and
738 charging sessions with 18,603 journeys from February 2021 to January 2022.

Three self-contained notebooks implement the service; they depend only on `requirements.txt`:

*   **`EV_Demand_Analysis.ipynb`**: the analysis and research record. It covers data quality and PV-logger outages,
    the session time zone, the EV series derived from the session logs, base load and EV charging, what the EVs did
    to demand, EV charging against local PV, and the references any forecast has to beat.

*   **`EV_Demand_Forecasting_Model.ipynb`**: the model. It covers the issue-time features, the algorithm
    selection, the walk-forward evaluation with the service's acceptance targets, the smart-charging scenarios, one
    complete forecast package, and the exported model with its Hugging Face card.

*   **`EV_Demand_External_Validation.ipynb`**: validation on open data (200 simulated homes with EV charging, NREL).
    It covers base/EV separation against the true split, transformer and community scale, the Dingle model zero-shot,
    It also adds the refitted models to the Hugging Face package as a reference model on simulated homes
    (`Data/models/simulated_homes/`) that anyone can rebuild.

Implemented AI Services
-----------------------

### The EV series and the components (analysis notebook)

*   **No EV sub-meter exists.** The EV series is derived from the session logs: each session's energy is placed as
    one block of its active charging time inside its plug-in window, **where the metered load is highest**. Cars are
    plugged in for 8–11 h (median) and charge for 2.5–4.3 h at about 6.7 kW, often on a night timer. Energy the
    meter cannot host is moved to spare load in the same window. The meter covers 93.7 % of the session energy before
    that move (80.5 % if placed at plug-in), and 2.3 % of the logged energy could not be placed at all.

*   **The logs are in UTC**: Irish local time fits the meter worse for every home (91.2 % against 93.7 %).

*   **Quality rules.** PV-logger outages run to whole months (id02 January–June 2020; June–July 2021 for three homes),
    so only their daylight half-hours are masked. A missing export at night is 0. Charger-level import before a home's
    log starts is masked from base-load training.

*   **What the EVs did to demand.** EV charging is 20–45 % of each home's demand. Against 2019–2020, the mean daily
    community peak rose from 4.74 to 8.32 kWh per half-hour, and the share of daily peaks in the cheap night band
    (00:00–08:00 UTC) rose from 9 % to 59 %. Only 19.8 % of the EV energy falls in daylight half-hours.

### Demand forecasting model (model notebook)

*   **Targets:** the expected base load and the expected EV charging of each half-hour (kWh), for every lead from
    0.5 to 24 h. Total demand is their sum and a community is the sum of its homes, so the parts always add up.

*   **Features (30; 28 for the EV model):**
    *   lead time;
    *   the calendar in Irish local time;
    *   lags of base and EV (yesterday's and last week's same slot, the 4-week same-slot mean, the latest slot, the
        last 24 h);
    *   28-day household levels;
    *   the EV state at the issue time (hours and km since the last session, a session in progress);
    *   the published tariff;
    *   temperature, heating degree-hours and cloud cover.

    Everything is known at the issue time; a leakage test changes all later data and checks that no feature moves.
    The EV model has **no day-of-year**: with under a year of EV history trees extrapolate it (the first bake-off run
    showed an over-forecast of 55–85 % in autumn).

*   **Uncertainty:** P10/P90 from out-of-sample residual quantiles (split-conformal), by prediction size, so a slot
    where charging is likely gets a wide band and a quiet slot a narrow one. Self-consumption, import and export are
    averaged over that distribution: netting the expected demand alone overstates self-consumption (Jensen's
    inequality; the worst monthly error fell from 33.4 to 15.4 pp).

*   **Scenarios:** the window's expected EV energy re-placed into the cheapest slots or onto PV surplus, each slot
    capped at 7.4 kW × the home's plug-in probability; the EV energy is conserved.

Algorithm selection
-------------------

scikit-learn `GradientBoostingRegressor`, **LightGBM** and **XGBoost** were compared as expected-value regressors for
both components:

*   **Setup:** the same rows and features, the same capacity translated to each library (300 trees, depth 4, learning
    rate 0.05, minimum leaf 40, row subsampling 0.85), no per-library tuning, three seeds, two folds (test Aug–Oct 2021
    and Nov 2021–Jan 2022).
*   **The rule, fixed before the run:** lowest community total RMSE; algorithms within the seed-to-seed range of the
    best tie, as does the runner-up if the best loses a lead block; a contender is dropped if its household EV RMSE or
    its interval score is more than 3 % worse than the best; ties go to LightGBM, then XGBoost, then GBR (portable
    model files first).

| Algorithm | Community total RMSE (kWh/slot), mean [seed range] | Household EV RMSE | Fit time per fold | Verdict |
|---|---|---|---|---|
| scikit-learn GBR | 2.157 [0.009] | 0.925 | about 9 min | lowest, tied with XGBoost |
| **XGBoost** | 2.175 [0.037] | 0.923 | 5 s | **selected by the tie-break** (+0.9 %, within seed noise) |
| LightGBM | 2.207 [0.029] | 0.936 | 4 s | outside seed noise (+2.3 %) |

The three are within about 2 % of each other: the data, not the library, is the limit. Per-seed results:
`Data/models/benchmark.json`.

Data Sources
------------

*   **Residential Energy Dataset with Electric Vehicles, Photovoltaic Generation and Tariff Variability in
    Ireland**: Avgoloupis, D. *et al.*, Scientific Data 13:834 (2026),
    [doi:10.1038/s41597-026-07186-3](https://doi.org/10.1038/s41597-026-07186-3). It holds 30-minute energy streams
    (`EnergyStreams/`), journeys and charging events (`JourneyCharge/`) and daily Open-Meteo irradiance. It describes
    four real households and is openly available on figshare under CC BY 4.0
    ([doi:10.6084/m9.figshare.30294478.v7](https://doi.org/10.6084/m9.figshare.30294478.v7)), but **not bundled in this
    repository**: copy the contents of its `Scientific Data/Dataset/` folder into `Data/` (git-ignored; skip
    `RawData/`, which duplicates `EnergyStreams/`), or set `DINGLE_DATASET_ROOT` to that folder.

*   **Weather:** the Open-Meteo historical archive (ERA5 reanalysis, CC BY 4.0), hourly temperature and cloud cover,
    used as a perfect forecast in the backtests.

*   **Open data:** NREL submission 69, *Uncoordinated PEV charging profiles* (Muratori, 2017,
    [data.nlr.gov/submissions/69](https://data.nlr.gov/submissions/69), CC BY 4.0). It has 200 simulated US Midwest
    households and the Level-2 charging of their 348 vehicles, in 10-minute steps for 2010. It is used for the
    external validation and as the training data of the reference model on simulated homes.

Results (version 1.0)
---------------------

Walk-forward evaluation, monthly expanding folds May 2021 → January 2022. Forecasts are issued every hour for every
lead up to 24 h, by models trained on everything before the month. The table is for the community, 30 min, in kWh per
half-hour; the change columns are the change in error (negative = better).

| Series | MAE | RMSE | vs 4-week same-slot mean (MAE / RMSE) | vs seasonal-naive (MAE) | P10–P90 coverage |
|---|---|---|---|---|---|
| total | 1.634 | 2.174 | −6.3 % / −9.1 % | −23.2 % | 78.9 % |
| base load | 0.721 | 0.976 | −10.9 % / −11.4 % | −26.2 % | 79.0 % |
| EV | 1.402 | 1.975 | +3.2 % / −7.0 % | −11.4 % | 77.9 % |

**How good is it?**

*   **The real gain is modest:** against the 4-week same-slot mean, the strongest no-model reference, the improvement
    is 6–11 %. Seasonal-naive is a weak yardstick, so the 23 % against it overstates the skill.
*   **Daily energy is an aggregation effect:** a 28-day mean does as well (19.7 % vs 20.2 % nMAE).
*   **Peaks are under-forecast** by about 2 kWh per half-hour, because the forecast is an expected value. Peak timing
    is within ±1 h on 29.3 % of days, and the size error is 2.27 kWh. Both beat every reference (21–27 % of days,
    2.52–2.66 kWh) but miss the targets (40 %, 2.2 kWh).
*   **The EV component** beats the references on RMSE but not on MAE: the model estimates the mean of a mostly-zero
    series, which MAE penalises.
*   **Self-consumption:** the worst monthly error is 15.4 pp, with 6 of 9 months within 10 pp.

Acceptance targets: A1, A3 and A5 are met; A2, A4 and A6 are missed (README §5.3 and §7.1).

Smart charging, with all the EV energy movable, the observed tariff and forecasts issued at 12:00:

*   EV charging cost falls by 26 % (cheapest slots) and 25 % (PV first).
*   The community peak **rises by about 34 %** in 87 % of the windows, because every home moves to the same cheap
    night slots (a rebound peak). Coordinated or staggered charging is the next step.

External validation
-------------------

`EV_Demand_External_Validation.ipynb` does not need the Dingle data. It downloads NREL submission 69 (CC BY 4.0,
MD5-verified) and turns the 200 simulated homes into the service's objects. Their meter shows base + EV, and the
charging blocks stand in for sessions.

*   **Separation against the true split** (refitted on 100 homes, February–September; tested on the other 100,
    October–December): the household error against the 4-week mean is −10.0 % (total, MAE), −11.2 % (base) and
    −10.4 % (EV, RMSE). Labels derived the Dingle way, from simulated session logs and the meter, cost the EV model
    nothing measurable (−0.1 % RMSE).
*   **Scale:** the normalised error of total demand falls from 68 % for one home to 18 % for 20 homes, 13 % for 50
    and 10 % for 100. The lead over the 4-week mean holds at about 9–10 % RMSE at every size.
*   **Transfer:** zero-shot, the published Dingle models reach 130 % household nMAE against 67 % for the 4-week mean.
    They do not transfer to other homes without refitting (other country, decade and tariff, and no weather or
    driving data).
*   **Reference model on simulated homes:** the refitted models are exported to `Data/models/simulated_homes/` with bands calibrated on the last
    8 weeks before their cutoff. On the unseen homes the household total error is −8.8 % (MAE) and −6.8 % (RMSE)
    against the strongest reference, the 28-day mean. P10–P90 coverage is 83.0 % per household and 88.0 % for the
    100-home group (too wide). On its sample, two of those homes, the model's MAE is 0.365 against 0.593
    for seasonal-naive.

Outputs (version 1.0)
---------------------

*   **The Hugging Face package in `Data/models/`:**
    *   the trained models `demand_base.json` and `demand_ev.json` (XGBoost JSON) and `model_config.json`;
    *   `metrics.json`, `benchmark.json`, the pinned `requirements.txt`, the `LICENSE` and the model card
        (`README.md`);
    *   in `simulated_homes/`, the reference model on simulated homes: its two models, `model_config.json`,
        `metrics.json` and sample, built by `EV_Demand_External_Validation.ipynb` (§7) from NREL submission 69 only.

    It goes to Hugging Face as
    [`EnerTEF/EV-Service3-EV-Driven-Demand-Forecasting-in-Energy-Communities`](https://huggingface.co/EnerTEF/EV-Service3-EV-Driven-Demand-Forecasting-in-Energy-Communities);
    the upload is opt-in (`EV_Demand_Forecasting_Model.ipynb` §10). Following the EnerTEF upload guidelines, the
    package also carries a short script, `example.py`, which runs both variants on their samples. The service
    model's `example_features.csv` holds 359 feature rows of the four Dingle homes (two forecasts issued in January
    2022, CC BY 4.0, pseudonymous ids, no timestamps). They come from the training period, so they show how to run
    the model, not how accurate it is. The reference model's sample is 384 rows of two NREL homes it did not see.
    To rebuild the package, run the validation notebook first, then the model notebook, which writes the card.

*   **The fingerprint in `model_config.json`:** checksums of the component series and of the features of fixed rows.
    The analysis and validation notebooks, and the SmartFlex service's tests, recompute them, so the copies of the
    pipeline cannot drift apart unnoticed.

How to run
----------

```bash
py -3.11 -m venv C:\venvs\s3          # Python 3.11; on Windows keep the venv path short (JupyterLab's paths)
C:\venvs\s3\Scripts\activate          # macOS / Linux: python3.11 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
jupyter lab                           # run the notebooks from the repository root
```

*   **Versions:** the libraries are pinned (Python 3.11.9 · numpy 1.26.4 · pandas 2.2.3 · scikit-learn 1.5.2 ·
    lightgbm 4.5.0 · xgboost 2.1.3).
*   **Runtime:** the model notebook takes about 80 minutes, almost all of it the scikit-learn fits of the bake-off;
    the analysis notebook takes a few minutes; the validation notebook takes about five minutes on its first run.
*   **Publishing to Hugging Face** (§10 of the model notebook) is opt-in. It needs a token that may write to the
    EnerTEF organisation (`hf auth login`; a fine-grained token must list EnerTEF under *Org permissions*).

Limitations and next steps
--------------------------

*   **Four households only.** Household half-hours are close to the noise floor. Transformer and community scale is
    shown on simulated open data, not on real EU homes; a pilot with more homes is the next step.

*   **The EV series is derived from the logs**, not metered. On the simulated homes the derivation costs nothing
    measurable, but real logs have more failure modes.

*   **Peaks** are under-forecast by construction. A dedicated daily-peak model is the lever for the peak targets.

*   **The EV model needs about nine months of history**; six gave a clear over-forecast in the bake-off's first fold.

*   **Backtest weather** is reanalysis used as a perfect forecast; live use needs a weather forecast.

*   **Mobility-log gaps** make "km since the last session" read 0 where journeys were not logged; masking them is
    open.

*   **The Dingle model does not transfer** to other homes without refitting. The method does.
