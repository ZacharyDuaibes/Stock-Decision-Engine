# Architecture

**Keep this document accurate with every later change to the system. Update the affected sections and move roadmap items into the current design only after they work.**

## Overview

Stock Decision Engine is an early implementation that runs locally. It reads a table of holdings and prints each position’s weight, meaning its share of total portfolio value. It can also apply price shocks, which are hypothetical percentage changes entered by the user. The output shows what those changes would do to the portfolio and to each holding’s weight. The tool does not predict stock prices or recommend what to buy, hold, trim, or sell.

## Data flow

The diagram follows one run of the command-line interface (CLI), which is the way a user runs the program by typing a command in a terminal.

```mermaid
flowchart TD
    File["Holdings CSV"] --> Load["Read values and compute weights"]
    Load --> Mode{"CLI received shocks?"}
    Mode -->|No| Rank["Rank by starting weight"]
    Mode -->|Yes| Scenario["Apply shocks and recompute weights"]
    Rank --> Terminal["Terminal output"]
    Scenario --> Terminal
```

## Components

| Component | What it does and how it connects | Where to start |
| --- | --- | --- |
| Holdings file | A CSV is a plain-text table with comma-separated columns. Each row supplies a symbol and the holding’s market value. The CLI reads this file at the start of each run. | [Sample holdings](examples/sample_holdings.csv) |
| Holdings loader | Checks the two required headers, normalizes symbols to uppercase, validates values, and sums duplicate symbols. Dividing each combined value by the portfolio total produces the weights passed to the CLI. | [`portfolio.py`](portfolio.py), `position_weights()` |
| Command-line tool | Reads the file path and optional `--shock SYMBOL PERCENT` arguments. It sorts by starting weight and either prints the ranking or calculates the scenario in memory. | [`portfolio.py`](portfolio.py), `main()` from `ArgumentParser` through `stressed_total` |
| Terminal output | Shows one line per holding in ranking mode. Scenario mode prints the portfolio move and a table with starting weight, new weight, and each holding’s contribution in percentage points. Rows keep their starting-weight order in both modes. | [`portfolio.py`](portfolio.py), `main()` at the `print()` calls |

For a shock, the code first turns a percentage into a fraction. It multiplies the starting weight by that fraction to get the contribution to the portfolio move. A holding with 50% weight and a −20% shock contributes −10 percentage points. The sum of the contributions is the portfolio impact. Adding each contribution to its starting weight gives its new value as a share of the **original** total. The code divides those values by their new sum to get the **after** weights.

## Decisions log

These records explain the trade-offs visible in the current implementation. The alternatives are comparisons for the reader, without assuming they were formally evaluated at the time.

| Context | Options considered here | Choice in the code | Why it fits | Trade-offs |
| --- | --- | --- | --- | --- |
| Read a small table, do arithmetic, and print results. | Python with included modules or a compiled language with a packaged executable. | A single Python script using only modules that come with Python. | Python already provides the argument parsing, CSV reading, file access, and decimal arithmetic this workflow needs. | Users need Python installed. There is no packaged executable. |
| Read money values from text and calculate weights. | Binary floating point (`float`), whole numbers in cents, or base-10 decimal arithmetic (`Decimal`). | Parse values and shock percentages directly as `Decimal`. | Common decimal inputs such as `0.1` can be represented directly. A cents-only input would also need a separate convention for fractional values and percentages. | Arithmetic is slower than with floats. Dividing can still round, and the output rounds to one decimal place. |
| Give the tool a snapshot of holdings. | CSV, a structured text format such as JSON, or a database. | Read a local CSV with `symbol` and `market_value` columns. | It is easy to inspect, edit, or export from a spreadsheet, and the sample is enough to run the tool. | Users supply and refresh their own data. The schema has no currency, date, or account fields. |
| Expose the ranking and shock calculations. | Local CLI, browser interface, or a service other programs can call. | A CLI that runs once per command. | A file path and optional shock arguments are enough to reproduce an example without running a server. | Results are formatted for a human reader. There is no structured response format or saved run history. |
| Calculate the effect of a scenario from one snapshot. | Explicit changes per symbol or a model that estimates related price moves. | Apply one user-entered shock per symbol and leave unspecified values as supplied. | Each holding’s contribution can be checked by hand from the starting weight and the input shock. | The calculation assigns no probability and does not model how positions move together. |

## Run and test

With Git and Python 3 installed, run these commands in a terminal. If you already cloned the repo, start from the repository root with the Python commands.

```bash
git clone https://github.com/ZacharyDuaibes/Stock-Decision-Engine.git
cd Stock-Decision-Engine
python3 portfolio.py --help
python3 portfolio.py examples/sample_holdings.csv
python3 portfolio.py examples/sample_holdings.csv --shock AAA -20 --shock BBB -10
```

Check that ranking prints `AAA: 50.0%`, `BBB: 30.0%`, and `CCC: 20.0%` in order. The shock example prints `Portfolio impact: -13.0%` and after weights of `46.0%`, `31.0%`, and `23.0%`. These are manual checks using the bundled sample. The repository contains no automated test suite, build or lint configuration, or workflow that runs checks on code changes.

## Known limits

- The program uses a single, manually supplied snapshot. It does not fetch prices, read filings, convert currencies, or track how values change over time.
- Negative market values are rejected, so the inputs cannot express short positions (positions that benefit when a price falls). A zero starting portfolio total is rejected.
- A shock is an instantaneous change with holdings kept fixed. There is no trading, rebalancing, or modeling of relationships between prices. A total wipeout leaves no denominator for after weights, so they display as `N/A`.
- Printed values round independently. Displayed weights can sum to slightly more or less than 100%.
- The script computes in memory and prints to the terminal. There is no server, database, cache, model, or recommendation layer.

## Explain it in an interview

### 30-second pitch

I built a Python command-line tool that reads a holdings file, shows which positions make up the largest share of a portfolio, and applies hypothetical price changes I enter. It reports the overall portfolio move and how the position weights change. For example, a 20% drop in a holding that makes up half the portfolio costs the portfolio 10 percentage points. The current version is a local calculator with no forecasts or trading recommendations.

### 2-minute pitch

I started with two questions I could answer from a single holdings snapshot. How much of the portfolio sits in each position, and what happens if I assume one or more of those prices change?

The program reads symbols and market values from a CSV. It trims and uppercases symbols, combines duplicates, validates the inputs, and divides each total by the portfolio value. I used Python’s decimal arithmetic because decimal values come straight from text, and common values like 0.1 can be represented directly. There is still rounding when a ratio repeats or when I format the output.

If I run it with just the file, it prints the weights from largest to smallest. If I pass shocks, it multiplies each starting weight by its shock to get that holding’s contribution to the overall move. In the sample, AAA starts at 50% and falls 20%, contributing −10 percentage points. BBB starts at 30% and falls 10%, contributing −3 more. CCC’s value stays fixed, but its share rises because the portfolio total shrinks. The output shows a −13% portfolio move and the new weights side by side with the starting weights.

It runs locally with modules that come with Python, and the sample makes the math easy to check by hand. The repo has manual examples and no automated suite. Everything it can say depends on the snapshot and the shocks I enter. It provides no market forecasts or buy or sell signals.

### Likely interview questions

| Question | Short answer |
| --- | --- |
| What does a user need to run it? | Python 3 and a CSV with `symbol` and `market_value`. The repo includes a sample. |
| How do you compute a position’s weight? | Divide its combined market value by the sum of all market values. |
| How do you handle duplicate symbols? | Trim spaces, uppercase the symbol, and add all matching values before computing weights. |
| Why use `Decimal`? | To represent base-10 inputs directly and avoid binary floating-point artifacts for common monetary values. Division can still round. |
| How do you compute the portfolio move? | Sum each starting weight multiplied by its shock as a fraction. Unshocked positions contribute zero. |
| Why can an unshocked position gain weight? | Its value stays the same while its share rises if the total portfolio value falls. |
| Which inputs are rejected? | Missing headers, blank symbols, invalid or negative values, a nonpositive total, unknown or repeated shock symbols, and shocks that are nonfinite or below −100%. |
| What happens if everything falls to zero? | The CLI prints a total loss and shows `N/A` for the after weights because the new total is zero. |
| What testing exists? | The sample supports manual checks of both commands. There is no automated suite in the repo. |
| Can the tool tell you what to trade? | No. Ranking describes what is in the file, and shock output describes the consequences of the changes the user supplied. |

## Roadmap (planned, not built)

1. **Backend.** Add an application programming interface (API) so other programs can request calculations, a time-series store for observations indexed by date, and a cache to reuse recent reads or results. Add automated tests and continuous integration (CI), which runs checks when code changes. Use containers to package the service and its dependencies for repeatable setup.
2. **Volatility forecast.** Build a small model that forecasts next-week realized volatility for each holding. Realized volatility measures how much returns actually fluctuated over a period. Compare forecast errors with baselines, meaning simple reference forecasts such as carrying forward the previous week’s volatility. Use walk-forward evaluation: at each historical cutoff, use only earlier data to make the forecast and compare it with what happened over the following week. The target is the size of fluctuations, with no price target or directional call.
3. **Scenario inputs.** Use those estimates to size hypothetical shocks in the scenario calculations. The forecasts would supply a scale for the scenarios, and the scenario calculation would show the effect of applying each assumed change.
