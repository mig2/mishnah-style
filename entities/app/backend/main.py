"""Entities pipeline webapp — FastAPI backend."""

from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from .config import ENTITIES_DIR, MASECHOT_DIR
from .routers import entities, pipeline, proposals


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Startup: ensure detect dir exists
    from .config import DETECT_DIR
    DETECT_DIR.mkdir(parents=True, exist_ok=True)
    yield
    # Shutdown: nothing to clean up


app = FastAPI(title="Entities Pipeline", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(pipeline.router, prefix="/api/pipeline", tags=["pipeline"])
app.include_router(proposals.router, prefix="/api/proposals", tags=["proposals"])
app.include_router(entities.router, prefix="/api/entities", tags=["entities"])

# The rendered static site (kb-render.py output) and the masechot its
# "Appearances" links point at. check_dir=False so the app still starts before
# anything has been rendered; these 404 until kb-render runs.
app.mount("/site", StaticFiles(directory=str(ENTITIES_DIR / "site"), html=True,
                               check_dir=False), name="site")
app.mount("/masechot", StaticFiles(directory=str(MASECHOT_DIR), html=True,
                                   check_dir=False), name="masechot")

# In production, serve built frontend. Mounted last: "/" would otherwise
# swallow the mounts above.
dist = Path(__file__).parent / ".." / "frontend" / "dist"
if dist.is_dir():
    app.mount("/", StaticFiles(directory=str(dist), html=True), name="frontend")
