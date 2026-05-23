from typing import Any, Dict

import psycopg
from fastapi import APIRouter, Depends, Query, status

from moviesphere.api.responses import created, ok, positive_limit
from moviesphere.database.session import fetch_all, get_db
from moviesphere.schemas import InregistrareClientRequest, LoginRequest
from moviesphere.services.movie_logic import (
    authenticate_client,
    deactivate_client,
    frequent_actors,
    history_client,
    profile_client,
    register_client,
    similar_clients,
)


router = APIRouter(prefix="/api", tags=["clienti"])


@router.post("/clienti/inregistrare", status_code=status.HTTP_201_CREATED)
def inregistrare_client(
    request: InregistrareClientRequest,
    conn: psycopg.Connection = Depends(get_db),
) -> Dict[str, Any]:
    client_id = register_client(
        conn,
        request.nume,
        request.prenume,
        request.email,
        request.parola,
        request.telefon,
        request.oras,
    )
    return created(client_id)


@router.post("/clienti/login")
def login_client(request: LoginRequest, conn: psycopg.Connection = Depends(get_db)) -> Dict[str, Any]:
    return ok(authenticate_client(conn, request.email, request.parola), "Autentificare reusita")


@router.get("/clienti")
def get_clienti(conn: psycopg.Connection = Depends(get_db)) -> Dict[str, Any]:
    rows = fetch_all(
        conn,
        """
        SELECT id, nume, prenume, email, telefon, oras, data_inregistrare, activ
        FROM clienti
        ORDER BY data_inregistrare DESC
        """,
    )
    return ok(rows)


@router.get("/clienti/{client_id}/profil")
def profil_client(client_id: int, conn: psycopg.Connection = Depends(get_db)) -> Dict[str, Any]:
    return ok(profile_client(conn, client_id))


@router.get("/clienti/{client_id}/istoric")
def istoric_client(client_id: int, conn: psycopg.Connection = Depends(get_db)) -> Dict[str, Any]:
    return ok(history_client(conn, client_id))


@router.get("/clienti/{client_id}/actori-frecventi")
def actori_frecventi_client(
    client_id: int,
    numar: int = Query(default=10),
    conn: psycopg.Connection = Depends(get_db),
) -> Dict[str, Any]:
    return ok(frequent_actors(conn, client_id, positive_limit(numar, 10)))


@router.get("/clienti/{client_id}/similari")
def clienti_similari(
    client_id: int,
    numar: int = Query(default=5),
    conn: psycopg.Connection = Depends(get_db),
) -> Dict[str, Any]:
    return ok(similar_clients(conn, client_id, positive_limit(numar, 5)))


@router.delete("/clienti/{client_id}")
def sterge_client(client_id: int, conn: psycopg.Connection = Depends(get_db)) -> Dict[str, Any]:
    deactivate_client(conn, client_id)
    return ok(None, "Client dezactivat cu succes")

