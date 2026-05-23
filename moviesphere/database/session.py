import os
from contextlib import contextmanager
from datetime import date, datetime
from decimal import Decimal
from pathlib import Path
from typing import Any, Dict, Iterable, Iterator, List, Optional, Sequence

import psycopg
from psycopg.rows import dict_row


PACKAGE_DIR = Path(__file__).resolve().parents[1]
PROJECT_ROOT = PACKAGE_DIR.parents[0]
RESOURCES_DIR = PACKAGE_DIR / "resources"
STATIC_DIR = PACKAGE_DIR / "static"


def _database_url() -> str:
    url = os.getenv("DATABASE_URL") or os.getenv("DB_URL")
    if url:
        if url.startswith("jdbc:"):
            url = url.removeprefix("jdbc:")
        return url

    host = os.getenv("DB_HOST", "localhost")
    port = os.getenv("DB_PORT", "5432")
    name = os.getenv("DB_NAME", "movies")
    return f"postgresql://{host}:{port}/{name}"


def connect() -> psycopg.Connection:
    kwargs: Dict[str, str] = {}
    username = os.getenv("DB_USERNAME") or os.getenv("PGUSER")
    password = os.getenv("DB_PASSWORD") or os.getenv("PGPASSWORD")
    if username:
        kwargs["user"] = username
    if password:
        kwargs["password"] = password
    return psycopg.connect(_database_url(), row_factory=dict_row, **kwargs)


def get_db() -> Iterator[psycopg.Connection]:
    with transaction() as conn:
        yield conn


@contextmanager
def transaction() -> Iterator[psycopg.Connection]:
    conn = connect()
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def jsonable(value: Any) -> Any:
    if isinstance(value, Decimal):
        return float(value)
    if isinstance(value, (datetime, date)):
        return value.isoformat()
    if isinstance(value, dict):
        return {key: jsonable(item) for key, item in value.items()}
    if isinstance(value, list):
        return [jsonable(item) for item in value]
    if isinstance(value, tuple):
        return [jsonable(item) for item in value]
    return value


def fetch_all(conn: psycopg.Connection, sql: str, params: Sequence[Any] = ()) -> List[Dict[str, Any]]:
    with conn.cursor() as cur:
        cur.execute(sql, params)
        return [dict(row) for row in cur.fetchall()]


def fetch_one(conn: psycopg.Connection, sql: str, params: Sequence[Any] = ()) -> Optional[Dict[str, Any]]:
    with conn.cursor() as cur:
        cur.execute(sql, params)
        row = cur.fetchone()
        return dict(row) if row is not None else None


def execute(conn: psycopg.Connection, sql: str, params: Sequence[Any] = ()) -> int:
    with conn.cursor() as cur:
        cur.execute(sql, params)
        return cur.rowcount


def execute_returning_one(conn: psycopg.Connection, sql: str, params: Sequence[Any] = ()) -> Dict[str, Any]:
    with conn.cursor() as cur:
        cur.execute(sql, params)
        row = cur.fetchone()
        if row is None:
            raise RuntimeError("Expected a returned row.")
        return dict(row)


def _split_sql_script(script: str) -> Iterable[str]:
    statement: List[str] = []
    in_string = False
    i = 0
    while i < len(script):
        char = script[i]
        if char == "'":
            statement.append(char)
            if in_string and i + 1 < len(script) and script[i + 1] == "'":
                statement.append(script[i + 1])
                i += 2
                continue
            in_string = not in_string
        elif char == ";" and not in_string:
            sql = "".join(statement).strip()
            if sql:
                yield sql
            statement = []
        else:
            statement.append(char)
        i += 1
    sql = "".join(statement).strip()
    if sql:
        yield sql


def execute_script(conn: psycopg.Connection, script: str) -> None:
    with conn.cursor() as cur:
        for statement in _split_sql_script(script):
            cur.execute(statement)
