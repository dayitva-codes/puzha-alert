import json
import sys
from datetime import date
from pathlib import Path
from types import SimpleNamespace as NS

import anthropic
import httpx
import pytest
from fastapi.testclient import TestClient

sys.path.insert(0, str(Path(__file__).parents[1]))
import app as web
import drafts
import reader
from facts import FACTS, clean, doubts, merge, same

SAMPLES = sorted(p.stem for p in web.SAMPLES.glob("*.json"))


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setattr(web, "DATA", tmp_path)
    return TestClient(web.app)


def open_sample(client, sid="B_2025-10-22"):
    r = client.post("/api/samples", json={"sample": sid})
    assert r.status_code == 200, r.text
    return r.json()


def put(client, o, key, value, confirmed=True):
    return client.put(f"/api/orders/{o['id']}/facts/{key}", json={"value": value, "confirmed": confirmed})


def approve_all(client, o):
    for k, f in o["facts"].items():
        r = put(client, o, k, f["second"])
        assert r.status_code == 200, (k, r.text)
    r = client.post(f"/api/orders/{o['id']}/approve", json={"name": "Tester"})
    assert r.status_code == 200, r.text
    return r.json()


def values(sid):
    return json.loads((web.SAMPLES / f"{sid}.json").read_text("utf-8"))["second"]


@pytest.mark.parametrize("sid", SAMPLES)
def test_sample_goes_from_scan_to_drafts(client, sid):
    o = open_sample(client, sid)
    assert "drafts" not in o
    for k, f in o["facts"].items():
        assert bool(f["places"]) == (f["second"] not in ("", [])), k
        for i in range(len(f["places"])):
            r = client.get(f"/api/orders/{o['id']}/source/{k}/{i}")
            assert r.content.startswith(b"\x89PNG")
    d = approve_all(client, o)["drafts"]
    assert [a["lang"] for a in d["alerts"]] == ["en", "ml", "ta", "hi"]
    assert d["warnings"], "these are old orders, so there must be a warning"


def test_different_readings_are_never_chosen_automatically(client):
    f = open_sample(client)["facts"]["restrictions"]
    assert f["status"] == "differ" and f["value"] is None
    assert "playing" in f["first"] and "bathing" in f["second"]


def test_every_source_line_has_an_english_meaning(client):
    for sid in SAMPLES:
        for k, f in open_sample(client, sid)["facts"].items():
            assert bool(f["english"]) == bool(f["places"]), (sid, k)


def test_started_orders_are_listed_and_unstarted_copies_do_not_pile_up(client):
    open_sample(client)
    o = open_sample(client)
    assert len(list(web.DATA.iterdir())) == 1 and client.get("/api/orders").json() == []
    put(client, o, "dam", "Poringalkuthu")
    again = open_sample(client)
    listed = client.get("/api/orders").json()
    assert again["id"] != o["id"] and [(x["id"], x["done"]) for x in listed] == [(o["id"], 1)]


def test_demo_leaves_only_the_disputed_fact(client):
    o = client.post("/api/demo").json()
    assert [k for k, f in o["facts"].items() if not f["confirmed"]] == ["restrictions"] and not o["approval"]
    assert client.post(f"/api/orders/{o['id']}/approve", json={"name": "Judge"}).status_code == 409
    put(client, o, "restrictions", o["facts"]["restrictions"]["second"])
    done = client.post(f"/api/orders/{o['id']}/approve", json={"name": "Judge"}).json()
    assert "bathing" in done["drafts"]["alerts"][0]["text"]
    assert client.get("/api/orders").json() == []


def test_amounts_need_a_number_and_unit(client):
    o = open_sample(client)
    assert put(client, o, "max_release", "4000 bananas").status_code == 422
    assert put(client, o, "level_now", "high").status_code == 422
    assert put(client, o, "max_release", "").status_code == 200


def test_different_names_are_not_called_the_same():
    assert not same("warning_bodies", ["Chalakudy Municipality"], ["Kodungallur Municipality"])
    assert same("warning_bodies", ["Municipality of Chalakudy"], ["Chalakudy Municipality"])
    assert not same("conditions", ["Only on weekdays"], ["Only if it rains"])


def test_water_already_flowing_is_said_in_every_language():
    order = drafts.make(values("A_2026-08-01"))
    for a in order["alerts"]:
        assert drafts.LANGS[a["lang"]]["flowing"] == a["text"].split("\n")[2]
    for a in drafts.make(values("B_2025-10-22"))["alerts"]:
        assert drafts.LANGS[a["lang"]]["flowing"] not in a["text"]


def test_unusual_values_need_a_second_look(client):
    for sid in SAMPLES:
        assert doubts(values(sid)) == [], sid
    v = values("A_2026-08-01") | {"hours": "18:00-06:00", "period": "2025-08-01 to 2026-08-03", "level_now": "985 m", "order_date": "2062-08-01"}
    assert len(doubts(v)) == 4
    o = open_sample(client)
    for k, f in o["facts"].items():
        put(client, o, k, "18:00-06:00" if k == "hours" else f["second"])
    url = f"/api/orders/{o['id']}/approve"
    assert client.post(url, json={"name": "T"}).status_code == 409
    assert client.post(url, json={"name": "T", "sure": True}).status_code == 200


def test_order_saved_before_a_new_fact_must_be_checked_again(client):
    o = approve_all(client, open_sample(client))
    path = web.DATA / o["id"] / "order.json"
    old = json.loads(path.read_text("utf-8"))
    del old["facts"]["flow_now"]
    path.write_text(json.dumps(old), "utf-8")
    got = client.get(f"/api/orders/{o['id']}").json()
    assert list(got["facts"]) == list(FACTS) and got["approval"] is None and not got["facts"]["flow_now"]["confirmed"]


def test_dam_and_river_names_are_not_doubled(client):
    o = open_sample(client)
    assert put(client, o, "dam", "Poringalkuthu Dam").json()["facts"]["dam"]["value"] == "Poringalkuthu"
    assert put(client, o, "river", "Chalakudy river").json()["facts"]["river"]["value"] == "Chalakudy"


def test_wrong_kind_of_pdf_is_flagged(client, monkeypatch):
    o = open_sample(client)
    empty = {k: [] if kind in web.reader.LISTS else "" for k, (_, kind, _r) in FACTS.items()} | {"dam": None}
    monkeypatch.setattr(web.reader, "read_order", lambda pages: (empty, empty, {}))
    web.ai_read(o["id"])
    assert "doesn't look like a dam release order" in client.get(f"/api/orders/{o['id']}").json()["error"]


def test_cannot_approve_until_every_fact_is_checked(client):
    o = open_sample(client)
    assert client.post(f"/api/orders/{o['id']}/approve", json={"name": "T"}).status_code == 409
    for k, f in o["facts"].items():
        if k != "restrictions":
            put(client, o, k, f["second"])
    r = client.post(f"/api/orders/{o['id']}/approve", json={"name": "T"})
    assert r.status_code == 409 and "Restrictions" in r.json()["detail"]


def test_a_change_removes_approval_and_drafts(client):
    o = approve_all(client, open_sample(client))
    r = put(client, o, "hours", "after 07:00").json()
    assert r["approval"] is None and "drafts" not in r


def test_approval_needs_a_name(client):
    o = open_sample(client)
    for k, f in o["facts"].items():
        put(client, o, k, f["second"])
    assert client.post(f"/api/orders/{o['id']}/approve", json={"name": " "}).status_code == 422


@pytest.mark.parametrize("key,bad", [("hours", "6 to 8"), ("hours", "25:00-26:00"), ("order_date", "2026-02-30"),
                                     ("order_date", ""), ("dam", " "), ("period", "2020-08-10 to 2020-08-04"),
                                     ("tasks", ["no divider"]), ("flow_now", "maybe"), ("hours", "06:00-06:00"), ("max_release", "-50 cumecs"), ("gates", "door"), ("restrictions", "bathing")])
def test_bad_values_are_refused(key, bad):
    with pytest.raises(ValueError):
        clean(key, bad)


def test_comparison_ignores_wording_but_not_numbers():
    assert same("level_limit", "Hold at 419.40 m", "419.4 metres")
    assert not same("level_limit", "2663 ft", "2663 m")
    assert not same("max_release", "200 cumecs", "400 cumecs")
    assert not same("restrictions", ["bathing"], ["playing"])
    assert not same("max_release", "", "200 cumecs")


def test_until_condition_and_times_reach_every_language():
    got = {a["lang"]: a["text"] for a in drafts.make(values("E_2020-08-03"), date(2020, 8, 4))["alerts"]}
    assert "or until the flood threat ends" in got["en"] and "6:00 AM to 4:00 PM" in got["en"]
    assert "പ്രളയഭീഷണി" in got["ml"] and "രാവിലെ 6:00" in got["ml"] and "വൈകിട്ട് 4:00" in got["ml"]
    assert "வெள்ள அபாயம்" in got["ta"] and "காலை 6:00" in got["ta"]
    assert "बाढ़ का खतरा" in got["hi"] and "सुबह 6:00" in got["hi"]
    for t in got.values():
        assert "04.08.2020" in t and "10.08.2020" in t and "{" not in t


@pytest.mark.parametrize("clock,en", [("00:30", "12:30 AM"), ("12:00", "12:00 PM"), ("04:30", "4:30 AM"), ("23:05", "11:05 PM")])
def test_clock(clock, en):
    assert drafts._clock(clock, "en") == en
    assert drafts._clock(clock, "hi").endswith(en[:-3])


def test_untranslated_items_are_flagged_not_dropped():
    v = values("E_2020-08-03") | {"restrictions": ["boating"], "conditions": ["Only on weekdays"], "dam": "Peechi"}
    for a in drafts.make(v)["alerts"]:
        assert any("boating" in m for m in a["missing"]) and any("weekdays" in m for m in a["missing"])
        assert (a["lang"] == "en") or any("Peechi" in m for m in a["missing"])


def test_fresh_order_has_no_old_order_warning():
    assert drafts.make(values("A_2026-08-01"), date(2026, 8, 1))["warnings"] == []


def test_rejects_bad_uploads(client):
    pdf = {"content-type": "application/pdf"}
    assert client.post("/api/orders", content=b"hello", headers=pdf).status_code == 400
    assert client.post("/api/orders", content=b"%PDF-junk", headers=pdf).status_code == 400
    assert client.post("/api/orders", content=b"%PDF", headers={"content-type": "text/plain"}).status_code == 415
    assert client.get("/api/orders/..%2f..").status_code == 404
    assert client.get("/api/setup", headers={"host": "evil.example"}).status_code == 400


def test_nothing_can_send():
    paths = set(web.app.openapi()["paths"])
    assert paths == {"/", "/api/setup", "/api/orders", "/api/samples", "/api/demo", "/api/orders/{oid}", "/api/orders/{oid}/read",
                     "/api/orders/{oid}/facts/{key}", "/api/orders/{oid}/approve", "/api/orders/{oid}/pages/{n}",
                     "/api/orders/{oid}/source/{key}/{i}"}


# Reading with a stand-in for Claude: checks our side of the exchange, not how well the AI reads.
class FakeClaude:
    def __init__(self, stop="end_turn", error=None):
        self.calls, self.stop, self.error = [], stop, error
        self.beta = NS(messages=self)

    def stream(self, **kw):
        self.calls.append(kw)
        if self.error:
            raise self.error
        v = values("B_2025-10-22")
        schema = kw["output_config"].get("format")
        if not schema:
            text = "typed text"
        elif isinstance(kw["messages"][0]["content"], str):
            text = json.dumps(v | {"restrictions": ["playing"], "hours": "sometime"})
        else:
            text = json.dumps({k: {"value": v[k], "quote": "q", "english": "e", "places": [{"page": 1, "top": 10, "bottom": 40},
                                                                          {"page": 9, "top": 1, "bottom": 2}]} for k in FACTS})
        reply = NS(stop_reason=self.stop, content=[NS(type="text", text=text)])

        class S:
            __enter__ = lambda s: s
            __exit__ = lambda s, *a: False
            get_final_message = lambda s: reply
        return S()


def pages():
    return [web.Image.new("RGB", (2000, 3000), "white")]


def test_reader_merges_two_separate_readings():
    c = FakeClaude()
    facts = merge(*reader.read_order(pages(), c))
    assert len(c.calls) == 3
    assert facts["dam"]["status"] == "agree"
    assert facts["restrictions"]["status"] == "differ" and facts["restrictions"]["value"] is None
    assert facts["hours"]["first"] is None and facts["hours"]["status"] == "single"
    assert len(facts["dam"]["places"]) == 1, "a place on a page that doesn't exist is dropped"
    text_step = [k for k in c.calls if isinstance(k["messages"][0]["content"], str)]
    assert "typed text" in text_step[0]["messages"][0]["content"]


@pytest.mark.parametrize("stop", ["refusal", "max_tokens", "schema_enforcement_failed"])
def test_unfinished_reading_is_an_error(stop):
    with pytest.raises(reader.ReadError):
        reader.read_order(pages(), FakeClaude(stop))


def test_sign_in_problem_is_explained():
    req = httpx.Request("POST", "http://x")
    try:
        err = anthropic.AuthenticationError("no", response=httpx.Response(401, request=req), body=None)
    except Exception:
        err = anthropic.AnthropicError("Could not resolve authentication method")
    with pytest.raises(reader.ReadError, match="isn't set up"):
        reader.read_order(pages(), FakeClaude(error=err))
