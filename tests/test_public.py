import importlib.util
import json
import subprocess
import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

sys.path.insert(0, str(Path(__file__).parents[1]))
import app as web
import build_public
import drafts


@pytest.fixture(scope="module")
def site(tmp_path_factory):
    out = build_public.build(tmp_path_factory.mktemp("s") / "site")
    spec = importlib.util.spec_from_file_location("public_index", out / "api" / "index.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return out, TestClient(mod.app), mod


def picks(facts):
    return {k: {"value": f["second"], "confirmed": True} for k, f in facts.items()}


def test_every_order_gives_the_same_drafts_as_the_full_app(site):
    out, c, mod = site
    for sid, base in mod.ORDERS.items():
        r = c.post("/api/act", json={"sample": sid, "values": picks(base["facts"]), "name": "Judge"}).json()
        want = json.loads((web.SAMPLES / f"{sid}.json").read_text("utf-8"))["second"]
        assert r["drafts"] == json.loads(json.dumps(drafts.make(want))), sid
        for k, f in base["facts"].items():
            assert all((out / "public" / "orders" / sid / f"{k}-{i}.jpg").exists() for i in range(len(f["places"])))


def test_visitor_cannot_skip_checks_or_send_bad_values(site):
    _, c, mod = site
    sid = "B_2025-10-22"
    good = picks(mod.ORDERS[sid]["facts"])
    assert c.post("/api/act", json={"sample": sid, "values": {}, "name": "x"}).status_code == 409
    assert c.post("/api/act", json={"sample": sid, "values": good, "name": " "}).status_code == 422
    assert c.post("/api/act", json={"sample": sid, "values": good, "key": "hours", "value": "soon", "confirmed": True}).status_code == 422
    assert c.post("/api/act", json={"sample": "../x"}).status_code == 404
    r = c.post("/api/act", json={"sample": sid, "values": good, "key": "dam", "value": "Sholayar", "confirmed": True}).json()
    assert r["approval"] is None and "drafts" not in r


def test_site_holds_no_keys_uploads_or_ai_code(site):
    out, c, mod = site
    names = {p.name for p in out.rglob("*")}
    assert not names & {"reader.py", "app.py", "data", ".env"} and not list(out.rglob("*.pdf"))
    assert {r.path for r in mod.app.routes} == {"/api/setup", "/api/act"}

@pytest.mark.parametrize("entry", ["setup.py", "act.py"])
def test_server_starts_without_the_project_folder_on_the_path(site, entry):
    """Vercel loads each file alone, so it has to find its own helper files."""
    out, _, _ = site
    code = ("import importlib.util, sys; s = importlib.util.spec_from_file_location('entry', sys.argv[1]); "
            "m = importlib.util.module_from_spec(s); s.loader.exec_module(m); print(len(m.app.routes) > 1)")
    r = subprocess.run([sys.executable, "-I", "-c", code, str(out / "api" / entry)], capture_output=True, text=True)
    assert r.stdout.strip() == "True", r.stderr
