import os
from uuid import uuid4

import psycopg


def connect():
    return psycopg.connect(os.environ["DATABASE_URL"])


def save_book(values):
    book_id = uuid4()
    with connect() as conn, conn.cursor() as cur:
        cur.executemany(
            "INSERT INTO holdings VALUES (%s,%s,%s,%s)",
            [(book_id, i, s, v) for i, (s, v) in enumerate(values.items())],
        )
    return book_id


def book_exists(book_id):
    with connect() as conn:
        return conn.execute(
            "SELECT EXISTS (SELECT 1 FROM holdings WHERE book_id=%s)", (book_id,)
        ).fetchone()[0]


def load_book(book_id):
    with connect() as conn:
        rows = conn.execute(
            "SELECT symbol, market_value FROM holdings WHERE book_id=%s ORDER BY ordinal",
            (book_id,),
        ).fetchall()
    return dict(rows)


def save_prices(rows):
    with connect() as conn, conn.cursor() as cur:
        cur.executemany(
            """
            INSERT INTO daily_prices VALUES (%s,%s,%s,%s)
            ON CONFLICT (symbol, day) DO UPDATE SET close=excluded.close, volume=excluded.volume
        """,
            rows,
        )
