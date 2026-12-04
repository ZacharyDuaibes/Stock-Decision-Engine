from decimal import Decimal
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

import api
from core import holdings, scenario, weights


def test_math():
    ranked = weights(holdings([(" a", "0.1"), ("A", "0.2"), ("B", "0.3")]))
    assert list(ranked.items()) == [("A", Decimal(".5")), ("B", Decimal(".5"))]
    impact, rows = scenario(ranked, [("a", "-20")])
    assert impact == Decimal("-.1") and rows[0][3] == -10
    assert rows[1][2] == Decimal(".5") / Decimal(".9")
    assert all(
        row[2] is None for row in scenario(ranked, [("a", "-100"), ("b", "-100")])[1]
    )


@pytest.mark.parametrize(
    "entries", [[("A", "-101")], [("A", "NaN")], [("Z", "4")], [("A", "1"), ("a", "2")]]
)
def test_bad_shocks(entries):
    with pytest.raises(ValueError):
        scenario({"A": Decimal(1)}, entries)


@pytest.mark.parametrize("value", ["0", "-1", "Infinity", "bad"])
def test_bad_values(value):
    with pytest.raises(ValueError):
        holdings([("A", value)])


def test_api(monkeypatch):
    client = TestClient(api.app)
    book_id = uuid4()
    db, cache = {}, {}

    def save(values):
        db[book_id] = values
        return book_id

    class Cache(dict):
        def setex(self, key, seconds, value):
            assert seconds == 300
            self[key] = value

    cache = Cache()
    monkeypatch.setenv("REDIS_URL", "redis://localhost")
    monkeypatch.setattr(api.redis.Redis, "from_url", lambda *a, **kw: cache)
    monkeypatch.setattr(api.storage, "save_book", save)
    monkeypatch.setattr(api.storage, "load_book", db.get)
    assert client.post("/books", json={"holdings": []}).status_code == 422
    assert client.post(
        "/books", json={"holdings": [{"symbol": "a", "market_value": "12"}]}
    ).json() == {"book_id": str(book_id)}
    url = f"/books/{book_id}"
    assert client.get(url + "/weights").json() == {
        "positions": [{"symbol": "A", "weight": "1"}]
    }
    body = {"shocks": [{"symbol": "a", "percent": "-20"}]}
    result = client.post(url + "/scenarios", json=body).json()
    assert Decimal(result["portfolio_impact"]) == Decimal("-.2")
    assert (
        result["positions"][0]["after"] == "1"
        and Decimal(result["positions"][0]["contribution_pp"]) == -20
    )
    assert (
        client.post(
            url + "/scenarios", json={"shocks": [{"symbol": "Z", "percent": "0"}]}
        ).status_code
        == 422
    )
    assert len(cache) == 2
    monkeypatch.setattr(api.storage, "book_exists", db.__contains__)
    monkeypatch.setattr(
        api.storage, "load_book", lambda _: pytest.fail("unexpected cache miss")
    )
    assert client.get(url + "/weights").status_code == 200
    assert client.post(url + "/scenarios", json=body).json() == result
    db.clear()
    assert client.get(url + "/weights").status_code == 404
    assert client.post(url + "/scenarios", json=body).status_code == 404
    monkeypatch.setattr(api.storage, "load_book", db.get)
    assert client.get(f"/books/{uuid4()}/weights").status_code == 404
