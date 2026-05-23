from typing import Any, Dict, Optional

import psycopg
from fastapi import APIRouter, Body, Depends, Query, status

from moviesphere.api.responses import created, ok
from moviesphere.core.errors import MovieSphereError
from moviesphere.database.session import fetch_all, get_db
from moviesphere.schemas import ComentariuRequest
from moviesphere.services.movie_logic import add_actor_comment, add_comment, add_comment_options


router = APIRouter(prefix="/api", tags=["comentarii"])


@router.post("/comentarii", status_code=status.HTTP_201_CREATED)
def adauga_comentariu(
    request: ComentariuRequest,
    conn: psycopg.Connection = Depends(get_db),
) -> Dict[str, Any]:
    comment_id = add_comment(conn, request.idClient, request.idFilm, request.continut)
    add_comment_options(conn, comment_id, request.optiuniSelectate)
    return created(comment_id)


@router.get("/comentarii/optiuni")
def optiuni_predefinite(conn: psycopg.Connection = Depends(get_db)) -> Dict[str, Any]:
    rows = fetch_all(
        conn,
        "SELECT id, cod, eticheta, tip FROM optiuni_predefinite ORDER BY tip, eticheta",
    )
    return ok(rows)


@router.get("/comentarii/client/{client_id}")
def comentarii_client(client_id: int, conn: psycopg.Connection = Depends(get_db)) -> Dict[str, Any]:
    rows = fetch_all(
        conn,
        """
        SELECT cf.id, f.titlu, cf.continut, cf.sentiment, cf.data_comentariu,
               STRING_AGG(op.eticheta, ', ') AS optiuni
        FROM comentarii_filme cf
        JOIN filme f ON cf.id_film = f.id
        LEFT JOIN optiuni_selectate os ON os.id_comentariu = cf.id
        LEFT JOIN optiuni_predefinite op ON os.id_optiune = op.id
        WHERE cf.id_client = %s
        GROUP BY cf.id, f.titlu, cf.continut, cf.sentiment, cf.data_comentariu
        ORDER BY cf.data_comentariu DESC
        """,
        (client_id,),
    )
    return ok(rows)


@router.post("/comentarii/actor", status_code=status.HTTP_201_CREATED)
async def adauga_comentariu_actor(
    idClient: Optional[int] = Query(default=None),
    idActor: Optional[int] = Query(default=None),
    idFilm: Optional[int] = Query(default=None),
    continut: Optional[str] = Query(default=None),
    body: Optional[Dict[str, Any]] = Body(default=None),
    conn: psycopg.Connection = Depends(get_db),
) -> Dict[str, Any]:
    payload = body or {}
    client_id = payload.get("idClient", idClient)
    actor_id = payload.get("idActor", idActor)
    film_id = payload.get("idFilm", idFilm)
    content = payload.get("continut", continut)

    if client_id is None or actor_id is None or content is None or str(content).strip() == "":
        raise MovieSphereError("VALIDARE_ESUATA", "Date invalide", 400)

    add_actor_comment(conn, int(client_id), int(actor_id), int(film_id) if film_id is not None else None, str(content))
    return created()

