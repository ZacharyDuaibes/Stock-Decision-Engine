import argparse
import json
import sys
import time
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal, InvalidOperation
from urllib.parse import quote
from uuid import UUID
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

import httpx

import storage


def parse_prices(symbol, payload, start, end):
    chart = payload["chart"]
    if chart.get("error") or not chart.get("result"):
        raise ValueError("Provider returned no result")
    data = chart["result"][0]
    tz = ZoneInfo(data["meta"]["exchangeTimezoneName"])
    stamps = data.get("timestamp") or []
    if not stamps:
        return [], 0
    quote_data = data["indicators"]["quote"][0]
    closes, volumes = quote_data.get("close") or [], quote_data.get("volume") or []
    rows, skipped = [], 0
    for i, stamp in enumerate(stamps):
        try:
            day = datetime.fromtimestamp(stamp, tz).date()
            if not start <= day <= end or day.weekday() >= 5:
                continue
            close = Decimal(str(closes[i]))
            volume = volumes[i]
            if (
                not close.is_finite()
                or close <= 0
                or type(volume) is not int
                or not 0 <= volume < 2**63
            ):
                raise ValueError()
        except (
            TypeError,
            ValueError,
            IndexError,
            InvalidOperation,
            OverflowError,
            OSError,
        ):
            skipped += 1
            continue
        rows.append((symbol, day, close, volume))
    return rows, skipped


def fetch(client, symbol, start, end):
    # Pad the UTC boundaries, then filter by the exchange-local trading date.
    def midnight(day):
        return int(datetime.combine(day, datetime.min.time(), UTC).timestamp())

    params = {
        "interval": "1d",
        "period1": midnight(start - timedelta(days=1)),
        "period2": midnight(end + timedelta(days=2)),
    }
    for attempt in range(3):
        response = client.get(
            "https://query1.finance.yahoo.com/v8/finance/chart/"
            + quote(symbol, safe=""),
            params=params,
        )
        if response.status_code != 429 or attempt == 2:
            response.raise_for_status()
            return parse_prices(
                symbol, json.loads(response.content, parse_float=Decimal), start, end
            )
        delay = response.headers.get("Retry-After", "")
        if delay and (not delay.isdigit() or int(delay) > 60):
            response.raise_for_status()
        time.sleep(int(delay) if delay else 2**attempt)


def main():
    parser = argparse.ArgumentParser(
        description="Import daily close and volume for a holdings book."
    )
    parser.add_argument("book_id", type=UUID)
    parser.add_argument("start", type=date.fromisoformat)
    parser.add_argument("end", type=date.fromisoformat)
    args = parser.parse_args()
    if args.end < args.start:
        parser.error("end must be on or after start")
    symbols = storage.load_book(args.book_id)
    if not symbols:
        parser.error("unknown book")
    failed = False
    with httpx.Client(
        timeout=20, headers={"User-Agent": "portfolio-daily-ingest/1.0"}
    ) as client:
        for symbol in symbols:
            try:
                rows, skipped = fetch(client, symbol, args.start, args.end)
            except (
                httpx.HTTPError,
                ValueError,
                KeyError,
                IndexError,
                TypeError,
                ZoneInfoNotFoundError,
            ) as exc:
                print(f"{symbol}: {exc}", file=sys.stderr)
                failed = True
                if (
                    isinstance(exc, httpx.HTTPStatusError)
                    and exc.response.status_code == 429
                ):
                    break
                continue
            storage.save_prices(rows)
            print(f"{symbol}: {len(rows)} daily rows, {skipped} malformed rows skipped")
            failed |= bool(skipped)
    return int(failed)


if __name__ == "__main__":
    sys.exit(main())
