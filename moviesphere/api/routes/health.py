from datetime import datetime
from typing import Any, Dict, Optional

import psycopg
from fastapi import APIRouter

from moviesphere.api.responses import ok
from moviesphere.database.session import connect, fetch_one


router = APIRouter(prefix="/api", tags=["health"])


@router.get("/health")
def health() -> Dict[str, Any]:
    info: Dict[str, Any] = {
        "status": "UP",
        "timestamp": datetime.now().isoformat(),
        "aplicatie": "MovieSphere API",
        "versiune": "1.0.0",
    }
    conn: Optional[psycopg.Connection] = None
    try:
        conn = connect()
        version = fetch_one(conn, "SELECT version() AS version")
        table_count = fetch_one(
            conn,
            """
            SELECT COUNT(*) AS total
            FROM information_schema.tables
            WHERE table_schema = 'public' AND table_type = 'BASE TABLE'
            """,
        )
        db_version = str(version["version"]) if version else "unknown"
        info["database"] = "UP"
        info["dbVersion"] = db_version[:30]
        info["numarTabele"] = table_count["total"] if table_count else 0
    except Exception as exc:
        info["database"] = "DOWN"
        info["dbError"] = str(exc)
        info["status"] = "DEGRADED"
    finally:
        if conn is not None:
            conn.close()
    return ok(info)

