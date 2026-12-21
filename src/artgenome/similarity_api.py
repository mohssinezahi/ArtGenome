"""Loopback-only research API; uploaded images are processed in memory, never saved."""

import os
from functools import lru_cache
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, HTTPException, Query, Request
from pydantic import BaseModel, ConfigDict, Field
from starlette.concurrency import run_in_threadpool
from starlette.responses import JSONResponse

from artgenome.similarity import MAX_BYTES, SimilarityEngine, clean_record, unknown_artist

ROOT = Path(os.environ.get("ARTGENOME_ROOT", Path(__file__).resolve().parents[2]))
app = FastAPI(title="ArtGenome Visual Investigation", version="1.0.0")


@lru_cache(maxsize=1)
def engine():
    return SimilarityEngine(ROOT)


@app.middleware("http")
async def local_origin(request: Request, call_next):
    origin = request.headers.get("origin")
    if (
        request.method == "POST"
        and origin
        and origin not in ("http://127.0.0.1:3010", "http://localhost:3010")
    ):
        return JSONResponse({"detail": "Origin refused"}, status_code=403)
    return await call_next(request)


class SearchInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    object_id: int = Field(gt=0)
    k: int = Field(default=12, ge=1, le=24)
    category: Literal["Paintings", "Drawings", "Prints", "Sculpture"] | None = None
    known_only: bool = False


@app.get("/status")
def status():
    try:
        return engine().status()
    except (OSError, ValueError):
        raise HTTPException(503, "Catalogue indisponible.")


@app.get("/cases")
def cases():
    return {
        "cases": [clean_record(r) for r in engine().rows if unknown_artist(r)],
        "meaning": (
            "Artiste absent ou explicitement anonyme dans le catalogue ; ce "
            "statut ne prouve pas un mystère historique."
        ),
    }


def search(**kwargs):
    try:
        return engine().search(**kwargs)
    except ValueError as exc:
        raise HTTPException(422, str(exc))
    except (RuntimeError, OSError):
        raise HTTPException(503, "Moteur indisponible. Vérifier l’index et le modèle local.")


@app.post("/search")
def catalog_search(data: SearchInput):
    return search(**data.model_dump())


@app.post("/upload")
async def upload(
    request: Request, k: int = Query(12, ge=1, le=24), category: str = "", known_only: bool = False
):
    if category not in ("", "Paintings", "Drawings", "Prints", "Sculpture"):
        raise HTTPException(422, "Catégorie inconnue.")
    data = bytearray()
    async for chunk in request.stream():
        if len(data) + len(chunk) > MAX_BYTES:
            raise HTTPException(413, "Image trop volumineuse : maximum 8 Mo.")
        data.extend(chunk)
    return await run_in_threadpool(
        search, image=bytes(data), k=k, category=category or None, known_only=known_only
    )
