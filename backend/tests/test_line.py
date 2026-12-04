"""Checks the Python numbers against the values the browser dashboard shows, and the API against its own rules.   cd backend && python -m pytest"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import pytest
from fastapi.testclient import TestClient

from app.main import app, state
from linelab import KEEP, analytics as an

D, A = state()
client = TestClient(app)


def test_rows_and_dropouts():
    assert D.n == 14088 and len(D.names) == 115
    assert D.dropouts == 56 and D.valid.sum() == 14032


def test_split_sizes():
    assert A["fit"][1]["n_train"] == 10765 and A["fit"][1]["n_test"] == 3267


def test_on_target_averages_at_10_percent():
    ms = an.measure_stats(D, 0.10)
    avg = lambda a: sum(x["within"] for x in a) / len(a)
    assert round(avg(ms[1]), 2) == 0.10 and round(avg(ms[2]), 2) == 0.11


def test_influence_adds_to_one_and_machine3_leads_stage1():
    for st in (1, 2):
        assert sum(A["inf"][st]["groups"].values()) == pytest.approx(1.0)
    g = A["inf"][1]["groups"]
    assert max((k for k in g if k != "amb"), key=g.get) == "m3" and round(g["m3"], 2) == 0.41
    assert round(A["inf"][2]["groups"]["s1"], 2) == 0.69


def test_r2_range():
    r2 = [r["r2"] for st in (1, 2) for r in A["fit"][st]["res"]]
    assert 0.36 < min(r2) and max(r2) < 0.97


def test_blocks_are_shares():
    for st in (1, 2):
        for k in KEEP[st]:
            e = an.eff_stats(D, A, st, k, 0.2)
            assert all(0 <= b["share"] <= 1 for b in e["blocks"]) and 0 <= e["share"] <= 1


def test_api_summary_and_efficiency():
    s = client.get("/api/summary?tol=0.1").json()
    assert s["data"]["rows"] == 14088 and s["kpi"]["top_machine"] == "Machine 3"
    e = client.get("/api/efficiency?stage=2&k=13&tol=0.2").json()
    assert e["flat"] is False and len(e["blocks"]) > 20


def test_api_rejects_bad_input():
    assert client.get("/api/summary?tol=0.3").status_code == 400
    assert client.get("/api/efficiency?stage=1&k=4&tol=0.1").status_code == 400
    assert client.get("/api/series?column=nope").status_code == 404


def test_frontend_is_served():
    r = client.get("/")
    assert r.status_code == 200 and "Production Line Signal" in r.text
