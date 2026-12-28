"""PuzhaAlert, first version. Runs on this computer only and has no way to send anything."""
import hashlib
import io
import json
import re
import shutil
import threading
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path

import pypdfium2
from fastapi import Body, FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, HTMLResponse, Response
from fastapi.staticfiles import StaticFiles
from PIL import Image
from starlette.middleware.trustedhost import TrustedHostMiddleware

import drafts
import reader
from facts import CONDITIONS, FACTS, FLOW, GATES, RESTRICTIONS, blank, clean, doubts, merge

HERE = Path(__file__).parent
DATA, SAMPLES = HERE / "data", HERE / "samples"
DEMO = "B_2025-10-22"
MAX_BYTES, MAX_PAGES = 20_000_000, 10
lock = threading.RLock()

app = FastAPI(title="PuzhaAlert")
app.add_middleware(TrustedHostMiddleware, allowed_hosts=["localhost", "127.0.0.1", "testserver"])
app.mount("/static", StaticFiles(directory=HERE / "static"), name="static")


def folder(oid):
    if not re.fullmatch(r"[0-9a-f]{32}", oid) or not (DATA / oid / "order.json").exists():
        raise HTTPException(404, "Order not found.")
    return DATA / oid


def load(oid):
    order = json.loads((folder(oid) / "order.json").read_text("utf-8"))
    new = {k: f for k, f in blank().items() if k not in order["facts"]}
    if new:  # saved before this fact existed: someone has to check it, and approve again
        order["facts"] = {k: order["facts"].get(k) or new[k] for k in FACTS}
        order["approval"] = None
    return order


def save(order):
    path = DATA / order["id"] / "order.json"
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(order, ensure_ascii=False, indent=1), "utf-8")
    tmp.replace(path)


def view(order):
    out, values = dict(order), {k: f["value"] for k, f in order["facts"].items()}
    out["doubts"] = doubts(values) if all(f["confirmed"] for f in order["facts"].values()) else []
    if order["approval"]:
        out["drafts"] = drafts.make(values)
    return out


def pages_of(order):
    return [Image.open(DATA / order["id"] / f"p{n}.png") for n in range(1, order["pages"] + 1)]


def sample_reading(sample, pages):
    """Sample positions are stored on a 1500-pixel-wide page; turn them into fractions of page height."""
    sources = {}
    for key, s in sample["sources"].items():
        places = []
        for page, top, bottom in s["places"]:
            w, h = pages[page - 1].size
            height = 1500 * h / w
            places.append({"page": page, "top": max(0, top / height), "bottom": min(1, bottom / height)})
        sources[key] = {"quote": s["quote"], "english": s["english"], "places": places}
    return merge(sample["first"], sample["second"], sources)


def find_sample(digest):
    for p in SAMPLES.glob("*.json"):
        s = json.loads(p.read_text("utf-8"))
        if s["sha256"] == digest:
            return s
    return None


def not_a_dam_order(facts):
    return not facts["dam"]["second"] and not facts["gates"]["second"]


def ai_read(oid):
    try:
        with lock:
            pages = [p.copy() for p in pages_of(load(oid))]
        facts, error = merge(*reader.read_order(pages)), None
    except reader.ReadError as e:
        facts, error = None, str(e)
    except Exception as e:  # shown to the user, so a failed reading never looks unfinished
        facts, error = None, f"Reading failed: {type(e).__name__}: {e}"
    with lock:
        order = load(oid)
        order["state"], order["error"] = "review", error
        if facts:
            order.update(facts=facts, reading="live", approval=None)
            if not_a_dam_order(facts):
                order["error"] = ("This doesn't look like a dam release order: the AI found no dam and no gates to "
                                  "open. Check that you chose the right PDF.")
        save(order)


def start_ai(order):
    order.update(state="reading", error=None)
    save(order)
    threading.Thread(target=ai_read, args=(order["id"],), daemon=True).start()


def new_order(pdf, name):
    if not pdf.startswith(b"%PDF"):
        raise HTTPException(400, "That file isn't a PDF.")
    try:
        doc = pypdfium2.PdfDocument(pdf)
        count = len(doc)
    except pypdfium2.PdfiumError:
        raise HTTPException(400, "This PDF is damaged or locked with a password.")
    if not 1 <= count <= MAX_PAGES:
        raise HTTPException(400, f"This PDF has {count} pages. The limit is {MAX_PAGES}.")
    oid = uuid.uuid4().hex
    out = DATA / oid
    out.mkdir(parents=True)
    try:
        pages = []
        for n in range(count):
            w, h = doc[n].get_size()
            img = doc[n].render(scale=min(1400 / w, 1900 / h)).to_pil().convert("RGB")
            img.save(out / f"p{n + 1}.png")
            pages.append(img)
        (out / "order.pdf").write_bytes(pdf)
    except Exception:
        shutil.rmtree(out)
        raise HTTPException(400, "The pages of this PDF couldn't be opened.")
    order = {"id": oid, "name": name[:120], "pages": count, "state": "review", "error": None,
             "reading": "manual", "facts": blank(), "approval": None}
    if sample := find_sample(hashlib.sha256(pdf).hexdigest()):
        order.update(reading="saved", facts=sample_reading(sample, pages))
        save(order)
    else:
        start_ai(order)
    return order


@app.middleware("http")
async def headers(request: Request, call_next):
    response = await call_next(request)
    response.headers["Cache-Control"] = "no-store"
    response.headers["Content-Security-Policy"] = "default-src 'self'; frame-ancestors 'none'"
    return response


@app.get("/", response_class=HTMLResponse)
def home():
    return FileResponse(HERE / "static" / "index.html")


@app.get("/api/setup")
def setup():
    return {"facts": {k: {"label": l, "kind": kind, "required": r} for k, (l, kind, r) in FACTS.items()},
            "gates": GATES, "restrictions": RESTRICTIONS, "conditions": CONDITIONS, "flow": FLOW,
            "samples": [{"id": p.stem, "title": s["title"], "about": s["about"]}
                        for p in sorted(SAMPLES.glob("*.json")) for s in [json.loads(p.read_text("utf-8"))]]}


@app.get("/api/orders")
def recent():
    """Orders someone has started on, newest first, so work isn't lost when the page is closed."""
    out = []
    with lock:
        for p in sorted(DATA.glob("*/order.json"), key=lambda p: p.stat().st_mtime, reverse=True):
            o = json.loads(p.read_text("utf-8"))
            done = sum(f["confirmed"] for f in o["facts"].values())
            if not o.get("demo") and (done or o["reading"] != "saved"):
                out.append({"id": o["id"], "name": o["name"], "done": done, "total": len(FACTS),
                            "approved": bool(o["approval"]), "state": o["state"]})
    return out[:6]


@app.post("/api/orders")
async def upload(request: Request, name: str = "order.pdf"):
    # Asking for this exact type stops other websites from posting here through the browser.
    if request.headers.get("content-type") != "application/pdf":
        raise HTTPException(415, "Upload a PDF file.")
    body = bytearray()
    async for chunk in request.stream():
        body += chunk
        if len(body) > MAX_BYTES:
            raise HTTPException(413, "This file is over the 20 MB limit.")
    with lock:
        return view(new_order(bytes(body), name))


@app.post("/api/samples")
def open_sample(sample: str = Body(embed=True)):
    if sample not in {p.stem for p in SAMPLES.glob("*.json")}:
        raise HTTPException(404, "Sample not found.")
    name = "Order of " + json.loads((SAMPLES / f"{sample}.json").read_text("utf-8"))["title"]
    with lock:
        for p in DATA.glob("*/order.json"):  # reuse an unstarted copy instead of piling up new ones
            old = json.loads(p.read_text("utf-8"))
            if (old["name"] == name and old["reading"] == "saved" and old["state"] == "review" and not old["error"]
                    and not any(f["confirmed"] for f in old["facts"].values())):
                shutil.rmtree(p.parent)
        return view(new_order((SAMPLES / f"{sample}.pdf").read_bytes(), name))


@app.post("/api/demo")
def demo():
    """A real order with every fact pre-checked except the one where the two AI readings disagree."""
    with lock:
        for p in DATA.glob("*/order.json"):  # old demos are throwaway; keep recent ones that may be open
            if time.time() - p.stat().st_mtime > 86400 and json.loads(p.read_text("utf-8")).get("demo"):
                shutil.rmtree(p.parent)
        order = new_order((SAMPLES / f"{DEMO}.pdf").read_bytes(), "Demo: real order of 22 Oct 2025")
        order["demo"] = True
        for f in order["facts"].values():
            f["confirmed"] = f["value"] is not None
        save(order)
        return view(order)


@app.get("/api/orders/{oid}")
def get_order(oid: str):
    with lock:
        return view(load(oid))


@app.post("/api/orders/{oid}/read")
def read_again(oid: str, confirm: bool = Body(embed=True)):
    with lock:
        order = load(oid)
        if order["state"] == "reading":
            raise HTTPException(409, "This order is already being read.")
        start_ai(order)
        return view(order)


@app.put("/api/orders/{oid}/facts/{key}")
def set_fact(oid: str, key: str, value: str | list[str] = Body(), confirmed: bool = Body()):
    if key not in FACTS:
        raise HTTPException(404, "Unknown fact.")
    with lock:
        order = load(oid)
        if order["state"] == "reading":
            raise HTTPException(409, "Wait until reading has finished.")
        try:
            value = clean(key, value)
        except ValueError as e:
            raise HTTPException(422, str(e))
        order["facts"][key].update(value=value, confirmed=confirmed)
        order["approval"] = None  # any change needs a fresh approval
        save(order)
        return view(order)


@app.post("/api/orders/{oid}/approve")
def approve(oid: str, name: str = Body(), sure: bool = Body(default=False)):
    name = name.strip()[:80]
    if not name:
        raise HTTPException(422, "Enter the name of the person approving.")
    with lock:
        order = load(oid)
        left = [FACTS[k][0] for k, f in order["facts"].items() if not f["confirmed"]]
        if order["state"] == "reading" or left:
            raise HTTPException(409, "Still to check: " + ", ".join(left or ["reading"]))
        odd = doubts({k: f["value"] for k, f in order["facts"].items()})
        if odd and not sure:
            raise HTTPException(409, "Look at these again, then tick the box: " + " ".join(odd))
        order["approval"] = {"name": name, "at": datetime.now(timezone.utc).isoformat(timespec="seconds")}
        save(order)
        return view(order)


@app.get("/api/orders/{oid}/pages/{n}")
def page(oid: str, n: int):
    path = folder(oid) / f"p{n}.png"
    if not path.exists():
        raise HTTPException(404, "Page not found.")
    return FileResponse(path)


@app.get("/api/orders/{oid}/source/{key}/{i}")
def source(oid: str, key: str, i: int):
    """The part of the scanned page that a fact came from."""
    places = load(oid)["facts"].get(key, {}).get("places", [])
    if not 0 <= i < len(places):
        raise HTTPException(404, "No source for this fact.")
    p = places[i]
    with Image.open(folder(oid) / f"p{p['page']}.png") as img:
        top = max(0, int(p["top"] * img.height) - 6)
        bottom = min(img.height, max(top + 20, int(p["bottom"] * img.height) + 6))
        buf = io.BytesIO()
        # Trim the blank side margins so the text is easier to read.
        img.crop((int(img.width * 0.06), top, int(img.width * 0.96), bottom)).save(buf, "PNG")
    return Response(buf.getvalue(), media_type="image/png")
