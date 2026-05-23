from moviesphere.database.session import RESOURCES_DIR, execute, execute_script, fetch_all, transaction
from moviesphere.services.movie_logic import (
    analyze_sentiment,
    audit_client,
    generate_recommendations,
    recalculate_rating,
)


def initialize_database() -> None:
    with transaction() as conn:
        schema_sql = (RESOURCES_DIR / "schema.sql").read_text(encoding="utf-8")
        seed_sql = (RESOURCES_DIR / "seed.sql").read_text(encoding="utf-8")
        seed_sql = "\n".join(
            line
            for line in seed_sql.splitlines()
            if not line.strip().upper().startswith("SELECT * FROM FN_GENEREAZA_RECOMANDARI")
        )

        execute_script(conn, schema_sql)
        execute_script(conn, seed_sql)

        for client in fetch_all(conn, "SELECT id, prenume, nume, email FROM clienti ORDER BY id"):
            audit_client(
                conn,
                "INSERT",
                int(client["id"]),
                f"Client nou: {client['prenume']} {client['nume']} ({client['email']})",
            )

        for comment in fetch_all(conn, "SELECT id, continut FROM comentarii_filme"):
            execute(
                conn,
                "UPDATE comentarii_filme SET sentiment = %s WHERE id = %s",
                (analyze_sentiment(comment["continut"]), comment["id"]),
            )

        for film in fetch_all(conn, "SELECT id FROM filme"):
            recalculate_rating(conn, int(film["id"]))

        for client_id in range(1, 11):
            generate_recommendations(conn, client_id, 10)
