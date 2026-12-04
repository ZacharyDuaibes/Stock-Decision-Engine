# Architecture

## Overview and status

The local backend stores immutable holdings books, returns ranked position weights, and evaluates explicit price shocks. The standalone CSV CLI uses the same calculations. A separate batch imports daily close and volume. Neither input path provides trading recommendations or price forecasts.

## Data flow

```mermaid
flowchart TD
    CSV["Holdings CSV"] --> CLI
    CLI --> Core["Holdings and scenario math"]
    Core --> Output["Terminal output"]
    Client["HTTP client"] --> API
    API <--> Redis["Redis result cache"]
    API <--> DB["PostgreSQL holdings"]
    API <--> Core
    DB --> Batch["Price ingest"]
    Yahoo["Yahoo daily bars"] --> Batch
    Batch --> Prices["TimescaleDB daily_prices"]
    CI["GitHub Actions"] --> Tests["Lint and test suite"]
    CI --> Stack["Compose smoke test"]
    Stack --> API
```

## Components

| Component | Responsibility and connections | Code |
| --- | --- | --- |
| CLI | Reads UTF-8 CSV, invokes the core, and formats percentages for the terminal. | [portfolio.py](portfolio.py) |
| Calculations | Merges normalized tickers, preserves input order for ties, and ranks by descending weight. Each contribution equals starting weight times relative shock. After weights divide stressed values by their new total. | [core.py](core.py) |
| HTTP API | Accepts decimal strings, creates books, serves cached or computed results, and serializes decimal results as strings. | [api.py](api.py) |
| Persistence | Inserts a book in one transaction. An ordinal retains the first occurrence of each symbol. Daily bars are upserted by symbol and day in a separate hypertable. | [storage.py](storage.py), [schema.sql](schema.sql) |
| Batch import | Reads symbols from a stored book, requests daily bars sequentially, converts timestamps to exchange-local dates, and writes validated observations per symbol. | [ingest.py](ingest.py) |
| Local stack and CI | Compose starts the three services. Actions runs Ruff, pytest, and an HTTP smoke test that checks Redis entries, hypertable creation, and fixture bar upserts. | [compose.yaml](compose.yaml), [Dockerfile](Dockerfile), [checks.yml](.github/workflows/checks.yml), [tests](tests) |

## Decisions

| Context | Choice and rationale | Trade-off |
| --- | --- | --- |
| HTTP framework | FastAPI over Flask for request validation and generated OpenAPI docs. | The API depends on Pydantic types. |
| Price history | TimescaleDB over plain PostgreSQL for time partitioning alongside relational holdings in one database. | Deployment requires the extension. |
| Repeated reads | Redis over a process-local cache shares serialized weight and scenario responses across workers. Keys include a schema version, immutable book ID, and hash of sorted normalized symbol/percent pairs (or a separate weights marker). A replacement snapshot gets a new ID. Entries expire after 300 seconds. Before returning a cache hit, the API checks that the book still exists in PostgreSQL. A missing book returns 404. | Cache hits require one indexed database lookup. Equivalent percent spellings can occupy separate entries. Redis failure falls back to PostgreSQL and recalculation. |
| Price source | Yahoo Finance over Stooq for exchange timezone metadata and daily close and volume in one chart response. | The public endpoint can throttle, change, or omit observations. |
| CLI and HTTP | One shared Python core keeps tickers, ordering, validation, and shock calculations consistent. | Each adapter still handles its own input and output format. |
| Development environment | Docker Compose over host-installed services pins the database extension and packages the API runtime. | Developers need Docker for the full stack. |
| Money and inputs | Decimal arithmetic preserves base-10 input values. The CLI retains CSV for spreadsheet exports, while the API accepts JSON snapshots. | Division can round. The client supplies market values in a common currency. |

## Run and test

Start the stack with `docker compose up --build -d`. Create a book with `POST /books`, then use its ID with `GET /books/{id}/weights` or `POST /books/{id}/scenarios`. The [README](README.md) includes complete commands for HTTP calls, batch imports, CLI runs, and local checks.

Run `ruff check .` and `python -m pytest` with the development dependencies installed. The core tests cover decimal aggregation, rejection rules and wipeouts. A subprocess test checks the sample CLI output, including all three position rows and the −13.0% impact. HTTP tests cover valid cache hits and stale entries for missing books. Ingest tests use fixture rows and a simulated rate limit. The Compose smoke test imports fixture daily bars for a stored book, then reimports a corrected bar and checks both dates in TimescaleDB. CI makes no live price requests.

## Known limits

- Books represent long-only snapshots with positive total value. The backend has no editing, currency conversion, live valuation, or authentication. Compose exposes only the API on loopback.
- Shocks apply once per specified symbol and cannot fall below −100%. A total loss yields null after weights in JSON and `N/A` in the CLI. Display rounding can prevent printed weights from summing to exactly 100%.
- Ingest targets weekday instruments and uses the provider’s close field. Weekend bars are excluded, gaps are never filled, and missing trading days are indistinguishable from holidays without an exchange calendar. Market data does not revalue a book.
- The importer retries HTTP 429 twice with backoff or a numeric Retry-After of up to 60 seconds. Longer or unsupported retry instructions and exhausted retries stop the batch. Other provider failures are reported per symbol. Successfully committed symbols survive a partial run.
- The schema initializes on a fresh database volume. There is no migration runner or background scheduler.

## Roadmap (planned)

Build a small per-holding forecaster for next-week realized volatility. Evaluate it against baselines such as the previous week’s realized volatility using walk-forward splits. Use forecast magnitude to size hypothetical scenario shocks.
