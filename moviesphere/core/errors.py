from typing import Any, Dict, Optional

from fastapi import Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse


class MovieSphereError(Exception):
    status_code = 400

    def __init__(self, error_code: str, message: str, status_code: Optional[int] = None) -> None:
        super().__init__(message)
        self.error_code = error_code
        self.message = message
        if status_code is not None:
            self.status_code = status_code


class EmailAlreadyExistsError(MovieSphereError):
    def __init__(self, message: str) -> None:
        super().__init__("EMAIL_EXISTENT", message, 409)


class ClientNotFoundError(MovieSphereError):
    def __init__(self, message: str) -> None:
        super().__init__("CLIENT_INEXISTENT", message, 404)


class FilmNotFoundError(MovieSphereError):
    def __init__(self, message: str) -> None:
        super().__init__("FILM_INEXISTENT", message, 404)


class InvalidVoteError(MovieSphereError):
    def __init__(self, message: str) -> None:
        super().__init__("VOT_INVALID", message, 400)


class ViewingNotFoundError(MovieSphereError):
    def __init__(self, message: str) -> None:
        super().__init__("VIZUALIZARE_LIPSA", message, 404)


class InvalidVersionError(MovieSphereError):
    def __init__(self, message: str) -> None:
        super().__init__("VERSIUNE_INVALIDA", message, 400)


class AuthenticationError(MovieSphereError):
    def __init__(self, error_code: str, message: str) -> None:
        super().__init__(error_code, message, 401)


def api_ok(data: Any = None, mesaj: Optional[str] = None) -> Dict[str, Any]:
    response: Dict[str, Any] = {"success": True}
    if mesaj is not None:
        response["mesaj"] = mesaj
    if data is not None:
        response["data"] = data
    return response


def api_created(data: Any = None) -> Dict[str, Any]:
    response: Dict[str, Any] = {"success": True, "mesaj": "Creat cu succes"}
    if data is not None:
        response["data"] = data
    return response


def api_error(cod_eroare: str, mesaj: str, data: Any = None) -> Dict[str, Any]:
    response: Dict[str, Any] = {"success": False, "codEroare": cod_eroare, "mesaj": mesaj}
    if data is not None:
        response["data"] = data
    return response


async def moviesphere_exception_handler(_: Request, exc: MovieSphereError) -> JSONResponse:
    return JSONResponse(
        status_code=exc.status_code,
        content=api_error(exc.error_code, exc.message),
    )


async def validation_exception_handler(_: Request, exc: RequestValidationError) -> JSONResponse:
    errors: Dict[str, str] = {}
    for err in exc.errors():
        loc = err.get("loc", ())
        field = str(loc[-1]) if loc else "request"
        errors[field] = err.get("msg", "Date invalide")
    return JSONResponse(
        status_code=400,
        content=api_error("VALIDARE_ESUATA", "Date invalide", errors),
    )


async def unhandled_exception_handler(_: Request, __: Exception) -> JSONResponse:
    return JSONResponse(
        status_code=500,
        content=api_error("EROARE_INTERNA", "Eroare interna a serverului. Va rugam incercati din nou."),
    )
