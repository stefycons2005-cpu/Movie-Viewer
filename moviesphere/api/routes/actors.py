from typing import Any, Dict

import psycopg
from fastapi import APIRouter, Depends

from moviesphere.api.responses import ok
from moviesphere.core.errors import MovieSphereError
from moviesphere.database.session import fetch_all, fetch_one, get_db


router = APIRouter(prefix="/api", tags=["actori"])


@router.get("/actori")
def get_actori(conn: psycopg.Connection = Depends(get_db)) -> Dict[str, Any]:
    rows = fetch_all(
        conn,
        """
        SELECT id, nume_scena, prenume, nume_familie, data_nasterii, nationalitate
        FROM actori
        ORDER BY nume_scena
        """,
    )
    return ok(rows)


@router.get("/actori/{actor_id}")
def get_actor(actor_id: int, conn: psycopg.Connection = Depends(get_db)) -> Dict[str, Any]:
    row = fetch_one(
        conn,
        """
        SELECT a.id, a.nume_scena, a.prenume, a.nume_familie,
               a.data_nasterii, a.nationalitate, a.biografie
        FROM actori a
        WHERE a.id = %s
        """,
        (actor_id,),
    )
    if row is None:
        raise MovieSphereError("ACTOR_INEXISTENT", f"Actorul cu id {actor_id} nu exista.", 400)
    return ok(row)


@router.get("/actori/{actor_id}/filme")
def filme_actor(actor_id: int, conn: psycopg.Connection = Depends(get_db)) -> Dict[str, Any]:
    rows = fetch_all(
        conn,
        """
        SELECT f.id, f.titlu, f.rating, f.poster_url, d.rol, d.tip_rol, c.nume AS categorie
        FROM distributie d
        JOIN filme f ON d.id_film = f.id
        JOIN categorii c ON f.id_categorie = c.id
        WHERE d.id_actor = %s AND f.activ = TRUE
        ORDER BY f.data_lansarii DESC
        """,
        (actor_id,),
    )
    return ok(rows)


@router.get("/actori/{actor_id}/comentarii")
def comentarii_actor(actor_id: int, conn: psycopg.Connection = Depends(get_db)) -> Dict[str, Any]:
    rows = fetch_all(
        conn,
        """
        SELECT ca.continut, ca.data_comentariu, cl.prenume || ' ' || cl.nume AS autor,
               f.titlu AS film
        FROM comentarii_actori ca
        JOIN clienti cl ON ca.id_client = cl.id
        LEFT JOIN filme f ON ca.id_film = f.id
        WHERE ca.id_actor = %s
        ORDER BY ca.data_comentariu DESC
        """,
        (actor_id,),
    )
    return ok(rows)

