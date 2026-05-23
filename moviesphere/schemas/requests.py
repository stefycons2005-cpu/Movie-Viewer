from typing import List, Optional

from pydantic import BaseModel, EmailStr, Field


class InregistrareClientRequest(BaseModel):
    nume: str = Field(min_length=1)
    prenume: str = Field(min_length=1)
    email: EmailStr
    parola: str = Field(min_length=6)
    telefon: Optional[str] = None
    oras: Optional[str] = None


class LoginRequest(BaseModel):
    email: EmailStr
    parola: str = Field(min_length=1)


class VizualizareRequest(BaseModel):
    idClient: int
    idFilm: int
    idVersiune: Optional[int] = None
    vot: Optional[int] = Field(default=None, ge=1, le=10)


class ActualizeazaVotRequest(BaseModel):
    idClient: int
    idFilm: int
    vot: int = Field(ge=1, le=10)


class ComentariuRequest(BaseModel):
    idClient: int
    idFilm: int
    continut: str = Field(min_length=1)
    optiuniSelectate: Optional[List[int]] = None


class ComentariuActorRequest(BaseModel):
    idClient: int
    idActor: int
    idFilm: Optional[int] = None
    continut: str = Field(min_length=1)
