from typing import Any, Dict

import psycopg
from fastapi import APIRouter, Depends

from moviesphere.api.responses import ok
from moviesphere.core.errors import MovieSphereError
from moviesphere.database.session import fetch_all, fetch_one, get_db


router = APIRouter(prefix="/api", tags=["categorii"])


@router.get("/categorii/statistici")
def statistici_categorii(conn: psycopg.Connection = Depends(get_db)) -> Dict[str, Any]:
    rows = fetch_all(
        conn,
        """
        SELECT c.nume AS categorie,
               COUNT(DISTINCT f.id) AS numar_filme,
               COUNT(v.id) AS total_vizualizari,
               ROUND(AVG(v.vot)::NUMERIC, 2) AS rating_mediu
        FROM categorii c
        LEFT JOIN filme f ON f.id_categorie = c.id AND f.activ = TRUE
        LEFT JOIN vizualizari v ON v.id_film = f.id
        GROUP BY c.id, c.nume
        ORDER BY total_vizualizari DESC NULLS LAST
        """,
    )
    return ok(rows)


@router.get("/categorii")
def get_categorii(conn: psycopg.Connection = Depends(get_db)) -> Dict[str, Any]:
    rows = fetch_all(
        conn,
        """
        SELECT c.id, c.nume, c.descriere, COUNT(f.id) AS numar_filme
        FROM categorii c
        LEFT JOIN filme f ON f.id_categorie = c.id AND f.activ = TRUE
        GROUP BY c.id, c.nume, c.descriere
        ORDER BY c.nume
        """,
    )
    return ok(rows)


@router.get("/categorii/{category_id}")
def get_categorie(category_id: int, conn: psycopg.Connection = Depends(get_db)) -> Dict[str, Any]:
    row = fetch_one(
        conn,
        """
        SELECT c.id, c.nume, c.descriere, COUNT(f.id) AS numar_filme
        FROM categorii c
        LEFT JOIN filme f ON f.id_categorie = c.id AND f.activ = TRUE
        WHERE c.id = %s
        GROUP BY c.id, c.nume, c.descriere
        """,
        (category_id,),
    )
    if row is None:
        raise MovieSphereError("CATEGORIE_INEXISTENTA", f"Categoria cu id {category_id} nu exista.", 400)
    return ok(row)


@router.get("/categorii/{category_id}/filme")
def filme_categorie(category_id: int, conn: psycopg.Connection = Depends(get_db)) -> Dict[str, Any]:
    rows = fetch_all(
        conn,
        """
        SELECT f.id, f.titlu, f.descriere, f.data_lansarii,
               f.durata_minute, f.rating, f.numar_voturi, f.poster_url
        FROM filme f
        WHERE f.id_categorie = %s AND f.activ = TRUE
        ORDER BY f.rating DESC
        """,
        (category_id,),
    )
    return ok(rows)

