# Multi-asset trend research

A five-ETF research pipeline for equities (SPY), Treasuries (TLT), gold (GLD), commodities (DBC) and real estate (VNQ). The first question is whether each signal could have been built from prices available on its decision date.

## Can a future quote rewrite yesterday’s price?

**20 synthetic shocks changed 90 earlier price cells under the old loader and zero after the fix.** A one-day lag on a trading signal cannot undo an earlier leak in its inputs.

| First quote arrives after | Trials | Earlier cells changed with backward fill | Forward fill only |
| --- | ---: | ---: | ---: |
| 1 session | 5 | 5 | 0 |
| 2 sessions | 5 | 10 | 0 |
| 5 sessions | 5 | 25 | 0 |
| 10 sessions | 5 | 50 | 0 |

Each trial masks the start of one series in a 12-row synthetic panel. Its first observed quote moves from 100 to 125. We count cells that change strictly before that observation. The [previous loader](https://github.com/Jialin-Eddie/Multi-Asset-Strategy/blob/b425be98235b0647dbfe617e072fceebda46bd90/src/data/loader.py) copied the shock backward into every leading gap. The [current loader](src/data/loader.py) leaves those cells missing.

### Reproduce offline

From the repository root, with Python 3.11+ and pandas installed (tested on Python 3.12 and pandas 2.2.3), run

```bash
python -m unittest tests.test_data.test_loader -v
```

The [regression suite](tests/test_data/test_loader.py) includes the old fill rule as a control. Tests use a disposable output directory and cover truncation, sparse rows, missing assets, CSV round trips and ambiguous date order.

**Scope.** These counts measure sensitivity to a constructed data error. They say nothing about its historical frequency or effect on returns. The check uses no market data, fitted parameters or held-out observations. Forward filling can still carry stale prices. A carried price alone does not establish that a trade was executable.

## What traded, and when?

[See the four missed months on the calendar](https://github.com/Jialin-Eddie/Jialin-Eddie/blob/26137b002371430c761caaf509786304e299c383/PORTFOLIO.md#trade-execution)

| Test | Earlier result → corrected result | Why the result changed |
| --- | --- | --- |
| [Weekly trades](tests/test_session_schedule.py) | 0 → 53 | The original rule looked for Sundays. |
| Monthly trades | 8 → 12 | Four calendar months began on weekends or holidays. |
| Daily trades | 252 → 252 | Each observed session was already eligible. |
| [Next daily turnover](tests/test_settled_weights.py) | 0 → 1/11 | In a 50/50 portfolio, one asset gained 20% and the other stayed flat. Restoring equal weights requires trading both legs. |
| [Fee on a 7% shock day](tests/test_cost_timing.py) | 18.32 bp → 5 bp | In the short sample with a ten-return window, the shock first enters the fee estimate on the following day. Appending 60 volatile days now leaves earlier fee estimates unchanged. |

The calendar test uses 2024 NYSE sessions, flat synthetic prices and distinct daily targets. Two prior sessions put the initial trade outside the count. December 30 opens ISO week 1 of 2025 and counts toward calendar year 2024. These are trade counts per simulation. No historical price series was opened.

The [schedule](src/backtest/schedule.py) takes the first supplied session in each week or month as the effective return date. Use complete, ordered exchange-local dates. A missing row can look like a holiday. A signal from the prior close does not guarantee a fill at that close.

With the project dependencies and pytest installed, run all three checks offline.

```bash
python -m pytest -q tests/test_session_schedule.py tests/test_settled_weights.py tests/test_cost_timing.py
```

Recompute older simulations before comparing returns, turnover or fees. The current `positions` field counts lagged signals and can differ from the number of assets held between rebalances.

## Research pipeline

| Stage | Implementation | What to inspect |
| --- | --- | --- |
| Universe and data | [Universe](config/universe.yaml) · [Download](src/data/downloader.py) · [Validation](src/data/validator.py) | Verify the actual sample dates, tickers returned, listings and missingness. |
| Cleaning | [Price loader](src/data/loader.py) | Require unique increasing dates. By default retain rows with at least three observed prices before carrying past observations forward. |
| Signal formation | [Trend filters](src/signals/trend_filter.py) | Inspect moving-average warm-up and missing observations before forming positions. |
| Execution | [Backtester](src/backtest/engine.py) | Trace lagged signals, rebalance dates, turnover and trading fees. The loader test does not validate execution. |
| Analysis | [Cost experiment](src/diagnostics/experiment_05_costs.py) · [Dashboard](README_DASHBOARD.md) | Inspect assumptions before interpreting older runs. Regenerate cached prices with the current loader. |

## Working with historical data

The repository excludes raw and processed price files. To regenerate the panel, install the research dependencies and the downloader’s additional import, then check the source and date range before requesting data.

```bash
python -m pip install -r requirements.txt pandas-datareader
python src/data/downloader.py
python src/data/loader.py
python src/data/validator.py
```

The loader reads `data/raw/multi_asset_prices.csv` and replaces `data/processed/prices_clean.csv`. Preserve any previous snapshot needed for comparison. The [dashboard guide](README_DASHBOARD.md) covers the separate web environment.

The [research protocol](RESEARCH_PROTOCOL.md) specifies training in 2006–2015, validation in 2016–2019 and a reserved 2020–2024 evaluation window. Record sample access and cost assumptions before comparing strategies. This audit leaves the performance question open.

## Contributions

Use a focused branch and the [PR checklist](.github/pull_request_template.md). Include a reproducible command, evidence, the failure criterion and any walk-forward or cost assumptions. Keep generated data and release artifacts outside Git.
