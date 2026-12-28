"""Alert drafts. Fixed sentences filled with approved facts: no AI writes these,
so a draft can't contain a time, date or place that nobody approved."""
from datetime import date, timedelta

from facts import CONDITIONS, FLOW, GATES, RESTRICTIONS, period_dates

PLACES = {  # name as approved -> (Malayalam, Tamil, Hindi)
    "poringalkuthu": ("പൊരിങ്ങൽക്കുത്ത്", "பொரிங்கல்குத்து", "पोरिंगलकुथु"),
    "sholayar": ("ഷോളയാർ", "சோலையாறு", "शोलयार"),
    "chalakudy": ("ചാലക്കുടി", "சாலக்குடி", "चालकुडी"),
}
LANGS = {
    "en": {
        "name": "English", "col": None,
        "parts": ["early morning", "morning", "afternoon", "evening", "night"],
        "title": "DAM WATER WARNING: {river} River",
        "allowed": "Permission has been given to release water from {dam} dam into the {river} River (order dated {date}).",
        "between": "Water may be released from {a} to {b}.", "after": "Water may be released after {a}.",
        "daytime": "Water may be released in the daytime. The order gives no clock times.",
        "dates": "Dates: {a} to {b}.", "dates_until": "Dates: {a} to {b}, or until the flood threat ends.",
        "from": "From {a}.", "from_until": "From {a} until the flood threat ends.",
        "until": "This applies until the flood threat ends.",
        "night": "In an emergency, with the District Collector's permission, water may also be released at night.",
        "flowing": "The order says water is already being released into the river.",
        "danger": "Keep away from the river. The water may rise.",
        "limits": "Restrictions apply to: {items}.",
        "obey": "Follow instructions from the police and local officials.",
        "caveat": "This is a permission only. The order does not say exactly when the gates will open.",
        "items": RESTRICTIONS,
    },
    "ml": {
        "name": "Malayalam", "col": 0,
        "parts": ["പുലർച്ചെ", "രാവിലെ", "ഉച്ചയ്ക്ക്", "വൈകിട്ട്", "രാത്രി"],
        "title": "ഡാം ജല മുന്നറിയിപ്പ്: {river} പുഴ",
        "allowed": "{dam} ഡാമിൽ നിന്ന് {river} പുഴയിലേക്ക് വെള്ളം തുറന്നുവിടാൻ അനുമതി നൽകിയിട്ടുണ്ട് (ഉത്തരവ് തീയതി: {date}).",
        "between": "വെള്ളം തുറന്നുവിടാൻ അനുവദിച്ച സമയം: {a} മുതൽ {b} വരെ.", "after": "വെള്ളം തുറന്നുവിടാൻ അനുവദിച്ച സമയം: {a} മണിക്ക് ശേഷം.",
        "daytime": "വെള്ളം തുറന്നുവിടാൻ അനുവദിച്ച സമയം: പകൽ സമയം. കൃത്യമായ മണിക്കൂർ ഉത്തരവിൽ പറയുന്നില്ല.",
        "dates": "തീയതി: {a} മുതൽ {b} വരെ.", "dates_until": "തീയതി: {a} മുതൽ {b} വരെ, അല്ലെങ്കിൽ പ്രളയഭീഷണി ഒഴിവാകുന്നതുവരെ.",
        "from": "{a} മുതൽ.", "from_until": "{a} മുതൽ പ്രളയഭീഷണി ഒഴിവാകുന്നതുവരെ.",
        "until": "പ്രളയഭീഷണി ഒഴിവാകുന്നതുവരെ ഇത് ബാധകമാണ്.",
        "night": "അടിയന്തര സാഹചര്യത്തിൽ, ജില്ലാ കളക്ടറുടെ അനുമതിയോടെ, രാത്രിയിലും വെള്ളം തുറന്നുവിടാം.",
        "flowing": "പുഴയിലേക്ക് ഇപ്പോൾത്തന്നെ വെള്ളം ഒഴുക്കിവിടുന്നുണ്ടെന്ന് ഉത്തരവിൽ പറയുന്നു.",
        "danger": "പുഴയിൽ നിന്ന് അകലം പാലിക്കുക. ജലനിരപ്പ് ഉയരാം.",
        "limits": "നിയന്ത്രണമുള്ളവ: {items}.",
        "obey": "പോലീസിന്റെയും പ്രാദേശിക അധികൃതരുടെയും നിർദ്ദേശങ്ങൾ പാലിക്കുക.",
        "caveat": "ഇത് അനുമതി മാത്രമാണ്. ഷട്ടറുകൾ തുറക്കുന്ന കൃത്യസമയം ഉത്തരവിൽ ഇല്ല.",
        "items": {"entering": "പുഴയിൽ ഇറങ്ങൽ", "bathing": "കുളിക്കൽ", "playing": "പുഴയിൽ കളിക്കൽ",
                  "washing": "വസ്ത്രം അലക്കൽ", "photography": "ഫോട്ടോ എടുക്കൽ", "fishing": "മീൻപിടിത്തം",
                  "tourist_spots": "പുഴയോരത്തെ വിനോദസഞ്ചാര കേന്ദ്രങ്ങൾ"},
    },
    "ta": {
        "name": "Tamil", "col": 1,
        "parts": ["அதிகாலை", "காலை", "பிற்பகல்", "மாலை", "இரவு"],
        "title": "அணை நீர் எச்சரிக்கை: {river} ஆறு",
        "allowed": "{dam} அணையிலிருந்து {river} ஆற்றில் தண்ணீர் திறந்துவிட அனுமதி வழங்கப்பட்டுள்ளது (உத்தரவு தேதி: {date}).",
        "between": "தண்ணீர் திறந்துவிட அனுமதிக்கப்பட்ட நேரம்: {a} முதல் {b} வரை.", "after": "தண்ணீர் திறந்துவிட அனுமதிக்கப்பட்ட நேரம்: {a} மணிக்குப் பிறகு.",
        "daytime": "தண்ணீர் திறந்துவிட அனுமதிக்கப்பட்ட நேரம்: பகல் நேரம். எத்தனை மணிக்கு என்று உத்தரவில் குறிப்பிடப்படவில்லை.",
        "dates": "தேதி: {a} முதல் {b} வரை.", "dates_until": "தேதி: {a} முதல் {b} வரை, அல்லது வெள்ள அபாயம் நீங்கும் வரை.",
        "from": "{a} முதல்.", "from_until": "{a} முதல் வெள்ள அபாயம் நீங்கும் வரை.",
        "until": "வெள்ள அபாயம் நீங்கும் வரை இது பொருந்தும்.",
        "night": "அவசர நிலையில், மாவட்ட ஆட்சியரின் அனுமதியுடன், இரவிலும் தண்ணீர் திறந்துவிடப்படலாம்.",
        "flowing": "ஆற்றில் ஏற்கனவே தண்ணீர் திறந்துவிடப்படுகிறது என்று உத்தரவு கூறுகிறது.",
        "danger": "ஆற்றிலிருந்து விலகி இருங்கள். நீர்மட்டம் உயரக்கூடும்.",
        "limits": "கட்டுப்பாடுகள் உள்ளவை: {items}.",
        "obey": "காவல்துறை மற்றும் உள்ளூர் அதிகாரிகளின் அறிவுறுத்தல்களைப் பின்பற்றுங்கள்.",
        "caveat": "இது அனுமதி மட்டுமே. மதகுகள் திறக்கப்படும் சரியான நேரம் உத்தரவில் இல்லை.",
        "items": {"entering": "ஆற்றில் இறங்குதல்", "bathing": "குளித்தல்", "playing": "ஆற்றில் விளையாடுதல்",
                  "washing": "துணி துவைத்தல்", "photography": "புகைப்படம் எடுத்தல்", "fishing": "மீன்பிடித்தல்",
                  "tourist_spots": "ஆற்றங்கரை சுற்றுலா இடங்கள்"},
    },
    "hi": {
        "name": "Hindi", "col": 2,
        "parts": ["तड़के", "सुबह", "दोपहर", "शाम", "रात"],
        "title": "बाँध के पानी की चेतावनी: {river} नदी",
        "allowed": "{dam} बाँध से {river} नदी में पानी छोड़ने की अनुमति दी गई है (आदेश की तारीख: {date})।",
        "between": "पानी छोड़ने का अनुमत समय: {a} से {b} तक।", "after": "पानी छोड़ने का अनुमत समय: {a} बजे के बाद।",
        "daytime": "पानी छोड़ने का अनुमत समय: दिन में। आदेश में घंटे नहीं बताए गए हैं।",
        "dates": "तारीख: {a} से {b} तक।", "dates_until": "तारीख: {a} से {b} तक, या बाढ़ का खतरा टलने तक।",
        "from": "{a} से।", "from_until": "{a} से बाढ़ का खतरा टलने तक।",
        "until": "यह बाढ़ का खतरा टलने तक लागू है।",
        "night": "आपात स्थिति में, ज़िला कलेक्टर की अनुमति से, रात में भी पानी छोड़ा जा सकता है।",
        "flowing": "आदेश के अनुसार नदी में पानी पहले से छोड़ा जा रहा है।",
        "danger": "नदी से दूर रहें। जलस्तर बढ़ सकता है।",
        "limits": "इन पर पाबंदी है: {items}।",
        "obey": "पुलिस और स्थानीय अधिकारियों के निर्देशों का पालन करें।",
        "caveat": "यह केवल अनुमति है। गेट खुलने का सटीक समय आदेश में नहीं है।",
        "items": {"entering": "नदी में उतरना", "bathing": "नहाना", "playing": "नदी में खेलना",
                  "washing": "कपड़े धोना", "photography": "फ़ोटो लेना", "fishing": "मछली पकड़ना",
                  "tourist_spots": "नदी किनारे के पर्यटन स्थल"},
    },
}


def _clock(text, lang):
    hour, minute = map(int, text.split(":"))
    shown = f"{hour % 12 or 12}:{minute:02d}"
    if lang == "en":
        return f"{shown} {'AM' if hour < 12 else 'PM'}"
    part = 0 if hour < 4 else 1 if hour < 12 else 2 if hour < 16 else 3 if hour < 20 else 4
    # 04:00-04:59 is still "early morning" in these languages
    part = 0 if 3 < hour < 5 else 4 if hour == 0 else part
    return f"{LANGS[lang]['parts'][part]} {shown}"


def _date(d):
    return d.strftime("%d.%m.%Y")


def alert(v, lang):
    t, missing = LANGS[lang], []

    def place(name):
        if t["col"] is None:
            return name
        if name.lower() in PLACES:
            return PLACES[name.lower()][t["col"]]
        missing.append(f'The name "{name}" has no {t["name"]} spelling yet.')
        return name

    dam, river = place(v["dam"]), place(v["river"])
    items = [t["items"][r] for r in v["restrictions"] if r in t["items"]]
    lines = [t["title"].format(river=river), t["danger"]]  # what to do comes first, the details after
    if v["flow_now"] == "yes":
        lines.append(t["flowing"])
    if items:
        lines.append(t["limits"].format(items=", ".join(items)))
    lines += [t["obey"], t["allowed"].format(dam=dam, river=river, date=_date(date.fromisoformat(v["order_date"])))]
    hours = v["hours"]
    if hours == "daytime":
        lines.append(t["daytime"])
    elif hours.startswith("after "):
        lines.append(t["after"].format(a=_clock(hours[6:], lang)))
    elif hours:
        a, b = hours.split("-")
        lines.append(t["between"].format(a=_clock(a, lang), b=_clock(b, lang)))
    until = "until_threat_ends" in v["conditions"]
    if v["period"]:
        start, end = period_dates(v["period"])
        key = ("dates" if end else "from") + ("_until" if until else "")
        lines.append(t[key].format(a=_date(start), b=_date(end) if end else ""))
    elif until:
        lines.append(t["until"])
    if "night_emergency" in v["conditions"]:
        lines.append(t["night"])
    for r in v["restrictions"]:
        if r not in t["items"]:
            missing.append(f'Restriction left out, no fixed translation: "{r}"')
    for c in v["conditions"]:
        if c not in CONDITIONS:
            missing.append(f'Condition left out: "{c}"')
    lines.append(t["caveat"])
    return {"lang": lang, "name": t["name"], "text": "\n".join(lines), "missing": missing}


def make(v, today=None):
    today = today or date.today()
    warnings, old = [], ""
    ordered = date.fromisoformat(v["order_date"])
    end = period_dates(v["period"])[1] if v["period"] else None
    if end and end < today:
        old = f"OLD ORDER, dates ended {_date(end)}. NOT A CURRENT ALERT"
        warnings.append(f"The dates in this order ended on {_date(end)}. Do not use these drafts as a current alert.")
    elif ordered < today - timedelta(days=7):
        old = f"OLD ORDER, {_date(ordered)}. NOT A CURRENT ALERT"
        warnings.append(f"This order is from {_date(ordered)}, more than a week ago. Do not use these drafts as a "
                        "current alert unless you have checked it still applies.")
    if ordered > today:
        warnings.append("The order date is in the future. Check it.")
    if not v["hours"]:
        warnings.append("The order gives no hours, so the alerts don't mention any.")
    if not v["restrictions"]:
        warnings.append("No public restrictions were approved, so the alerts don't list any.")
    tasks = [dict(zip(("who", "what"), (p.strip() for p in t.partition("|")[::2]))) for t in v["tasks"]]
    return {"warnings": warnings, "old": old, "alerts": [alert(v, lang) for lang in LANGS], "tasks": tasks,
            "warning_bodies": v["warning_bodies"],
            "technical": {"Water already being released": FLOW.get(v["flow_now"], "Not stated"),
                          "Gates": GATES.get(v["gates"], "Not stated"),
                          "Level when written": v["level_now"] or "Not stated",
                          "Target or maximum level": v["level_limit"] or "Not stated",
                          "Release limit": v["max_release"] or "Not stated"}}
