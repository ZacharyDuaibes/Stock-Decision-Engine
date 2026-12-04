# Architecture

## Overview

Stock Decision Engine is an early-stage Python CLI. It loads a local snapshot of holdings, ranks positions by portfolio weight, and calculates the impact of user-supplied price shocks. It provides no price forecasts or trading recommendations.

## Data flow

```mermaid
flowchart TD
    File["Holdings CSV"] --> Load["CLI loads holdings and computes weights"]
    Load --> Sort["Sort by starting weight"]
    Sort --> Mode{"Shocks supplied?"}
    Mode -->|No| Rank["Format ranked weights"]
    Mode -->|Yes| Scenario["Apply shocks and recompute weights"]
    Rank --> Terminal["Terminal output"]
    Scenario --> Terminal
```

## Components

| Component | Responsibility | Code |
| --- | --- | --- |
| Holdings input | Supplies `symbol` and `market_value` for each position. | [Sample CSV](examples/sample_holdings.csv) |
| Holdings loader | Validates required columns and values, trims and uppercases symbols, combines duplicates, and returns each symbol’s share of total market value. | [`portfolio.py`](portfolio.py), `position_weights()` |
| CLI | Parses the CSV path and repeated `--shock SYMBOL PERCENT` arguments, validates shocks, sorts positions by starting weight, and runs the requested calculation. | [`portfolio.py`](portfolio.py), `main()` through `stressed_total` |
| Terminal output | Prints ranked weights or a scenario summary with portfolio impact, before and after weights, and per-position impact in percentage points. Both outputs use starting-weight order. | [`portfolio.py`](portfolio.py), `main()` print calls |

Each position’s contribution is its starting weight multiplied by its shock as a fraction. Unspecified shocks are zero. For example, a 50% position shocked by −20% contributes −10 percentage points. The CLI sums contributions for the portfolio impact and computes after weights by dividing each stressed position value by the stressed total.

## Decisions

| Context | Options | Decision and rationale | Trade-off |
| --- | --- | --- | --- |
| Runtime for a small local calculator | Python or a compiled executable | Python supplies argument parsing, CSV I/O, and decimal arithmetic in its standard library. | Requires a Python runtime. |
| Numeric representation for market values and shocks | `float`, integer cents, or `Decimal` | Parse directly to `Decimal` to represent common base-10 inputs exactly and support fractional values. | Division can still round. |
| Holdings snapshot format | CSV, JSON, or a database | CSV fits tabular holdings and works with spreadsheet exports. | Values are maintained manually and carry no currency, date, or account metadata. |
| First user interface | CLI, browser UI, or service | A one-shot CLI makes a run reproducible from the file path and arguments alone. | Output is human-readable text, with no structured response or persisted runs. |
| Scenario inputs | Explicit shocks or modeled price moves | Use one explicit shock per symbol so contributions can be checked directly against the inputs. | Scenarios have no assigned probability or modeled dependence between holdings. |

## Run and test

Requires Git and Python 3. Run the Python commands from the repository root.

```bash
git clone https://github.com/ZacharyDuaibes/Stock-Decision-Engine.git
cd Stock-Decision-Engine
python3 portfolio.py --help
python3 portfolio.py examples/sample_holdings.csv
python3 portfolio.py examples/sample_holdings.csv --shock AAA -20 --shock BBB -10
```

The ranking should print `AAA: 50.0%`, `BBB: 30.0%`, and `CCC: 20.0%` in that order. The shock example should print `Portfolio impact: -13.0%` with after weights of `46.0%`, `31.0%`, and `23.0%`, respectively. These are manual checks. The repo has no automated test suite, CI workflow, build, or lint configuration.

## Known limits

- Input is a single snapshot. The tool assumes a common currency and has no live prices, price history, currency conversion, or filings ingest.
- Market values must be finite and nonnegative, with a positive portfolio total. The file cannot represent short positions.
- Shocks are instantaneous changes to fixed positions. There is no trading or rebalancing, and holdings do not react to shocks applied to other symbols. A zero stressed total produces `N/A` for all after weights.
- Weights are rounded independently to one decimal place for display and may sum to slightly more or less than 100%.
- The script runs in memory and writes to the terminal. There is no backend, database, cache, forecasting model, or recommendation layer.

## Roadmap (planned, not built)

1. Add a backend with an API, a time-series store for market data, and a cache. Add automated tests, CI, and containers.
2. Estimate next-week realized volatility per holding. Measure forecast error against baselines such as the previous week’s realized volatility. In walk-forward evaluation, forecast each test week using only data available before that week. The target is return variability, with no price or direction forecast.
3. Feed volatility estimates into the scenario engine to size hypothetical shocks.
