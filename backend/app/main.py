"""Read-only API for the production line. Also serves the frontend, so one port (8000) runs the whole site.
   uvicorn app.main:app --port 8000      then open http://localhost:8000
"""
import os
from functools import lru_cache
from pathlib import Path

from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from linelab import KEEP, analytics as an, classify, load
from linelab.data import pretty

TOLS = (0.05, 0.10, 0.20)          # the three tolerances the dashboard offers
FRONTEND = Path(__file__).resolve().parents[2] / "frontend"

app = FastAPI(title="Line Signal API", description="Production line analytics: on-target share, efficiency, model, actions.")


@lru_cache(maxsize=1)
def state():
    """Load the CSV and fit both models once, the first time anything asks."""
    D = load()
    return D, an.analyze(D)


def tol_ok(tol: float) -> float:
    if not any(abs(tol - t) < 1e-9 for t in TOLS):
        raise HTTPException(400, "tol must be one of 0.05, 0.1, 0.2")
    return tol


@app.get("/api/health")
def health():
    D, _ = state()
    return {"ok": True, "rows": D.n, "columns": len(D.names)}


@app.get("/api/summary")
def summary(tol: float = 0.10):
    D, A = state()
    return an.summary(D, A, tol_ok(tol))


@app.get("/api/efficiency")
def efficiency(stage: int = Query(1, ge=1, le=2), k: int = 1, tol: float = 0.10):
    D, A = state()
    if k not in KEEP[stage]:
        raise HTTPException(400, "stage %d has measurements %s" % (stage, KEEP[stage]))
    e = an.eff_stats(D, A, stage, k, tol_ok(tol))
    e["level"] = an.level_series(D, stage, k) if e["flat"] else None
    return e


@app.get("/api/actions")
def actions(tol: float = 0.10):
    D, A = state()
    return an.actions(D, A, tol_ok(tol))


@app.get("/api/columns")
def columns():
    D, A = state()
    return [dict(name=c["name"], pretty=pretty(c["name"]), kind=c["kind"], node=c["node"]) for c in A["cl"]]


@app.get("/api/series")
def series(column: str, step: int = Query(60, ge=1, le=3600)):
    """Any one column, averaged over `step` seconds."""
    D, _ = state()
    if column not in D.cols:
        raise HTTPException(404, "no such column")
    return dict(column=column, step=step, values=an.column_series(D, column, step))


# The frontend: plain files, no build step.
@app.get("/", include_in_schema=False)
def home():
    return FileResponse(FRONTEND / "index.html")


app.mount("/", StaticFiles(directory=FRONTEND), name="frontend")
