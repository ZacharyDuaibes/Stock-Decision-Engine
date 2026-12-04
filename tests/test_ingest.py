from datetime import UTC, date, datetime

import httpx
import pytest

import ingest


def test_incomplete_rows_and_weekend():
    stamps = [datetime(2024, 1, i, tzinfo=UTC).timestamp() for i in range(1, 8)]
    data = {
        "meta": {"exchangeTimezoneName": "UTC"},
        "timestamp": stamps,
        "indicators": {
            "quote": [{"close": [12, None, 0, 3, 5, 5, 5], "volume": [0, 10, 11, -3]}]
        },
    }
    rows, bad = ingest.parse_prices(
        "A", {"chart": {"result": [data]}}, date(2024, 1, 1), date(2024, 1, 7)
    )
    assert rows == [("A", date(2024, 1, 1), 12, 0)] and bad == 4


def test_rate_limit(monkeypatch):
    delays = []
    monkeypatch.setattr(ingest.time, "sleep", delays.append)
    with httpx.Client(
        transport=httpx.MockTransport(lambda req: httpx.Response(429))
    ) as client:
        with pytest.raises(httpx.HTTPStatusError):
            ingest.fetch(client, "A", date(2024, 1, 1), date(2024, 1, 2))
    assert delays == [1, 2]
