"""Write every API answer the frontend asks for as a JSON file, so the site works with no server (any static host).
   python backend/export_static.py        -> frontend/data/*.json
File names match what frontend/app.js asks for."""
import json, sys
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from app.main import TOLS, state, tol_ok  # noqa
from linelab import KEEP, analytics as an
from linelab.data import pretty

OUT = Path(__file__).resolve().parents[1] / "frontend" / "data"


def put(name, obj):
    (OUT / name).write_text(json.dumps(obj, separators=(",", ":")))


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    D, A = state()
    for tol in TOLS:
        t = "%g" % tol
        put("summary_%s.json" % t, an.summary(D, A, tol))
        put("actions_%s.json" % t, an.actions(D, A, tol))
        for st in (1, 2):
            for k in KEEP[st]:
                e = an.eff_stats(D, A, st, k, tol)
                e["level"] = an.level_series(D, st, k) if e["flat"] else None
                put("efficiency_%d_%d_%s.json" % (st, k, t), e)
    put("columns.json", [dict(name=c["name"], pretty=pretty(c["name"]), kind=c["kind"], node=c["node"]) for c in A["cl"]])
    put("series.json", {n: an.column_series(D, n, 60) for n in D.names})      # every column, 1-minute averages
    put("snapshot.json", {"rows": D.n, "generated": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")})
    print("wrote", len(list(OUT.glob("*.json"))), "files to", OUT)


if __name__ == "__main__":
    main()
