import re
import unicodedata
from typing import Any, Dict, List, Optional, Sequence

import bcrypt
import psycopg

from moviesphere.database.session import execute, execute_returning_one, fetch_all, fetch_one
from moviesphere.core.errors import (
    AuthenticationError,
    ClientNotFoundError,
    EmailAlreadyExistsError,
    FilmNotFoundError,
    InvalidVersionError,
    InvalidVoteError,
    MovieSphereError,
    ViewingNotFoundError,
)


POSITIVE_WORDS = {
    "excelent",
    "superb",
    "superba",
    "superbe",
    "superbi",
    "minunat",
    "minunata",
    "fantastic",
    "extraordinar",
    "extraordinara",
    "placut",
    "placuta",
    "bun",
    "buna",
    "bune",
    "frumos",
    "frumoasa",
    "recomand",
    "recomandat",
    "genial",
    "captivant",
    "impresionant",
    "magistral",
    "senzational",
    "uimitor",
    "perfect",
    "perfecta",
    "emotionant",
    "emotionanta",
    "tare",
    "reusit",
    "reusita",
    "excellent",
    "great",
    "amazing",
    "wonderful",
    "brilliant",
    "love",
    "loved",
    "best",
    "awesome",
    "outstanding",
    "masterpiece",
    "good",
    "beautiful",
}

NEGATIVE_WORDS = {
    "plictisitor",
    "plictisitoare",
    "slab",
    "slaba",
    "dezamagitor",
    "dezamagitoare",
    "oribil",
    "oribila",
    "rau",
    "rea",
    "prost",
    "proasta",
    "banal",
    "banala",
    "mediocru",
    "mediocra",
    "enervant",
    "groaznic",
    "groaznica",
    "teribil",
    "teribila",
    "urat",
    "urata",
    "plictiseala",
    "dezamagit",
    "dezamagita",
    "nasol",
    "naspa",
    "confuz",
    "confuza",
    "boring",
    "bad",
    "terrible",
    "awful",
    "worst",
    "hate",
    "hated",
    "poor",
    "disappointing",
    "weak",
    "horrible",
    "waste",
    "dreadful",
}

NEGATIVE_PHRASES = {
    "nu mi a placut",
    "nu mi placut",
    "nu mi-a placut",
    "nu imi place",
    "nu mi place",
    "nu mi a placut deloc",
    "nu recomand",
    "nu l recomand",
    "nu este bun",
    "nu e bun",
    "nu este buna",
    "nu e buna",
    "nu a fost bun",
    "nu a fost buna",
    "nu este frumos",
    "nu e frumos",
    "nu este superb",
    "nu e superb",
    "nu este reusit",
    "nu e reusit",
    "nu mi a placut filmul",
    "mi a displacut",
    "mi-a displacut",
    "nu as recomanda",
    "n as recomanda",
    "not good",
    "not great",
    "not amazing",
    "did not like",
    "didnt like",
    "do not recommend",
    "dont recommend",
}


def hash_password(raw_password: str) -> str:
    return bcrypt.hashpw(raw_password.encode("utf-8"), bcrypt.gensalt(rounds=12)).decode("utf-8")


def verify_password(raw_password: str, stored_hash: str) -> bool:
    try:
        return bcrypt.checkpw(raw_password.encode("utf-8"), stored_hash.encode("utf-8"))
    except ValueError:
        return False


def normalize_text(text: Optional[str]) -> str:
    lowered = (text or "").lower()
    no_accents = unicodedata.normalize("NFD", lowered).encode("ascii", "ignore").decode("ascii")
    no_hyphen = no_accents.replace("-", " ")
    clean = re.sub(r"[^a-z0-9]+", " ", no_hyphen)
    return f" {clean.strip()} "


def analyze_sentiment(text: Optional[str]) -> str:
    normalized = normalize_text(text)
    positive_score = 0
    negative_score = 0

    for phrase in NEGATIVE_PHRASES:
        if f" {phrase.replace('-', ' ')} " in normalized:
            negative_score += 3

    for word in POSITIVE_WORDS:
        if (
            f" nu {word} " in normalized
            or f" n {word} " in normalized
            or f" fara {word} " in normalized
            or f" deloc {word} " in normalized
        ):
            negative_score += 2
        elif f" {word} " in normalized:
            positive_score += 1

    for word in NEGATIVE_WORDS:
        if f" {word} " in normalized:
            negative_score += 1

    if positive_score > negative_score:
        return "pozitiv"
    if negative_score > positive_score:
        return "negativ"
    return "neutru"


def _client_exists(conn: psycopg.Connection, client_id: int, active_only: bool = False) -> bool:
    sql = "SELECT 1 FROM clienti WHERE id = %s"
    params: Sequence[Any] = (client_id,)
    if active_only:
        sql += " AND activ = TRUE"
    return fetch_one(conn, sql, params) is not None


def _film_exists(conn: psycopg.Connection, film_id: int, active_only: bool = False) -> bool:
    sql = "SELECT 1 FROM filme WHERE id = %s"
    params: Sequence[Any] = (film_id,)
    if active_only:
        sql += " AND activ = TRUE"
    return fetch_one(conn, sql, params) is not None


def audit_client(conn: psycopg.Connection, operation: str, client_id: int, details: str) -> None:
    if fetch_one(conn, "SELECT 1 FROM pg_trigger WHERE tgname = 'trg_auditclienti' AND NOT tgisinternal"):
        return
    execute(
        conn,
        "INSERT INTO audit_log(tabel_nume, operatie, id_rand, detalii) VALUES (%s, %s, %s, %s)",
        ("clienti", operation, client_id, details),
    )


def register_client(
    conn: psycopg.Connection,
    nume: str,
    prenume: str,
    email: str,
    parola: str,
    telefon: Optional[str],
    oras: Optional[str],
) -> int:
    if fetch_one(conn, "SELECT 1 FROM clienti WHERE email = %s", (email,)):
        raise EmailAlreadyExistsError(f"Adresa de email {email} este deja inregistrata.")

    row = execute_returning_one(
        conn,
        """
        INSERT INTO clienti(nume, prenume, email, parola_hash, telefon, oras)
        VALUES (%s, %s, %s, %s, %s, %s)
        RETURNING id
        """,
        (nume, prenume, email, hash_password(parola), telefon, oras),
    )
    client_id = int(row["id"])
    audit_client(conn, "INSERT", client_id, f"Client nou: {prenume} {nume} ({email})")
    return client_id


def authenticate_client(conn: psycopg.Connection, email: str, parola: str) -> Dict[str, Any]:
    client = fetch_one(
        conn,
        "SELECT id, nume, prenume, email, oras, parola_hash, activ FROM clienti WHERE email = %s",
        (email,),
    )
    if client is None:
        raise AuthenticationError("EMAIL_INEXISTENT", f"Nu exista un cont pentru adresa {email}")
    if not client.get("activ"):
        raise AuthenticationError("CONT_INACTIV", f"Contul asociat adresei {email} este inactiv.")
    if not verify_password(parola, str(client["parola_hash"])):
        raise AuthenticationError("PAROLA_INCORECTA", "Parola introdusa este incorecta.")
    return {
        "id": client["id"],
        "nume": client["nume"],
        "prenume": client["prenume"],
        "email": client["email"],
        "oras": client["oras"],
    }


def recalculate_rating(conn: psycopg.Connection, film_id: int) -> None:
    execute(
        conn,
        """
        UPDATE filme
        SET rating = COALESCE((
                SELECT ROUND(AVG(vot)::NUMERIC, 2)
                FROM vizualizari
                WHERE id_film = %s AND vot IS NOT NULL
            ), 0.00),
            numar_voturi = (
                SELECT COUNT(*)
                FROM vizualizari
                WHERE id_film = %s AND vot IS NOT NULL
            )
        WHERE id = %s
        """,
        (film_id, film_id, film_id),
    )


def add_viewing(
    conn: psycopg.Connection,
    client_id: int,
    film_id: int,
    version_id: Optional[int],
    vote: Optional[int],
) -> int:
    if not _client_exists(conn, client_id, active_only=True):
        raise ClientNotFoundError(f"Clientul cu id {client_id} nu exista sau este inactiv.")
    if not _film_exists(conn, film_id, active_only=True):
        raise FilmNotFoundError(f"Filmul cu id {film_id} nu exista sau nu este activ.")
    if version_id is not None:
        if not fetch_one(
            conn,
            "SELECT 1 FROM versiuni_film WHERE id = %s AND id_film = %s",
            (version_id, film_id),
        ):
            raise InvalidVersionError(f"Versiunea cu id {version_id} nu exista sau nu apartine filmului {film_id}.")
    if vote is not None and (vote < 1 or vote > 10):
        raise InvalidVoteError(f"Votul trebuie sa fie intre 1 si 10. Vot primit: {vote}")

    row = execute_returning_one(
        conn,
        """
        INSERT INTO vizualizari(id_client, id_film, id_versiune, vot)
        VALUES (%s, %s, %s, %s)
        RETURNING id
        """,
        (client_id, film_id, version_id, vote),
    )
    recalculate_rating(conn, film_id)
    return int(row["id"])


def update_vote(conn: psycopg.Connection, client_id: int, film_id: int, vote: int) -> None:
    if vote < 1 or vote > 10:
        raise InvalidVoteError("Votul trebuie sa fie intre 1 si 10.")

    viewing = fetch_one(
        conn,
        """
        SELECT id
        FROM vizualizari
        WHERE id_client = %s AND id_film = %s
        ORDER BY data_vizualizare DESC
        LIMIT 1
        """,
        (client_id, film_id),
    )
    if viewing is None:
        raise ViewingNotFoundError(f"Nu exista o vizualizare pentru clientul {client_id} si filmul {film_id}.")

    execute(conn, "UPDATE vizualizari SET vot = %s WHERE id = %s", (vote, viewing["id"]))
    recalculate_rating(conn, film_id)


def finalize_viewing(conn: psycopg.Connection, viewing_id: int) -> None:
    rows = execute(conn, "UPDATE vizualizari SET finalizata = TRUE WHERE id = %s", (viewing_id,))
    if rows == 0:
        raise ViewingNotFoundError(f"Vizualizarea cu id {viewing_id} nu exista.")


def add_comment(conn: psycopg.Connection, client_id: int, film_id: int, content: str) -> int:
    if not fetch_one(conn, "SELECT 1 FROM vizualizari WHERE id_client = %s AND id_film = %s", (client_id, film_id)):
        client = fetch_one(conn, "SELECT prenume || ' ' || nume AS nume FROM clienti WHERE id = %s", (client_id,))
        film = fetch_one(conn, "SELECT titlu FROM filme WHERE id = %s", (film_id,))
        client_name = client["nume"] if client else f"Clientul {client_id}"
        film_name = film["titlu"] if film else f"filmul {film_id}"
        raise ViewingNotFoundError(
            f'{client_name} nu a vizualizat filmul "{film_name}", deci nu poate lasa comentariu.'
        )

    sentiment = analyze_sentiment(content)
    row = execute_returning_one(
        conn,
        """
        INSERT INTO comentarii_filme(id_client, id_film, continut, sentiment)
        VALUES (%s, %s, %s, %s)
        ON CONFLICT (id_client, id_film)
        DO UPDATE SET
            continut = EXCLUDED.continut,
            sentiment = EXCLUDED.sentiment,
            data_comentariu = CURRENT_TIMESTAMP
        RETURNING id
        """,
        (client_id, film_id, content, sentiment),
    )
    return int(row["id"])


def add_comment_options(conn: psycopg.Connection, comment_id: int, option_ids: Optional[List[int]]) -> None:
    if not option_ids:
        return
    for option_id in option_ids:
        execute(
            conn,
            """
            INSERT INTO optiuni_selectate(id_comentariu, id_optiune)
            VALUES (%s, %s)
            ON CONFLICT DO NOTHING
            """,
            (comment_id, option_id),
        )


def add_actor_comment(
    conn: psycopg.Connection,
    client_id: int,
    actor_id: int,
    film_id: Optional[int],
    content: str,
) -> None:
    if film_id is not None and not fetch_one(
        conn,
        "SELECT 1 FROM distributie WHERE id_film = %s AND id_actor = %s",
        (film_id, actor_id),
    ):
        raise MovieSphereError(
            "ACTOR_FILM_INVALID",
            f"Actorul {actor_id} nu face parte din distributia filmului {film_id}.",
            400,
        )
    execute(
        conn,
        """
        INSERT INTO comentarii_actori(id_client, id_actor, id_film, continut)
        VALUES (%s, %s, %s, %s)
        """,
        (client_id, actor_id, film_id, content),
    )


def deactivate_client(conn: psycopg.Connection, client_id: int) -> None:
    client = fetch_one(conn, "SELECT email FROM clienti WHERE id = %s", (client_id,))
    if client is None:
        raise ClientNotFoundError(f"Clientul cu id {client_id} nu exista.")
    execute(conn, "UPDATE clienti SET activ = FALSE WHERE id = %s", (client_id,))
    audit_client(conn, "UPDATE", client_id, f"Client modificat: {client['email']}")


def profile_client(conn: psycopg.Connection, client_id: int) -> List[Dict[str, Any]]:
    rows = fetch_all(
        conn,
        """
        WITH total AS (
            SELECT COUNT(*) AS total_viz
            FROM vizualizari v
            WHERE v.id_client = %s
        )
        SELECT c.nume AS categorie,
               COUNT(v.id) AS numar_vizualizari,
               ROUND(AVG(v.vot)::NUMERIC, 2) AS rating_mediu,
               ROUND((COUNT(v.id)::NUMERIC / NULLIF(t.total_viz, 0) * 100), 1) AS procent
        FROM vizualizari v
        JOIN filme f ON v.id_film = f.id
        JOIN categorii c ON f.id_categorie = c.id
        CROSS JOIN total t
        WHERE v.id_client = %s
        GROUP BY c.nume, t.total_viz
        ORDER BY numar_vizualizari DESC
        """,
        (client_id, client_id),
    )
    return [
        {
            "categorie": row["categorie"],
            "numarVizualizari": row["numar_vizualizari"],
            "ratingMediu": row["rating_mediu"],
            "procent": row["procent"],
        }
        for row in rows
    ]


def history_client(conn: psycopg.Connection, client_id: int) -> List[Dict[str, Any]]:
    rows = fetch_all(
        conn,
        """
        SELECT f.id AS id_film,
               f.titlu,
               c.nume AS categorie,
               v.data_vizualizare,
               v.vot,
               cf.continut AS comentariu,
               cf.sentiment
        FROM vizualizari v
        JOIN filme f ON v.id_film = f.id
        JOIN categorii c ON f.id_categorie = c.id
        LEFT JOIN comentarii_filme cf
            ON cf.id_client = %s AND cf.id_film = f.id
        WHERE v.id_client = %s
        ORDER BY v.data_vizualizare DESC
        """,
        (client_id, client_id),
    )
    return [
        {
            "idFilm": row["id_film"],
            "titlu": row["titlu"],
            "categorie": row["categorie"],
            "dataVizualizare": row["data_vizualizare"],
            "vot": row["vot"],
            "comentariu": row["comentariu"],
            "sentiment": row["sentiment"],
        }
        for row in rows
    ]


def frequent_actors(conn: psycopg.Connection, client_id: int, limit: int = 10) -> List[Dict[str, Any]]:
    if not _client_exists(conn, client_id):
        raise ClientNotFoundError(f"Clientul cu id {client_id} nu exista.")
    rows = fetch_all(
        conn,
        """
        SELECT a.id AS id_actor,
               a.nume_scena,
               a.nationalitate,
               COUNT(v.id) AS numar_aparitii,
               ROUND(AVG(v.vot)::NUMERIC, 2) AS rating_mediu,
               (
                   SELECT d2.tip_rol
                   FROM distributie d2
                   JOIN vizualizari v2 ON d2.id_film = v2.id_film
                   WHERE d2.id_actor = a.id AND v2.id_client = %s
                   GROUP BY d2.tip_rol
                   ORDER BY COUNT(*) DESC
                   LIMIT 1
               ) AS tip_rol_frecvent
        FROM vizualizari v
        JOIN distributie d ON v.id_film = d.id_film
        JOIN actori a ON d.id_actor = a.id
        WHERE v.id_client = %s
        GROUP BY a.id, a.nume_scena, a.nationalitate
        ORDER BY numar_aparitii DESC, rating_mediu DESC NULLS LAST
        LIMIT %s
        """,
        (client_id, client_id, limit),
    )
    return [
        {
            "idActor": row["id_actor"],
            "numeScena": row["nume_scena"],
            "nationalitate": row["nationalitate"],
            "numarAparitii": row["numar_aparitii"],
            "ratingMediu": row["rating_mediu"],
            "tipRolFrecvent": row["tip_rol_frecvent"],
        }
        for row in rows
    ]


def similar_clients(conn: psycopg.Connection, client_id: int, limit: int = 5) -> List[Dict[str, Any]]:
    if not _client_exists(conn, client_id):
        raise ClientNotFoundError(f"Clientul cu id {client_id} nu exista.")
    rows = fetch_all(
        conn,
        """
        WITH
            cat_sursa AS (
                SELECT DISTINCT f.id_categorie
                FROM vizualizari v
                JOIN filme f ON v.id_film = f.id
                WHERE v.id_client = %s
            ),
            rating_sursa AS (
                SELECT f.id_categorie, AVG(v.vot) AS avg_vot
                FROM vizualizari v
                JOIN filme f ON v.id_film = f.id
                WHERE v.id_client = %s AND v.vot IS NOT NULL
                GROUP BY f.id_categorie
            ),
            actori_sursa AS (
                SELECT DISTINCT d.id_actor
                FROM vizualizari v
                JOIN distributie d ON v.id_film = d.id_film
                WHERE v.id_client = %s AND COALESCE(v.vot, 0) >= 7
            ),
            sentiment_sursa AS (
                SELECT sentiment, COUNT(*) AS cnt
                FROM comentarii_filme
                WHERE id_client = %s AND sentiment IS NOT NULL
                GROUP BY sentiment
                ORDER BY cnt DESC
                LIMIT 1
            ),
            scoruri AS (
                SELECT
                    c.id AS cid,
                    (c.prenume || ' ' || c.nume) AS nume_c,
                    c.oras AS oras_c,
                    (
                        SELECT COUNT(*)
                        FROM (
                            SELECT DISTINCT f2.id_categorie
                            FROM vizualizari v2
                            JOIN filme f2 ON v2.id_film = f2.id
                            WHERE v2.id_client = c.id
                        ) cat_alt
                        WHERE cat_alt.id_categorie IN (SELECT id_categorie FROM cat_sursa)
                    ) AS nr_cat_comune,
                    (
                        SELECT COUNT(*)
                        FROM (
                            SELECT DISTINCT d2.id_actor
                            FROM vizualizari v2
                            JOIN distributie d2 ON v2.id_film = d2.id_film
                            WHERE v2.id_client = c.id AND COALESCE(v2.vot, 0) >= 7
                        ) act_alt
                        WHERE act_alt.id_actor IN (SELECT id_actor FROM actori_sursa)
                    ) AS nr_actori_comuni,
                    COALESCE((
                        SELECT ROUND((1 - AVG(ABS(rs.avg_vot - COALESCE(v2.vot, 5))) / 9.0)::NUMERIC, 2)
                        FROM vizualizari v2
                        JOIN filme f2 ON v2.id_film = f2.id
                        JOIN rating_sursa rs ON f2.id_categorie = rs.id_categorie
                        WHERE v2.id_client = c.id AND v2.vot IS NOT NULL
                    ), 0) AS sim_rating,
                    CASE
                        WHEN EXISTS (
                            SELECT 1
                            FROM comentarii_filme cf2
                            JOIN sentiment_sursa ss ON cf2.sentiment = ss.sentiment
                            WHERE cf2.id_client = c.id
                        ) THEN 1
                        ELSE 0
                    END AS sim_sentiment,
                    (SELECT COUNT(*) FROM cat_sursa) AS total_cat_sursa,
                    (SELECT COUNT(*) FROM actori_sursa) AS total_actori_sursa
                FROM clienti c
                WHERE c.id <> %s AND c.activ = TRUE
            )
        SELECT s.cid AS id_client_similar,
               s.nume_c AS nume_complet,
               s.oras_c AS oras,
               ROUND(
                   COALESCE(s.nr_cat_comune::NUMERIC / NULLIF(s.total_cat_sursa, 0) * 40, 0) +
                   COALESCE(s.sim_rating * 30, 0) +
                   COALESCE(s.nr_actori_comuni::NUMERIC / NULLIF(s.total_actori_sursa, 0) * 20, 0) +
                   COALESCE(s.sim_sentiment * 10, 0),
                   2
               ) AS scor_similaritate,
               s.nr_cat_comune AS categorii_comune,
               s.nr_actori_comuni AS actori_comuni,
               (
                   'Categorii comune: ' || s.nr_cat_comune ||
                   ' | Actori comuni: ' || s.nr_actori_comuni ||
                   ' | Similaritate rating: ' || ROUND(s.sim_rating * 30, 1) || '/30' ||
                   ' | Sentiment: ' || (s.sim_sentiment * 10) || '/10'
               ) AS motiv
        FROM scoruri s
        WHERE s.nr_cat_comune > 0
        ORDER BY scor_similaritate DESC
        LIMIT %s
        """,
        (client_id, client_id, client_id, client_id, client_id, limit),
    )
    return [
        {
            "idClientSimilar": row["id_client_similar"],
            "numeComplet": row["nume_complet"],
            "oras": row["oras"],
            "scorSimilaritate": row["scor_similaritate"],
            "categoriiComune": row["categorii_comune"],
            "actoriComuni": row["actori_comuni"],
            "motiv": row["motiv"],
        }
        for row in rows
    ]


def generate_recommendations(conn: psycopg.Connection, client_id: int, limit: int = 10) -> List[Dict[str, Any]]:
    if not _client_exists(conn, client_id):
        raise ClientNotFoundError(f"Clientul cu id {client_id} nu exista.")

    total_row = fetch_one(conn, "SELECT COUNT(*) AS total FROM vizualizari WHERE id_client = %s", (client_id,))
    total_viewings = int(total_row["total"]) if total_row else 0
    execute(conn, "DELETE FROM recomandari WHERE id_client = %s", (client_id,))
    execute(
        conn,
        """
        WITH profil_categorii AS (
                 SELECT f.id_categorie, COUNT(*)::NUMERIC / NULLIF(%s, 0) AS pondere
                 FROM vizualizari vz
                 JOIN filme f ON vz.id_film = f.id
                 WHERE vz.id_client = %s
                 GROUP BY f.id_categorie
             ),
             actori_preferati AS (
                 SELECT DISTINCT d.id_actor
                 FROM vizualizari vz
                 JOIN distributie d ON vz.id_film = d.id_film
                 WHERE vz.id_client = %s AND vz.vot >= 7
             ),
             max_viz AS (
                 SELECT GREATEST(MAX(t.cnt), 1) AS max_cnt
                 FROM (
                     SELECT COUNT(*) AS cnt
                     FROM vizualizari vz_pop
                     GROUP BY vz_pop.id_film
                 ) t
             ),
             scoruri AS (
                 SELECT f.id AS film_id,
                        f.titlu AS titlu_film,
                        cat.nume AS categorie_nume,
                        f.rating AS rating_film,
                        COALESCE(pc.pondere, 0) * 40 AS scor_categorie,
                        (f.rating / 10.0) * 30 AS scor_rating,
                        (COUNT(vg.id)::NUMERIC / mv.max_cnt) * 20 AS scor_popularitate,
                        CASE
                            WHEN EXISTS (
                                SELECT 1
                                FROM distributie d2
                                JOIN actori_preferati ap ON d2.id_actor = ap.id_actor
                                WHERE d2.id_film = f.id
                            ) THEN 10
                            ELSE 0
                        END AS scor_actori
                 FROM filme f
                 JOIN categorii cat ON f.id_categorie = cat.id
                 LEFT JOIN profil_categorii pc ON f.id_categorie = pc.id_categorie
                 LEFT JOIN vizualizari vg ON f.id = vg.id_film
                 CROSS JOIN max_viz mv
                 WHERE f.activ = TRUE
                   AND NOT EXISTS (
                       SELECT 1
                       FROM vizualizari vz_client
                       WHERE vz_client.id_film = f.id AND vz_client.id_client = %s
                   )
                 GROUP BY f.id, f.titlu, cat.nume, f.rating, pc.pondere, mv.max_cnt
             )
        INSERT INTO recomandari(id_client, id_film, scor, motiv)
        SELECT %s,
               s.film_id,
               ROUND(s.scor_categorie + s.scor_rating + s.scor_popularitate + s.scor_actori, 2),
               'Categorie: ' || ROUND(s.scor_categorie, 1) ||
               '/40 | Rating: ' || ROUND(s.scor_rating, 1) ||
               '/30 | Popularitate: ' || ROUND(s.scor_popularitate, 1) ||
               '/20 | Actori: ' || s.scor_actori || '/10'
        FROM scoruri s
        ORDER BY (s.scor_categorie + s.scor_rating + s.scor_popularitate + s.scor_actori) DESC
        LIMIT %s
        """,
        (total_viewings, client_id, client_id, client_id, client_id, limit),
    )
    rows = fetch_all(
        conn,
        """
        SELECT r.id_film,
               f.titlu,
               c.nume AS categorie,
               f.rating,
               r.scor AS scor_final,
               r.motiv
        FROM recomandari r
        JOIN filme f ON r.id_film = f.id
        JOIN categorii c ON f.id_categorie = c.id
        WHERE r.id_client = %s
        ORDER BY r.scor DESC
        """,
        (client_id,),
    )
    return [
        {
            "idFilm": row["id_film"],
            "titlu": row["titlu"],
            "categorie": row["categorie"],
            "rating": row["rating"],
            "scorFinal": row["scor_final"],
            "motiv": row["motiv"],
        }
        for row in rows
    ]


def top_films(conn: psycopg.Connection, category_id: Optional[int], limit: int = 10) -> List[Dict[str, Any]]:
    where = "f.activ = TRUE"
    params: List[Any] = []
    if category_id is not None:
        where += " AND f.id_categorie = %s"
        params.append(category_id)
    params.append(limit)
    rows = fetch_all(
        conn,
        f"""
        SELECT f.id AS id_film,
               f.titlu,
               c.nume AS categorie,
               f.rating,
               f.numar_voturi,
               COUNT(v.id) AS numar_vizualizari,
               f.poster_url
        FROM filme f
        JOIN categorii c ON f.id_categorie = c.id
        LEFT JOIN vizualizari v ON f.id = v.id_film
        WHERE {where}
        GROUP BY f.id, f.titlu, c.nume, f.rating, f.numar_voturi, f.poster_url
        ORDER BY f.rating DESC, f.numar_voturi DESC
        LIMIT %s
        """,
        params,
    )
    return [
        {
            "idFilm": row["id_film"],
            "titlu": row["titlu"],
            "categorie": row["categorie"],
            "rating": row["rating"],
            "numarVoturi": row["numar_voturi"],
            "numarVizualizari": row["numar_vizualizari"],
            "posterUrl": row["poster_url"],
        }
        for row in rows
    ]


def seasonal_stats(conn: psycopg.Connection, film_id: Optional[int]) -> List[Dict[str, Any]]:
    params: List[Any] = []
    where = "TRUE"
    if film_id is not None:
        where = "v.id_film = %s"
        params.append(film_id)
    rows = fetch_all(
        conn,
        f"""
        SELECT sezon,
               COUNT(id) AS numar_vizualizari,
               ROUND(AVG(vot)::NUMERIC, 2) AS rating_mediu,
               titlu AS titlu_film
        FROM (
            SELECT v.id,
                   v.vot,
                   f.titlu,
                   CASE
                       WHEN EXTRACT(MONTH FROM v.data_vizualizare) IN (12, 1, 2) THEN 'Iarna'
                       WHEN EXTRACT(MONTH FROM v.data_vizualizare) IN (3, 4, 5) THEN 'Primavara'
                       WHEN EXTRACT(MONTH FROM v.data_vizualizare) IN (6, 7, 8) THEN 'Vara'
                       ELSE 'Toamna'
                   END AS sezon
            FROM vizualizari v
            JOIN filme f ON v.id_film = f.id
            WHERE {where}
        ) s
        GROUP BY sezon, titlu
        ORDER BY numar_vizualizari DESC
        """,
        params,
    )
    return [
        {
            "sezon": row["sezon"],
            "numarVizualizari": row["numar_vizualizari"],
            "ratingMediu": row["rating_mediu"],
            "titluFilm": row["titlu_film"],
        }
        for row in rows
    ]


def seasonal_predictions(conn: psycopg.Connection, season: str, limit: int = 10) -> List[Dict[str, Any]]:
    months_by_season = {
        "Iarna": [12, 1, 2],
        "Primavara": [3, 4, 5],
        "Vara": [6, 7, 8],
        "Toamna": [9, 10, 11],
    }
    months = months_by_season.get(season)
    if months is None:
        raise MovieSphereError(
            "SEZON_INVALID",
            f"Sezonul {season} nu este valid. Valori acceptate: Iarna, Primavara, Vara, Toamna.",
            400,
        )
    rows = fetch_all(
        conn,
        """
        WITH
            viz_sezon AS (
                SELECT v.id_film, COUNT(*) AS total_viz_sezon
                FROM vizualizari v
                WHERE EXTRACT(MONTH FROM v.data_vizualizare)::INT = ANY(%s)
                GROUP BY v.id_film
            ),
            tendinta AS (
                SELECT v.id_film, COUNT(*) AS viz_recente
                FROM vizualizari v
                WHERE EXTRACT(MONTH FROM v.data_vizualizare)::INT = ANY(%s)
                  AND v.data_vizualizare >= NOW() - INTERVAL '2 years'
                GROUP BY v.id_film
            ),
            maxuri AS (
                SELECT
                    GREATEST(COALESCE((SELECT MAX(total_viz_sezon) FROM viz_sezon), 0), 1) AS max_viz,
                    GREATEST(COALESCE((SELECT MAX(viz_recente) FROM tendinta), 0), 1) AS max_tendinta
            )
        SELECT f.id AS id_film,
               f.titlu,
               c.nume AS categorie,
               f.rating,
               COALESCE(vs.total_viz_sezon, 0) AS viz_istorice_sezon,
               COALESCE(t.viz_recente, 0) AS tendinta_recenta,
               ROUND(
                   (COALESCE(vs.total_viz_sezon, 0)::NUMERIC / mx.max_viz * 50) +
                   (f.rating / 10.0 * 30) +
                   (COALESCE(t.viz_recente, 0)::NUMERIC / mx.max_tendinta * 20),
                   2
               ) AS scor_predictie,
               (
                   'Vizualizari istorice in ' || %s || ': ' || COALESCE(vs.total_viz_sezon, 0) ||
                   ' | Rating: ' || f.rating ||
                   ' | Tendinta recenta: ' || COALESCE(t.viz_recente, 0)
               ) AS explicatie
        FROM filme f
        JOIN categorii c ON f.id_categorie = c.id
        CROSS JOIN maxuri mx
        LEFT JOIN viz_sezon vs ON f.id = vs.id_film
        LEFT JOIN tendinta t ON f.id = t.id_film
        WHERE f.activ = TRUE
        ORDER BY scor_predictie DESC
        LIMIT %s
        """,
        (months, months, season, limit),
    )
    return [
        {
            "idFilm": row["id_film"],
            "titlu": row["titlu"],
            "categorie": row["categorie"],
            "rating": row["rating"],
            "vizIstoriceSezon": row["viz_istorice_sezon"],
            "tendintaRecenta": row["tendinta_recenta"],
            "scorPredictie": row["scor_predictie"],
            "explicatie": row["explicatie"],
        }
        for row in rows
    ]
