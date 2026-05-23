from typing import Any, Dict

import psycopg
from fastapi import APIRouter, Depends, status

from moviesphere.api.responses import created, ok
from moviesphere.database.session import fetch_all, get_db
from moviesphere.schemas import ActualizeazaVotRequest, VizualizareRequest
from moviesphere.services.movie_logic import add_viewing, finalize_viewing, update_vote


router = APIRouter(prefix="/api", tags=["vizualizari"])


@router.post("/vizualizari", status_code=status.HTTP_201_CREATED)
def adauga_vizualizare(
    request: VizualizareRequest,
    conn: psycopg.Connection = Depends(get_db),
) -> Dict[str, Any]:
    viewing_id = add_viewing(conn, request.idClient, request.idFilm, request.idVersiune, request.vot)
    return created(viewing_id)


@router.put("/vizualizari/vot")
def actualizeaza_vot(
    request: ActualizeazaVotRequest,
    conn: psycopg.Connection = Depends(get_db),
) -> Dict[str, Any]:
    update_vote(conn, request.idClient, request.idFilm, request.vot)
    return ok(None, "Vot actualizat cu succes")


@router.get("/vizualizari/client/{client_id}")
def vizualizari_client(client_id: int, conn: psycopg.Connection = Depends(get_db)) -> Dict[str, Any]:
    rows = fetch_all(
        conn,
        """
        SELECT v.id, v.id_film, f.titlu, v.data_vizualizare,
               v.vot, v.finalizata, vf.format, vf.limba
        FROM vizualizari v
        JOIN filme f ON v.id_film = f.id
        LEFT JOIN versiuni_film vf ON v.id_versiune = vf.id
        WHERE v.id_client = %s
        ORDER BY v.data_vizualizare DESC
        """,
        (client_id,),
    )
    return ok(rows)


@router.put("/vizualizari/{viewing_id}/finalizeaza")
def finalizeaza_vizualizare(viewing_id: int, conn: psycopg.Connection = Depends(get_db)) -> Dict[str, Any]:
    finalize_viewing(conn, viewing_id)
    return ok(None, "Vizualizare finalizata")

