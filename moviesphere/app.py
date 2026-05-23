from fastapi import FastAPI
from fastapi.exceptions import RequestValidationError
from fastapi.staticfiles import StaticFiles

from moviesphere.api.routes import api_router
from moviesphere.core.config import load_environment, should_initialize_database
from moviesphere.core.errors import (
    MovieSphereError,
    moviesphere_exception_handler,
    unhandled_exception_handler,
    validation_exception_handler,
)
from moviesphere.database.init_db import initialize_database
from moviesphere.database.session import STATIC_DIR


def create_app() -> FastAPI:
    load_environment()

    app = FastAPI(title="MovieSphere API", version="1.0.0")

    app.add_exception_handler(MovieSphereError, moviesphere_exception_handler)
    app.add_exception_handler(RequestValidationError, validation_exception_handler)
    app.add_exception_handler(Exception, unhandled_exception_handler)
    app.include_router(api_router)

    if STATIC_DIR.exists():
        app.mount("/", StaticFiles(directory=STATIC_DIR, html=True), name="static")

    app.on_event("startup")(startup)
    return app


def startup() -> None:
    if should_initialize_database():
        initialize_database()


app = create_app()
