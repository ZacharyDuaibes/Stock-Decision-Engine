import hashlib
import json
import os
from decimal import DecimalException
from uuid import UUID

import redis
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field

import storage
from core import holdings, scenario, weights

app = FastAPI(title="Portfolio API")


class Holding(BaseModel):
    symbol: str
    market_value: str


class Book(BaseModel):
    holdings: list[Holding] = Field(min_length=1)


class Shock(BaseModel):
    symbol: str
    percent: str


class Scenario(BaseModel):
    shocks: list[Shock]


@app.post("/books", status_code=201)
def create_book(book: Book):
    try:
        values = holdings((h.symbol, h.market_value) for h in book.holdings)
        book_id = storage.save_book(values)
    except (ValueError, DecimalException, storage.psycopg.DataError) as exc:
        raise HTTPException(
            422, "Invalid holdings: " + str(exc).splitlines()[0]
        ) from exc
    return {"book_id": book_id}


def read_result(book_id, shocks=None):
    args = (
        None
        if shocks is None
        else sorted((s.symbol.strip().upper(), s.percent) for s in shocks)
    )
    digest = hashlib.sha256(json.dumps(args).encode()).hexdigest()
    key = f"portfolio:v1:{book_id}:{digest}"
    cache = redis.Redis.from_url(
        os.environ["REDIS_URL"], socket_connect_timeout=1, socket_timeout=1
    )
    try:
        cached = cache.get(key)
    except redis.RedisError:
        cached = None
    if cached:
        if not storage.book_exists(book_id):
            raise HTTPException(404, "Unknown book.")
        return json.loads(cached)
    values = storage.load_book(book_id)
    if not values:
        raise HTTPException(404, "Unknown book.")
    ranked = weights(values)
    if args is None:
        result = {
            "positions": [{"symbol": s, "weight": str(w)} for s, w in ranked.items()]
        }
    else:
        try:
            impact, rows = scenario(ranked, args)
        except (ValueError, DecimalException) as exc:
            raise HTTPException(422, str(exc)) from exc
        result = {
            "portfolio_impact": str(impact),
            "positions": [
                {
                    "symbol": s,
                    "before": str(w),
                    "after": str(after) if after is not None else None,
                    "contribution_pp": str(pp),
                }
                for s, w, after, pp in rows
            ],
        }
    try:
        cache.setex(key, 300, json.dumps(result))
    except redis.RedisError:
        pass
    return result


@app.get("/books/{book_id}/weights")
def book_weights(book_id: UUID):
    return read_result(book_id)


@app.post("/books/{book_id}/scenarios")
def book_scenario(book_id: UUID, request: Scenario):
    return read_result(book_id, request.shocks)
