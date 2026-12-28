"""The facts we take from an order: names, checks, and comparing two readings."""
import re
from datetime import date

RESTRICTIONS = {
    "entering": "entering the river", "bathing": "bathing", "playing": "playing in the river",
    "washing": "washing clothes", "photography": "taking photos", "fishing": "fishing",
    "tourist_spots": "riverside tourist spots",
}
CONDITIONS = {
    "until_threat_ends": "Applies until the flood threat ends",
    "night_emergency": "Release at night allowed only in an emergency, with the District Collector's permission",
}
GATES = {
    "sluice_valves": "Sluice valves", "spillway_shutters": "Spillway shutters",
    "crest_or_radial_gates": "Crest or radial gates", "gates_type_not_stated": "Gates (type not stated)",
}
FLOW = {"yes": "Yes, water is already flowing into the river", "no": "No, not yet"}
# key: (label, kind, must have a value)
FACTS = {
    "order_no": ("Order number", "text", True),
    "order_date": ("Order date", "date", True),
    "dam": ("Dam", "text", True),
    "river": ("River", "text", True),
    "gates": ("Gates to open", "gates", False),
    "flow_now": ("Is water already being released?", "flow", False),
    "level_now": ("Water level when written", "text", False),
    "level_limit": ("Target or maximum level", "text", False),
    "max_release": ("Release limit", "text", False),
    "hours": ("Hours when release is allowed", "hours", False),
    "period": ("Dates", "period", False),
    "conditions": ("Conditions (until, only if, except)", "conditions", False),
    "restrictions": ("Restrictions on the public", "restrictions", False),
    "warning_bodies": ("Offices giving loudspeaker warnings", "lines", False),
    "tasks": ("Tasks for each department", "tasks", False),
}
LISTS = {"conditions", "restrictions", "lines", "tasks"}
CLOCK = r"([01]\d|2[0-3]):[0-5]\d"


def _day(text):
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", text):
        raise ValueError("Use a date like 2026-08-01.")
    try:
        return date.fromisoformat(text)
    except ValueError:
        raise ValueError(f"{text} is not a real date.")


def period_dates(value):
    """Return (start, end); end is None for 'from <date>'."""
    if m := re.fullmatch(r"(\S+) to (\S+)", value):
        start, end = _day(m[1]), _day(m[2])
        if end < start:
            raise ValueError("The end date is before the start date.")
        return start, end
    if m := re.fullmatch(r"from (\S+)", value):
        return _day(m[1]), None
    raise ValueError("Use '2020-08-04 to 2020-08-10' or 'from 2023-07-07'.")


def clean(key, value):
    """Tidy and check one value. Raises ValueError with a message for the reviewer."""
    label, kind, required = FACTS[key]
    if kind in LISTS:
        if not isinstance(value, list) or not all(isinstance(v, str) for v in value):
            raise ValueError(f"{label} must be a list.")
        value = list(dict.fromkeys(v.strip() for v in value if v.strip()))
        if kind == "tasks" and any(not all(p.strip() for p in v.partition("|")[::2]) for v in value):
            raise ValueError("Write each task as: who | what they must do")
        return value
    if not isinstance(value, str):
        raise ValueError(f"{label} must be text.")
    value = value.strip()
    amount = r"\d+(?:\.\d+)?\s*(?:%s)\b"
    if key in ("level_now", "level_limit", "max_release") and re.search(r"(?:^|\s)[-−]\s*\d", value):
        raise ValueError("The number can't be below zero.")
    if value and key == "max_release" and not re.search(amount % "cumecs?|cusecs?", value, re.I):
        raise ValueError("Write a number and a unit, like 200 cumecs.")
    if value and key in ("level_now", "level_limit") and not re.search(amount % "m|ft|metres?|meters?|feet", value, re.I):
        raise ValueError("Write a number and a unit, like 419.80 m or 2663 ft.")
    if key in ("dam", "river"):  # the drafts add these words, and names are looked up without them
        value = re.sub(r"\s+(dam|river)$", "", value, flags=re.I)
    if not value:
        if required:
            raise ValueError(f"{label} can't be empty.")
        return value
    if kind == "date":
        _day(value)
    elif kind == "period":
        period_dates(value)
    elif kind == "gates" and value not in GATES:
        raise ValueError("Choose a gate type from the list.")
    elif kind == "flow" and value not in FLOW:
        raise ValueError("Choose yes, no or not stated.")
    elif kind == "hours" and re.fullmatch(r"(\d\d:\d\d)-\1", value):
        raise ValueError("The start and end times are the same.")
    elif kind == "hours" and not re.fullmatch(rf"daytime|after {CLOCK}|{CLOCK}-{CLOCK}", value):
        raise ValueError("Use '06:00-18:00', 'after 06:00' or 'daytime'.")
    return value


def _amount(text):
    m = re.search(r"(\d+(?:\.\d+)?)\s*(m|f)", text, re.I)
    return (float(m[1]), m[2].lower()) if m else None


def doubts(v, today=None):
    """Values that are possible but unusual. The person must confirm them before approving."""
    out, ordered = [], date.fromisoformat(v["order_date"])
    if ordered > (today or date.today()):
        out.append("The order date is in the future.")
    if v["period"] and period_dates(v["period"])[0] < ordered:
        out.append("The release starts before the date of the order.")
    if m := re.fullmatch(r"(\S+)-(\S+)", v["hours"]):
        if m[1] > m[2]:
            out.append("The hours run through the night.")
    now, limit = _amount(v["level_now"]), _amount(v["level_limit"])
    if now and limit and now[1] == limit[1] and abs(now[0] - limit[0]) > 0.1 * limit[0]:
        out.append("The water level is very different from the target or maximum level.")
    return out


def _word_sets(items):
    """Names compared by their words, so 'Municipality of Chalakudy' equals 'Chalakudy Municipality'."""
    skip = {"the", "of", "and", "secretary", "grama"}
    return frozenset(frozenset(w for w in re.findall(r"\w+", v.lower()) if w not in skip) for v in items)


def _norm(key, value):
    kind = FACTS[key][1]
    if kind == "tasks":
        return len(value)  # wording always differs between readings, so the screen asks for a closer look
    if kind == "lines":
        return _word_sets(value)
    if kind in ("conditions", "restrictions"):
        known = RESTRICTIONS if kind == "restrictions" else CONDITIONS
        return frozenset(v for v in value if v in known), _word_sets(v for v in value if v not in known)
    if key in ("level_now", "level_limit", "max_release"):
        units = {"feet": "ft", "foot": "ft", "metres": "m", "meters": "m", "metre": "m", "meter": "m"}
        words = [units.get(w, w) for w in re.findall(r"[a-z]+", value.lower())]
        return ([float(n) for n in re.findall(r"\d+(?:\.\d+)?", value)],
                {w for w in words if w in ("ft", "m", "cumecs", "cumec")})
    return re.sub(r"\s+", "", value).lower()


def same(key, first, second):
    return _norm(key, first) == _norm(key, second)


def merge(first, second, sources):
    """Build the review list. A fact with two different readings starts with no value,
    so a person has to choose; nothing is picked for them."""
    out = {}
    for key in FACTS:
        a, b = first.get(key), second.get(key)
        src = sources.get(key) or {}
        status = "single" if a is None or b is None else "agree" if same(key, a, b) else "differ"
        out[key] = {
            "first": a, "second": b, "status": status, "confirmed": False,
            "value": None if status == "differ" else (b if b is not None else a),
            "quote": src.get("quote", ""), "english": src.get("english", ""), "places": src.get("places", []),
        }
    return out


def blank():
    return {k: {"first": None, "second": None, "status": "manual", "confirmed": False,
                "value": None, "quote": "", "english": "", "places": []} for k in FACTS}
