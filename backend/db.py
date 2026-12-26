"""Neon PostgreSQL helpers."""
import os
from contextlib import contextmanager

import psycopg2
import psycopg2.extras


def _dsn():
    url = os.environ["DATABASE_URL"].strip()
    if "sslmode=" not in url and "localhost" not in url and "127.0.0.1" not in url:
        url += ("&" if "?" in url else "?") + "sslmode=require"
    return url


@contextmanager
def cursor():
    conn = psycopg2.connect(_dsn(), cursor_factory=psycopg2.extras.RealDictCursor, connect_timeout=15)
    try:
        with conn, conn.cursor() as cur:  # commits on success, rolls back on error
            yield cur
    finally:
        conn.close()


def one(sql, params=()):
    with cursor() as cur:
        cur.execute(sql, params)
        return cur.fetchone()


def all(sql, params=()):  # noqa: A001
    with cursor() as cur:
        cur.execute(sql, params)
        return cur.fetchall()


def run(sql, params=()):
    with cursor() as cur:
        cur.execute(sql, params)
        return cur.rowcount


def init():
    with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "schema.sql"), encoding="utf-8") as f:
        run(f.read())
