"""Run inside the CI Compose stack with the stored ABC book and date range."""

from datetime import date
from decimal import Decimal
from unittest.mock import patch

import httpx

import ingest
import storage


def run_import(timestamps, closes, volumes):
    def provider(request):
        assert request.url.path == "/v8/finance/chart/ABC"
        data = {
            "meta": {"exchangeTimezoneName": "UTC"},
            "timestamp": timestamps,
            "indicators": {"quote": [{"close": closes, "volume": volumes}]},
        }
        return httpx.Response(200, json={"chart": {"result": [data]}})

    client = httpx.Client(transport=httpx.MockTransport(provider))
    with patch.object(ingest.httpx, "Client", return_value=client):
        assert ingest.main() == 0


def stored_bars():
    with storage.connect() as conn:
        return conn.execute(
            "SELECT day, close, volume FROM daily_prices WHERE symbol=%s ORDER BY day",
            ("ABC",),
        ).fetchall()


if __name__ == "__main__":
    second, third = 1704153600, 1704240000
    unchanged = (date(2024, 1, 3), Decimal("26.75"), 300)
    run_import([second, third], [25.5, 26.75], [200, 300])
    assert stored_bars() == [(date(2024, 1, 2), Decimal("25.5"), 200), unchanged]
    run_import([second], [25.25], [210])
    assert stored_bars() == [(date(2024, 1, 2), Decimal("25.25"), 210), unchanged]
