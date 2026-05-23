from typing import Any, Dict, Optional

import psycopg
from fastapi import APIRouter, Depends, Query

from moviesphere.api.responses import ok, positive_limit
from moviesphere.core.errors import FilmNotFoundError
from moviesphere.database.session import fetch_all, fetch_one, get_db
from moviesphere.services.movie_logic import (
    generate_recommendations,
    seasonal_predictions,
    seasonal_stats,
    top_films,
)


router = APIRouter(prefix="/api", tags=["filme"])


@router.get("/filme/top")
def top_filme(
    categorie: Optional[int] = Query(default=None),
    numar: int = Query(default=10),
    conn: psycopg.Connection = Depends(get_db),
) -> Dict[str, Any]:
    return ok(top_films(conn, categorie, positive_limit(numar, 10)))


@router.get("/filme/recomandari/{idClient}")
def recomandari_filme(
    idClient: int,
    numar: int = Query(default=10),
    conn: psycopg.Connection = Depends(get_db),
) -> Dict[str, Any]:
    return ok(generate_recommendations(conn, idClient, positive_limit(numar, 10)))


@router.get("/filme/statistici/sezoniere")
def statistici_sezoniere_filme(
    idFilm: Optional[int] = Query(default=None),
    conn: psycopg.Connection = Depends(get_db),
) -> Dict[str, Any]:
    return ok(seasonal_stats(conn, idFilm))


@router.get("/filme/predictii")
def predictii_filme(
    sezon: str,
    numar: int = Query(default=10),
    conn: psycopg.Connection = Depends(get_db),
) -> Dict[str, Any]:
    return ok(seasonal_predictions(conn, sezon, positive_limit(numar, 10)))


@router.get("/filme")
def get_filme(q: Optional[str] = Query(default=None), conn: psycopg.Connection = Depends(get_db)) -> Dict[str, Any]:
    if q is not None and q.strip():
        rows = fetch_all(
            conn,
            """
            SELECT f.id, f.titlu, f.rating, f.poster_url, c.nume AS categorie
            FROM filme f
            JOIN categorii c ON f.id_categorie = c.id
            WHERE f.activ = TRUE AND f.titlu ILIKE %s
            ORDER BY f.rating DESC
            LIMIT 20
            """,
            (f"%{q.strip()}%",),
        )
        return ok(rows)

    rows = fetch_all(
        conn,
        """
        SELECT f.id, f.titlu, f.descriere, f.data_lansarii, f.durata_minute,
               f.rating, f.numar_voturi, f.poster_url, c.nume AS categorie
        FROM filme f
        JOIN categorii c ON f.id_categorie = c.id
        WHERE f.activ = TRUE
        ORDER BY f.rating DESC
        """,
    )
    return ok(rows)


@router.get("/filme/{film_id}")
def get_film(film_id: int, conn: psycopg.Connection = Depends(get_db)) -> Dict[str, Any]:
    film = fetch_one(
        conn,
        """
        SELECT f.id, f.titlu, f.descriere, f.data_lansarii, f.durata_minute,
               f.rating, f.numar_voturi, f.poster_url, c.id AS id_categorie, c.nume AS categorie
        FROM filme f
        JOIN categorii c ON f.id_categorie = c.id
        WHERE f.id = %s AND f.activ = TRUE
        """,
        (film_id,),
    )
    if film is None:
        raise FilmNotFoundError(f"Filmul cu id {film_id} nu exista sau nu este activ.")
    return ok(film)


@router.get("/filme/{film_id}/versiuni")
def versiuni_film(film_id: int, conn: psycopg.Connection = Depends(get_db)) -> Dict[str, Any]:
    rows = fetch_all(
        conn,
        "SELECT id, format, rezolutie, limba, subtitrare FROM versiuni_film WHERE id_film = %s",
        (film_id,),
    )
    return ok(rows)


@router.get("/filme/{film_id}/distributie")
def distributie_film(film_id: int, conn: psycopg.Connection = Depends(get_db)) -> Dict[str, Any]:
    rows = fetch_all(
        conn,
        """
        SELECT a.id, a.nume_scena, a.prenume, a.nume_familie, d.rol, d.tip_rol
        FROM distributie d
        JOIN actori a ON d.id_actor = a.id
        WHERE d.id_film = %s
        ORDER BY d.tip_rol
        """,
        (film_id,),
    )
    return ok(rows)


@router.get("/filme/{film_id}/comentarii")
def comentarii_film(film_id: int, conn: psycopg.Connection = Depends(get_db)) -> Dict[str, Any]:
    rows = fetch_all(
        conn,
        """
        SELECT cf.id, c.prenume || ' ' || c.nume AS autor, cf.continut,
               cf.sentiment, cf.data_comentariu
        FROM comentarii_filme cf
        JOIN clienti c ON cf.id_client = c.id
        WHERE cf.id_film = %s
        ORDER BY cf.data_comentariu DESC
        """,
        (film_id,),
    )
    return ok(rows)

