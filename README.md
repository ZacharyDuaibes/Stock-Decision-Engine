# Stock Decision Engine

A local Python backend and CLI for ranking portfolio holdings by weight and evaluating user-entered price shocks. The API persists holdings in PostgreSQL, caches results in Redis, and supports a separate daily price import into TimescaleDB.

## Start the backend

From the repository root with Docker Compose installed:

```bash
docker compose up --build -d
```

The API listens on http://localhost:8000 with interactive documentation at http://localhost:8000/docs. Compose initializes the schema on first startup and keeps the database in a named volume. Stop the stack with `docker compose down`.

## Create and query a book

These examples use curl and jq. Supply decimal inputs as JSON strings. Each submission creates an immutable book. Duplicate symbols are merged after trimming whitespace and converting to uppercase. Values must be finite, nonnegative, in one currency, and sum to a positive total.

```bash
base=http://localhost:8000
book=$(curl -fsS "$base/books" -H 'Content-Type: application/json' -d '{
  "holdings":[{"symbol":"AAPL","market_value":"600"},{"symbol":"MSFT","market_value":"400"}]
}' | jq -er .book_id)
curl -fsS "$base/books/$book/weights"
curl -fsS "$base/books/$book/scenarios" -H 'Content-Type: application/json' \
  -d '{"shocks":[{"symbol":"AAPL","percent":"-20"}]}'
```

Weights, before/after shares, and portfolio impact are decimal strings in fractional units. This scenario returns a portfolio impact of −0.12 (−12%). AAPL contributes −12 percentage points and MSFT contributes zero. After weights are null if the book loses all value. The API returns 404 for an unknown book and 422 for invalid inputs.

## Import daily market data

Use Yahoo Finance symbols in the book. Dates are inclusive.

```bash
docker compose exec -T api python ingest.py "$book" 2024-01-02 2024-01-31
docker compose exec -T db psql -U portfolio -c 'SELECT * FROM daily_prices ORDER BY day DESC, symbol LIMIT 10'
```

The batch stores daily close and volume. It skips weekends, leaves missing sessions absent, and reports the number of rows written and malformed rows skipped. It exits nonzero for partial failures. Rerunning a range updates existing symbol/day pairs. A persistent rate limit stops the batch. Imported prices are independent of snapshot market values.

## CLI

With Python 3, run from the repository root. The standalone CLI uses only the standard library. Supply a CSV with `symbol` and `market_value` headers.

```bash
python3 portfolio.py examples/sample_holdings.csv
python3 portfolio.py examples/sample_holdings.csv --shock AAA -20 --shock BBB -10
```

The sample ranks AAA (50%), BBB (30%), then CCC (20%). The shocks produce a −13% portfolio move. Each optional `--shock SYMBOL PERCENT` sets a relative change for one holding. The minimum is −100%, and omitted symbols retain their starting values.

## Development checks

```bash
python3.12 -m venv .venv
. .venv/bin/activate
pip install -r requirements-dev.txt
ruff check .
python -m pytest
```

GitHub Actions runs lint, the tests, and a Compose smoke test on pushes and pull requests. See [architecture and roadmap](ARCHITECTURE.md) for component boundaries and limitations.

[MIT license](LICENSE).
