# Stock Decision Engine

**Status: Early implementation.** A local Python command-line tool that reads a holdings CSV (comma-separated values file), ranks positions by their share of total portfolio value, and calculates the effect of price changes you enter. It provides no market forecasts or trading recommendations.

## Run locally

Use Python 3. The tool uses only modules included with Python. From a terminal:

```bash
git clone https://github.com/ZacharyDuaibes/Stock-Decision-Engine.git
cd Stock-Decision-Engine
python3 portfolio.py examples/sample_holdings.csv
python3 portfolio.py examples/sample_holdings.csv --shock AAA -20 --shock BBB -10
```

The first command that runs Python prints `AAA: 50.0%`, `BBB: 30.0%`, and `CCC: 20.0%` on separate lines. The second prints:

```text
Portfolio impact: -13.0%
Symbol        Before     After   Impact (pp)
AAA            50.0%     46.0%         -10.0
BBB            30.0%     31.0%          -3.0
CCC            20.0%     23.0%          +0.0
```

Use the [sample CSV](examples/sample_holdings.csv) as a template. Your file must have `symbol` and `market_value` headers, nonempty symbols, and finite, nonnegative values with a positive total. Supply market values in one currency. The tool combines rows with the same symbol after trimming whitespace and converting it to uppercase.

Each `--shock SYMBOL PERCENT` supplies one hypothetical price change. For example, `-20` means a 20% drop. Repeat the option for different holdings. Unspecified holdings keep their input value. `After` is the holding’s share of the new total. `Impact (pp)` is its contribution to the portfolio move in percentage points. If the entire portfolio goes to zero, the new weights are shown as `N/A`.

## Roadmap (planned)

- Build a backend service with an API for other programs, a time-series store for dated market data, and a cache for reusing recent results. Add automated tests, continuous integration (CI) to run checks on code changes, and containers for repeatable setup.
- Build a small model to estimate next-week realized volatility for each holding, meaning how much its returns vary during that week. Compare it with simple baselines such as last week’s observed volatility using walk-forward evaluation, which forecasts one future period at a time using only data available beforehand.
- Use those estimates to size hypothetical shocks in the scenario calculations. The model’s target is the magnitude of fluctuation. It will provide neither a price target nor a prediction of direction.

See [ARCHITECTURE.md](ARCHITECTURE.md) for the current data flow, design decisions, testing status, and interview notes.

## License

[MIT](LICENSE). Project owner and contributor: Zachary Duaibes.
