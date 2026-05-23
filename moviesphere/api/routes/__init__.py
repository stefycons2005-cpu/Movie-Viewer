from fastapi import APIRouter

from . import actors, categories, clients, comments, films, health, statistics, viewings


api_router = APIRouter()
api_router.include_router(health.router)
api_router.include_router(films.router)
api_router.include_router(categories.router)
api_router.include_router(actors.router)
api_router.include_router(clients.router)
api_router.include_router(viewings.router)
api_router.include_router(comments.router)
api_router.include_router(statistics.router)

