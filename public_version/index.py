"""The public website. It keeps nothing: each visitor's checks stay in their own browser.
It only knows the five real orders, needs no AI key, and never receives anyone's PDF."""
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

from fastapi import Body, FastAPI, HTTPException

sys.path.insert(0, str(Path(__file__).parent))  # Vercel does not look in this folder by itself
import drafts
from facts import CONDITIONS, FACTS, FLOW, GATES, RESTRICTIONS, clean, doubts

ORDERS = json.loads((Path(__file__).parent / "orders.json").read_text("utf-8"))
app = FastAPI(title="PuzhaAlert", docs_url=None, redoc_url=None, openapi_url=None)


@app.get("/api/setup")
def setup():
    return {"public": True,
            "facts": {k: {"label": l, "kind": kind, "required": r} for k, (l, kind, r) in FACTS.items()},
            "gates": GATES, "restrictions": RESTRICTIONS, "conditions": CONDITIONS, "flow": FLOW,
            "samples": [{"id": k, **{x: o[x] for x in ("title", "about", "sha256")}} for k, o in ORDERS.items()]}


@app.post("/api/act")
def act(sample: str = Body(), values: dict[str, dict] = Body(default={}), key: str | None = Body(default=None),
        value: str | list[str] | None = Body(default=None), confirmed: bool = Body(default=False),
        name: str | None = Body(default=None, max_length=200), sure: bool = Body(default=False)):
    """Rebuild the order from our own copy, add the visitor's choices, check every value again."""
    if sample not in ORDERS or (key is not None and key not in FACTS):
        raise HTTPException(404, "Order not found.")
    base = ORDERS[sample]
    facts = {k: dict(f) for k, f in base["facts"].items()}
    if key is not None:
        values = values | {key: {"value": value, "confirmed": confirmed}}
    for k, v in values.items():
        if k in facts:
            new = v.get("value")
            if new is not None:
                try:
                    new = clean(k, new)
                except ValueError as e:
                    raise HTTPException(422, str(e))
            facts[k].update(value=new, confirmed=v.get("confirmed") is True and new is not None)
    out = {"sample": sample, "name": f"Order of {base['title']}", "pages": base["pages"], "state": "review",
           "error": None, "reading": "saved", "facts": facts, "approval": None}
    chosen = {k: f["value"] for k, f in facts.items()}
    out["doubts"] = doubts(chosen) if all(f["confirmed"] for f in facts.values()) else []
    if name is not None:
        if not name.strip():
            raise HTTPException(422, "Enter the name of the person approving.")
        left = [FACTS[k][0] for k, f in facts.items() if not f["confirmed"]]
        if left:
            raise HTTPException(409, "Still to check: " + ", ".join(left))
        if out["doubts"] and not sure:
            raise HTTPException(409, "Look at these again, then tick the box: " + " ".join(out["doubts"]))
        out["approval"] = {"name": name.strip()[:80], "at": datetime.now(timezone.utc).isoformat(timespec="seconds")}
        out["drafts"] = drafts.make(chosen)
    return out
