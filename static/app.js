"use strict";
let setup, order, editing = false, polling = 0, busy = false, shownKey = "", shownAt = 0, unsaved = false, dirty = false;
const $ = id => document.getElementById(id), main = $("main");
const SOURCE = "https://thrissur.nic.in/en/document-category/disaster-management-authority/";
const HELP = {
  order_no: "The reference number printed on the order.", order_date: "The day the order was signed.",
  dam: "Which dam may release water.", river: "Which river the water goes into.",
  gates: "The part of the dam that may be opened.",
  flow_now: "Whether the order says water was already flowing into the river when it was written. If yes, the alerts say so near the top.", level_now: "How high the water behind the dam was at that time.",
  level_limit: "The level the dam should be held at, or must not go above.",
  max_release: "The most water allowed out. One cumec is 1,000 litres every second.",
  hours: "The time of day when water may be released.", period: "The first and last day this is allowed.",
  conditions: "Limits such as until, only if and except. These are easy to miss, so look carefully.",
  restrictions: "What people are told not to do at the river. This goes straight into the tourist alerts.",
  warning_bodies: "Local offices told to warn people by loudspeaker.",
  tasks: "Who must do what. This becomes the task list."};

// Text is always added as text, never as HTML, so an uploaded order can't run code here.
function el(tag, props = {}, ...kids) {
  const n = document.createElement(tag);
  for (const [k, v] of Object.entries(props)) {
    if (v === undefined) continue;
    if (k === "class") n.className = v;
    else if (k.startsWith("on")) n.addEventListener(k.slice(2), v);
    else if (k in n) n[k] = v;
    else n.setAttribute(k, v);
  }
  n.append(...tidy(kids));
  return n;
}
const tidy = kids => kids.flat(Infinity).filter(x => x !== null && x !== undefined && x !== false);
const fill = (...kids) => main.replaceChildren(...tidy(kids));
const button = (text, onclick, cls = "", more = {}) => el("button", {type: "button", class: cls, onclick, ...more}, text);
const p = (...kids) => el("p", {}, kids);

function toast(text) {
  $("toast").textContent = text; $("toast").classList.add("on"); clearTimeout(toast.t);
  toast.t = setTimeout(() => $("toast").classList.remove("on"), 4500);
}
// Errors stay until the person does something else, so nobody misses them.
function fail(e) { toast(e.message); clearTimeout(toast.t); toast.since = Date.now(); }
addEventListener("click", () => { if (toast.since && Date.now() - toast.since > 300) { toast.since = 0; $("toast").classList.remove("on"); } }, true);
async function api(path, method = "GET", body, type = "application/json") {
  return setup?.public ? publicApi(path, method, body) : call(path, method, body, type);
}
/* On the public website nothing is stored on the server. Orders live in this browser, and PDFs never leave it. */
const saved = () => { try { return JSON.parse(localStorage.getItem("orders")) || {}; } catch { return {}; } };
function keep(o) {
  const newest = [[o.id, {...o, at: Date.now()}], ...Object.entries(saved()).filter(([id]) => id !== o.id)].slice(0, 12);
  try { localStorage.setItem("orders", JSON.stringify(Object.fromEntries(newest))); unsaved = false; } catch { unsaved = true; }
  return o;
}
async function publicApi(path, method, body) {
  const [what, id, part, key] = path.split("?")[0].split("/");
  const start = async (sample, demo) => {
    let o = await call("act", "POST", {sample});
    if (demo) for (const f of Object.values(o.facts)) f.confirmed = f.value !== null;
    return keep({...o, id: crypto.randomUUID().replaceAll("-", ""), ...(demo && {demo, name: "Demo: real order of 22 Oct 2025"})});
  };
  if (what === "demo") return start("B_2025-10-22", true);
  if (what === "samples") return start(body.sample);
  if (what === "orders" && !id && method === "POST") {
    const hash = [...new Uint8Array(await crypto.subtle.digest("SHA-256", await body.arrayBuffer()))].map(b => b.toString(16).padStart(2, "0")).join("");
    const known = setup.samples.find(s => s.sha256 === hash);
    if (!known) throw new Error("This website can open only the five real orders below. Reading new orders needs the full app and an AI key.");
    return start(known.id);
  }
  if (what === "orders" && !id) return Object.values(saved()).filter(o => !o.demo).map(o => ({id: o.id, name: o.name, approved: !!o.approval, state: o.state,
    total: keys().length, done: keys().filter(k => o.facts[k].confirmed).length})).filter(o => o.done).slice(0, 6);
  const o = saved()[id] || (order?.id === id ? order : null);  // another tab may have newer checks
  if (!o) throw new Error("This order isn't saved in this browser.");
  if (!part) return o;
  const values = Object.fromEntries(keys().map(k => [k, {value: o.facts[k].value, confirmed: o.facts[k].confirmed}]));
  const next = await call("act", "POST", {sample: o.sample, values, ...(part === "facts" ? {key, ...body} : {name: body.name, sure: body.sure})});
  return keep({...next, id, name: o.name, demo: o.demo});
}
const pageUrl = n => order.sample ? `/orders/${order.sample}/p${n}.jpg` : `/api/orders/${order.id}/pages/${n}`;
const lineUrl = (key, i) => order.sample ? `/orders/${order.sample}/${key}-${i}.jpg` : `/api/orders/${order.id}/source/${key}/${i}`;
async function call(path, method = "GET", body, type = "application/json") {
  let r;
  try {
    r = await fetch("/api/" + path, {method, headers: body ? {"Content-Type": type} : {},
      body: body ? (type === "application/json" ? JSON.stringify(body) : body) : undefined});
  } catch { throw new Error("The app isn't responding. Check that it is still running."); }
  const data = await r.json().catch(() => ({}));
  if (!r.ok) throw new Error(typeof data.detail === "string" ? data.detail : "Something went wrong. Try again.");
  return data;
}

/* Moving around: #<order id>/<fact key | approve | drafts> */
const keys = () => Object.keys(setup.facts);
const place = () => location.hash.slice(1).split("/");
const nextKey = after => {
  const all = keys(), start = after ? all.indexOf(after) + 1 : 0;
  return [...all.slice(start), ...all.slice(0, start)].find(k => !order.facts[k].confirmed) || "approve";
};
const leave = () => !dirty || confirm("What you typed isn't saved yet. Leave without saving it?");
addEventListener("beforeunload", e => { if (dirty) e.preventDefault(); });
function go(o, where) {
  if (!leave()) return;
  dirty = false;
  order = o; editing = false;
  const hash = o ? `#${o.id}/${where || (o.approval ? "drafts" : nextKey())}` : location.pathname;
  history.pushState(null, "", hash);
  render(); window.scrollTo(0, 0); refocus();
}
const refocus = () => (document.querySelector("main h2[tabindex], #hero h1, main h1[tabindex]") || main).focus({preventScroll: true});
async function open(start) {
  if (busy) return;
  busy = true;
  try { go(await start()); $("toast").classList.remove("on"); } catch (e) { fail(e); } finally { busy = false; }
}
function render() {
  polling++;
  const [, where] = place();
  const now = !order ? "upload" : where === "drafts" && order.approval ? "drafts" : "check";
  const step = (id, text, on, act) => el("button", {type: "button", disabled: !on, onclick: act, ...(now === id ? {"aria-current": "step"} : {})}, text);
  $("steps").replaceChildren(step("upload", "1. Upload", true, () => go(null)),
    step("check", "2. Check", !!order, () => go(order, nextKey())),
    step("drafts", "3. Drafts", !!order?.approval, () => go(order, "drafts")));
  $("hero").replaceChildren();
  document.title = now === "upload" ? "PuzhaAlert: dam release orders into alert drafts" : `${order.name} | PuzhaAlert`;
  if (now === "upload") return renderHome();
  if (now === "drafts") return renderDrafts();
  if (order.state === "reading") return renderWaiting();
  where === "approve" ? renderApprove() : renderFact(where in setup.facts ? where : nextKey());
}
async function route() {
  const [id] = place(); editing = false;
  try { order = id ? await api("orders/" + id) : null; } catch (e) { order = null; fail(e); }
  render();
}

/* Words for people */
const MONTHS = "January February March April May June July August September October November December".split(" ");
const day = d => { const [y, m, n] = d.split("-"); return `${+n} ${MONTHS[m - 1]} ${y}`; };
const clock = t => { const [h, m] = t.split(":"); return `${h % 12 || 12}:${m} ${h < 12 ? "AM" : "PM"}`; };
const NONE = "Not stated in the order";
function plain(key, v) {
  const kind = setup.facts[key].kind;
  if (v === null || v === undefined) return "The AI couldn't read this";
  if (v === "" || (Array.isArray(v) && !v.length)) return NONE;
  if (kind === "date") return day(v);
  if (kind === "gates" || kind === "flow") return setup[kind][v] || v;
  if (kind === "hours") return v === "daytime" ? "Daytime, with no clock times given" : v.startsWith("after ") ? "After " + clock(v.slice(6)) : v.split("-").map(clock).join(" to ");
  if (kind === "period") return v.startsWith("from ") ? "From " + day(v.slice(5)) : v.split(" to ").map(day).join(" to ");
  if (kind === "text") return v.replace(/\b\d\d:\d\d\b/, clock);
  return v;
}
function words(key, v, other) {
  const said = plain(key, v);
  if (!Array.isArray(said)) return said;
  const names = setup[setup.facts[key].kind] || {};
  return el("ul", {}, said.map(x => {
    const t = names[x] || x.replace(" | ", ": "), text = t[0].toUpperCase() + t.slice(1);
    return el("li", {}, Array.isArray(other) && !other.includes(x) ? [el("span", {class: "only"}, text), el("span", {class: "sr"}, " (only in this reading)")] : text);
  }));
}

/* 1. Upload */
function send(f) {
  if (!f) return;
  if (!/\.pdf$/i.test(f.name)) return toast("That isn't a PDF. Choose a file ending in .pdf.");
  toast("Opening the order...");
  open(() => api("orders?name=" + encodeURIComponent(f.name), "POST", f, "application/pdf"));
}
const sample = id => open(() => api("samples", "POST", {sample: id}));
const picker = (text, cls) => el("label", {class: "btn " + cls}, text, el("input", {type: "file", accept: "application/pdf,.pdf",
  onchange: e => { const f = e.target.files[0]; send(f); e.target.value = ""; }}));
function renderHome() {
  const top = $("top");
  top.ondragover = e => { e.preventDefault(); top.classList.add("drag"); };
  top.ondragleave = () => top.classList.remove("drag");
  top.ondrop = e => { e.preventDefault(); top.classList.remove("drag"); if (!order) send(e.dataTransfer.files[0]); };
  $("hero").replaceChildren(el("div", {class: "hero"},
    el("div", {},
      el("h1", {tabIndex: -1}, "Turn a dam release order into warnings people can read"),
      p("When a dam in Thrissur has to let water out, the district signs an order in Malayalam. PuzhaAlert reads it, you check it, and it writes alert drafts in four languages."),
      el("div", {class: "actions"},
        button("Try the 1-minute demo", () => open(() => api("demo", "POST", {})), "lime"),
        setup.public ? button("See all five real orders", () => $("try").scrollIntoView(), "ghost") : picker("Upload an order PDF", "ghost")),
      el("p", {class: "fine"}, "The demo uses a real order. No PDF or sign-in needed."),
      el("p", {class: "fine"}, "Have an order PDF? ", el("a", {href: "#", onclick: e => { e.preventDefault(); $("which").scrollIntoView(); }}, "See what to upload")),
      el("p", {class: "fine"}, "Visiting the river? This is not a live warning. Follow the police and local officials.")),
    el("figure", {class: "scan"},
      el("div", {class: "paper"}, el("img", {src: "/static/example-order.jpg", alt: "Part of a real scanned order in Malayalam, with four lines marked", width: 860, height: 653}),
        [1, 2, 3, 4].map(n => el("span", {class: "mark m" + n}))),
      el("figcaption", {}, [["Order date", "22 Oct 2025"], ["Water level", "419.80 m"], ["When", "Daytime"], ["Most water", "200 cumecs"]].map(([a, b]) => el("span", {}, a, el("b", {}, b)))))));
  const qa = (q, ...a) => el("div", {class: "qa"}, el("h3", {}, q), el("div", {}, a));
  const recent = el("div");
  fill(recent,
    el("section", {class: "block", id: "why"}, el("h2", {}, "Why this is needed"),
      p("The official order exists, but the people at the river can't use it."),
      el("div", {class: "join"},
        qa("The problem", p("Dam orders for the Chalakudy River are scanned legal letters, mostly in Malayalam. A visitor from Chennai or Delhi can't read one, and the safety rules are deep inside it.")),
        qa("What PuzhaAlert does", p("AI finds 15 key facts and shows each one beside the line it came from. After a person approves them, you get tourist alerts in four languages and a task list for each department.")),
        qa("Why AI alone isn't enough", p("In our test, the AI read \"bathing\" as \"playing\" in two of five orders. One letter changed a safety rule. So the app is built to read every fact twice, and a person settles any difference. In the five saved examples, 11 of the 15 facts were read twice and four were read once.")),
        qa("How accurate it is", p("One AI reading got 38 of 50 facts fully right across five real orders. Most misses were left-out rules. This was checked with AI, not yet by a Malayalam reader. We haven't measured two readings yet.")),
        qa("What it can't do", p("An order gives permission to release water. It doesn't say exactly when the gates open. If no order is published, PuzhaAlert can't warn anyone. It writes drafts and never sends them. Reading a new order is built, but not yet tested with a live AI key.")))),
    el("section", {class: "block", id: "which"}, el("h2", {}, "Which PDF do I upload?"),
      p("The dam release order: the official letter that gives permission to open a dam's gates."),
      el("div", {class: "join"},
        qa("Who writes it", p("The Thrissur District Collector, who heads the district's disaster management authority.")),
        qa("What it looks like", p("A scanned letter of 2 to 4 pages, mostly in Malayalam, like the one at the top of this page. It names the dam, the water level and the hours when water may be released.")),
        qa("Where to get it", p("On the ", el("a", {href: SOURCE, target: "_blank", rel: "noopener"}, "Thrissur district website"), ". It opens in a new tab."),
          p("Look for a title that names a dam and says it will be opened or its water released. Press View, then save the PDF.")),
        qa("What not to upload", p("Weather alerts such as \"Orange Alert\", land reports, news articles or photos. The same website lists some of these too.")),
        qa("Upload it", el("p", {}, picker("Choose a PDF", ""))),
        setup.public
          ? qa("On this website", p("Only the five real orders below can be opened. Reading a new one needs the full app and an AI key, which we keep off the public site. Your PDF and your checks stay in this browser."))
          : qa("Before a new order", p("The app sends the pages to Claude to read them, which needs a Claude sign-in on this computer. Without one, you can fill in the facts by hand.")))),
    el("section", {class: "block", id: "try"}, el("h2", {}, "No PDF? Try a real order"),
      p("Five past orders for the Chalakudy River. The AI has already read them, so they open at once."),
      el("div", {class: "join"}, [...setup.samples].sort((a, b) => b.id.startsWith("B_") - a.id.startsWith("B_")).map((s, i) =>
        el("div", {class: "pick"}, el("h3", {}, s.title), p(i === 0 && "Best one to start with. ", s.about),
          button("Open", () => sample(s.id), "", {"aria-label": "Open order of " + s.title}))))));
  api("orders").then(list => {
    if (!list.length || order) return;
    recent.replaceWith(el("section", {class: "block"}, el("h2", {}, "Carry on where you stopped"),
      el("div", {class: "join"}, list.map(o => el("div", {class: "pick"}, el("h3", {}, o.name),
        p(o.approved ? "Approved. Drafts are ready." : o.state === "reading" ? "The AI is reading it." : `${o.done} of ${o.total} facts checked.`),
        button(o.approved ? "See drafts" : "Continue", () => open(() => api("orders/" + o.id))))))));
  }).catch(() => {});
}

/* 2. Check */
function renderWaiting() {
  fill(el("div", {class: "wait", role: "status"}, el("div", {class: "spin"}), el("div", {class: "title"}, el("h1", {}, "The AI is reading your order")),
    p("It reads the pages twice, separately, so mistakes show up as differences. This can take a few minutes."),
    el("div", {class: "row"}, p("You can close this page. The order will be on the Upload page when you come back."))));
  const id = order.id, mine = polling;
  setTimeout(async function tick() {
    if (mine !== polling) return;
    try {
      const o = await api("orders/" + id);
      if (mine !== polling) return;
      if (o.state !== "reading") return go(o);
    } catch (e) { fail(e); }
    setTimeout(tick, 2500);
  }, 1500);
}
async function setFact(key, value, stay) {
  const had = !!order.approval;
  const o = await api(`orders/${order.id}/facts/${key}`, "PUT", {value, confirmed: !stay});
  dirty = false; order = o; go(o, stay ? key : nextKey(key));
  if (had) toast("Approval removed because a fact changed. Approve again to get new drafts.");
}
// In the demo only, we know the answer, so say when it was missed.
function wrongPick() {
  const v = order.demo && order.facts.restrictions.confirmed && order.facts.restrictions.value;
  if (!v || (!v.includes("playing") && ["bathing", "fishing", "tourist_spots"].every(x => v.includes(x)))) return null;
  return el("div", {class: "note bad", role: "alert"}, p("Look again. The order says bathing (കുളി), not playing. It also lists fishing and riverside tourist spots. With a wrong pick, all four alerts would be wrong."),
    el("p", {}, button("Change my answer", () => go(order, "restrictions"))));
}
function head() {
  const done = keys().filter(k => order.facts[k].confirmed).length;
  const readAI = () => {
    if (order.reading !== "manual" && !confirm("Read this order again with Claude? It sends the pages to Claude and replaces every fact and check here.")) return;
    open(() => api(`orders/${order.id}/read`, "POST", {confirm: true}));
  };
  return [el("div", {class: "title small"}, el("div", {}, el("h1", {}, order.name), p(`${done} of ${keys().length} facts checked`)),
      order.reading === "saved" ? null : button(order.reading === "manual" ? "Try AI reading again" : "Read again", readAI)),
    unsaved && el("div", {class: "note bad", role: "alert"}, p("This browser can't save your work. Don't reload or close this page until you've copied your drafts.")),
    wrongPick(), order.demo && !order.approval && !wrongPick() && el("div", {class: "note"}, p(done === keys().length
      ? "Demo: all 15 facts are ready. Type any name below and approve to see the alerts."
      : "Demo: we pre-checked the facts where the AI gave one answer. One is left for you: the two AI readings disagree. Find this word in the scan: കുളി means bathing, കളി means playing.")),
    order.error && el("div", {class: "note bad", role: "alert"}, p(order.error), order.reading === "manual" && p("You can still fill in the facts by hand below."))];
}
function factList(current) {
  const diff = f => f.status === "differ" && !f.confirmed;
  return el("nav", {class: "list join", "aria-label": "All facts"}, keys().map(k => {
    const f = order.facts[k];
    return el("button", {type: "button", class: diff(f) ? "diff" : "", onclick: () => go(order, k), ...(k === current ? {"aria-current": "true"} : {})},
      setup.facts[k].label, el("small", {}, f.confirmed ? "Checked" : diff(f) ? "Pick one" : f.value === null ? "Empty" : ""));
  }), el("button", {type: "button", onclick: () => go(order, "approve"), ...(current === "approve" ? {"aria-current": "true"} : {})}, "Approve"));
}
function sourceBox(key, f) {
  const pages = Array.from({length: order.pages}, (_, i) => [el("a", {href: pageUrl(i + 1), target: "_blank"}, `Page ${i + 1}`), "  "]);
  return el("div", {class: "half src"}, el("h3", {}, "What the order says"),
    f.places.map((s, i) => el("figure", {}, el("img", {src: lineUrl(key, i), alt: `Scanned lines about ${setup.facts[key].label.toLowerCase()}, page ${s.page}`}),
      el("figcaption", {}, el("a", {href: pageUrl(s.page), target: "_blank"}, `See all of page ${s.page}`)))),
    f.quote && el("p", {class: "quote", lang: "ml"}, f.quote),
    f.english && !(order.demo && !f.confirmed) && el("p", {class: "english"}, "In English (by AI, from the second reading): ", f.english),
    !f.places.length && [p(f.status === "manual" ? "Find this in the order:" : "The AI found nothing about this. Look through the pages to be sure:"), p(pages),
      el("div", {class: "pages", tabIndex: 0, role: "region", "aria-label": "Pages of the order"}, Array.from({length: order.pages}, (_, i) => el("img", {src: pageUrl(i + 1), loading: "lazy", alt: `Page ${i + 1} of the order`})))]);
}
function renderFact(key) {
  const f = order.facts[key], info = setup.facts[key], all = keys(), at = all.indexOf(key);
  if (shownKey !== order.id + key) { shownKey = order.id + key; shownAt = Date.now(); }
  // A double-click must never check the next fact before anyone has seen it.
  const act = async (v, stay) => {
    if (busy || Date.now() - shownAt < 600) return;
    busy = true;
    try { await setFact(key, v, stay); } catch (e) { fail(e); } finally { busy = false; }
  };
  const fix = button("Fix it", () => { editing = true; render(); document.querySelector(".edit :is(input,textarea,select)")?.focus(); });
  const many = v => Array.isArray(v) && v.length ? "shown many" : "shown";
  let body;
  if (editing || (f.value === null && f.status !== "differ")) body = [el("h3", {}, editing ? "Type what the order says" : "Fill this in from the order"), editor(key, f)];
  else if (f.value === null) body = [el("h3", {}, "The AI read this twice and got two answers. Which one matches the order?"),
    el("div", {class: "two"}, [["First reading", f.first, f.second], ["Second reading", f.second, f.first]].map(([name, v, o]) =>
      el("div", {}, el("span", {class: "soft"}, name), el("div", {class: "grow " + many(v)}, words(key, v, o)),
        button("This one is right", () => act(v), "", {"aria-label": name + " is right"})))),
    (Array.isArray(f.first) || Array.isArray(f.second)) && el("p", {class: "row soft"}, el("span", {}, el("span", {class: "only"}, "Marked"), " words appear in only one reading.")),
    el("div", {class: "row"}, p("Neither is right?"), fix)];
  else body = [el("h3", {}, f.confirmed ? "You checked this" : f.status === "agree" ? (info.kind === "tasks" ? `Both AI readings found ${f.value.length} tasks. Check the wording.` : "Both AI readings say") : f.status === "single" ? "The AI says (read once only, so look closely)" : "You entered"),
    el("div", {class: many(f.value)}, words(key, f.value)),
    el("div", {class: "row"}, f.confirmed ? button("Next", () => go(order, nextKey(key)), "lime") : button("Yes, it matches", () => act(f.value), "lime"), fix,
      f.confirmed && button("Undo check", () => act(f.value, true), "text"))];
  fill(head(), el("div", {class: "work"}, factList(key),
    el("section", {class: "fact"}, el("h2", {tabIndex: -1}, info.label), el("p", {class: "help"}, HELP[key]),
      el("div", {class: f.places.length ? "join" : "join hand"}, sourceBox(key, f), el("div", {class: "half"}, body)),
      el("div", {class: "pager"}, at > 0 ? button("Back", () => go(order, all[at - 1]), "text") : el("span"),
        button(at < all.length - 1 ? "Skip for now" : "Go to approve", () => go(order, all[at + 1] || "approve"), "text")))));
}
function editor(key, f) {
  const {kind, label} = setup.facts[key], start = f.value ?? f.second ?? f.first ?? "";
  const err = el("p", {class: "err", id: "err", role: "alert"}), box = el("div", {class: "fields"});
  const field = (text, node) => el("label", {}, text, node), input = (type, value = "") => el("input", {type, value});
  const pick = (options, value) => { const s = el("select", {}, options.map(([v, t]) => el("option", {value: v}, t))); s.value = value; return s; };
  let read;
  if (kind === "restrictions" || kind === "conditions") {
    const names = setup[kind], list = Array.isArray(start) ? start : [];
    const boxes = Object.entries(names).map(([code, text]) => [code, el("input", {type: "checkbox", checked: list.includes(code)}), text[0].toUpperCase() + text.slice(1)]);
    const other = el("textarea", {value: list.filter(x => !(x in names)).join("\n")});
    box.append(el("div", {class: "checks"}, boxes.map(([, b, t]) => el("label", {}, b, t))), field("Anything else, one per line", other));
    read = () => [...boxes.filter(b => b[1].checked).map(b => b[0]), ...other.value.split("\n")];
  } else if (kind === "gates" || kind === "flow") {
    const s = pick([["", NONE], ...Object.entries(setup[kind])], start); box.append(field(label, s)); read = () => s.value;
  } else if (kind === "hours") {
    const t = start.match?.(/\d\d:\d\d/g) || [];
    const s = pick([["", NONE], ["daytime", "Daytime, no clock times"], ["after", "After a time"], ["between", "Between two times"]], start === "daytime" ? start : start.startsWith("after") ? "after" : start ? "between" : "");
    const a = input("time", t[0]), b = input("time", t[1]), fa = field("From", a), fb = field("To", b);
    const sync = () => { fa.hidden = !["after", "between"].includes(s.value); fb.hidden = s.value !== "between"; };
    s.onchange = sync; sync(); box.append(field(label, s), fa, fb);
    read = () => s.value === "after" ? "after " + a.value : s.value === "between" ? `${a.value}-${b.value}` : s.value;
  } else if (kind === "period") {
    const d = start.match?.(/\d{4}-\d\d-\d\d/g) || [];
    const s = pick([["", NONE], ["from", "From a date"], ["to", "Between two dates"]], start.startsWith("from") ? "from" : start ? "to" : "");
    const a = input("date", d[0]), b = input("date", d[1]), fa = field("First day", a), fb = field("Last day", b);
    const sync = () => { fa.hidden = !s.value; fb.hidden = s.value !== "to"; };
    s.onchange = sync; sync(); box.append(field(label, s), fa, fb);
    read = () => s.value === "from" ? "from " + a.value : s.value ? `${a.value} to ${b.value}` : "";
  } else if (kind === "lines" || kind === "tasks") {
    const t = el("textarea", {value: (start || []).join("\n"), rows: 8});
    box.classList.add("wide"); box.append(field(kind === "tasks" ? "One per line, as: who | what they must do" : "One per line", t)); read = () => t.value.split("\n");
  } else {
    const i = input(kind === "date" ? "date" : "text", start);
    box.append(field(setup.facts[key].required ? label : label + " (leave empty if not stated)", i)); read = () => i.value;
  }
  const missing = v => (kind === "hours" && /(after |-)$|^-/.test(v)) ? "Fill in the time." : (kind === "period" && /(from | to )$|^ to/.test(v)) ? "Fill in the date." : "";
  // Leaving a safety fact empty by accident must not count as "the order doesn't say".
  const sure = el("input", {type: "checkbox"}), none = el("label", {class: "tick", hidden: true}, sure, "I looked. The order does not state this.");
  const empty = v => Array.isArray(v) ? !v.some(x => x.trim()) : !v.trim();
  return el("form", {class: "edit", noValidate: true, oninput: () => { dirty = true; }, onsubmit: async e => {
    e.preventDefault(); const v = read(); err.textContent = missing(v); box.querySelectorAll("input,select,textarea").forEach(n => { const bad = !!err.textContent && !n.value; n.setAttribute("aria-invalid", bad); n.setAttribute("aria-describedby", "err"); });
    if (err.textContent) return;
    if (!setup.facts[key].required && empty(v) && !sure.checked) {
      none.hidden = false; err.textContent = "Nothing is filled in. If the order really doesn't say, tick the box and save again."; sure.focus(); return;
    }
    try { await setFact(key, v); } catch (x) { err.textContent = x.message; }
  }}, box, none, err, el("div", {class: "row"}, el("button", {type: "submit", class: "lime"}, "Save and continue"),
    editing && button("Cancel", () => { if (!leave()) return; dirty = false; editing = false; render(); refocus(); })));
}
function renderApprove() {
  const left = keys().filter(k => !order.facts[k].confirmed);
  const who = el("input", {type: "text", autocomplete: "name", value: order.approval?.name || ""});
  const err = el("p", {class: "err", role: "alert"}), sure = el("input", {type: "checkbox"});
  const blanks = keys().filter(k => plain(k, order.facts[k].value) === NONE).map(k => setup.facts[k].label);
  fill(head(), el("div", {class: "work"}, factList("approve"), el("section", {class: "fact"},
    el("h2", {tabIndex: -1}, left.length ? "Not ready to approve yet" : "Read it once more, then approve"),
    el("p", {class: "help"}, left.length ? `${left.length} ${left.length === 1 ? "fact still needs" : "facts still need"} checking.` : "The drafts will use exactly these facts."),
    left.length ? button("Check the next one", () => go(order, nextKey()), "lime") : [
      el("div", {class: "row gap"}, button("Go to the approve box", () => { who.scrollIntoView({block: "center"}); who.focus({preventScroll: true}); }, "lime")),
      blanks.length > 0 && el("div", {class: "note"}, p(`Marked "not stated in the order": ${blanks.join(", ")}. The alerts can't mention these, so make sure the order really doesn't say.`)),
      order.doubts?.length > 0 && el("div", {class: "note bad"}, order.doubts.map(x => p(x)), el("label", {class: "tick"}, sure, "I looked at the order again and this is right.")),
      el("dl", {class: "join"}, keys().map(k => el("div", {class: "sum"}, el("dt", {}, setup.facts[k].label), el("dd", {}, words(k, order.facts[k].value)),
        button("Change", () => go(order, k), "text", {"aria-label": "Change " + setup.facts[k].label})))),
      el("form", {class: "sign", onsubmit: async e => {
        e.preventDefault();
        try { go(await api(`orders/${order.id}/approve`, "POST", {name: who.value, sure: sure.checked}), "drafts"); } catch (x) { err.textContent = x.message; }
      }}, el("label", {class: "field"}, "Your name", who), el("button", {type: "submit", class: "lime"}, "Approve and write drafts")), err])));
}

/* 3. Drafts */
const OWN = {en: "English", ml: "മലയാളം", ta: "தமிழ்", hi: "हिन्दी"};
function renderDrafts() {
  const d = order.drafts;
  const copy = async a => {
    try { await navigator.clipboard.writeText("[DRAFT, NOT SENT]\n" + (d.old ? `[${d.old}]\n` : "") + a.missing.map(m => `[${m}]\n`).join("") + a.text); toast(`${a.name} draft copied.`); }
    catch { fail({message: "Couldn't copy. Select the text instead."}); }
  };
  fill(el("div", {class: "title"}, el("div", {}, el("h1", {}, "Your alert drafts"),
      p(`${order.name}. Approved by ${order.approval.name} on ${new Date(order.approval.at).toLocaleString("en-IN", {dateStyle: "medium", timeStyle: "short"})}.`)),
      button("Open another order", () => go(null))),
    unsaved && el("div", {class: "note bad"}, p("This browser can't save your work. Copy your drafts before you close this page.")),
    wrongPick(), d.warnings.length > 0 && el("div", {class: "note bad", role: "alert"}, d.warnings.map(w => p(w))),
    order.demo && el("div", {class: "note"}, p("This is a demo. You checked one fact and the rest were pre-checked. In real use, a person checks all 15.")),
    el("div", {class: "note"}, p("AI wrote the Malayalam, Tamil and Hindi sentences. A native speaker must check them before anyone uses them.")),
    el("section", {class: "block"}, el("h2", {}, "For tourists"), p("Nothing has been sent. Copy a draft to use it somewhere else."),
      el("div", {class: "langs", role: "group", "aria-label": "Jump to a language"}, d.alerts.map(a => button(OWN[a.lang], () => { $("alert-" + a.lang).scrollIntoView(); $("alert-" + a.lang).focus({preventScroll: true}); }, "", {lang: a.lang, "aria-label": a.name}))),
      el("div", {class: "alerts"}, d.alerts.map(a => el("article", {class: "alert", id: "alert-" + a.lang, tabIndex: -1},
        el("div", {class: "head"}, el("h3", {}, a.name, el("span", {class: "stamp"}, "Draft, not sent")), button("Copy", () => copy(a), "", {"aria-label": `Copy ${a.name} draft`})),
        el("p", {class: "text-body", lang: a.lang}, el("strong", {}, a.text.split("\n")[0]), "\n" + a.text.split("\n").slice(1).join("\n")), a.missing.length > 0 && el("div", {class: "note"}, a.missing.map(m => p(m))))))),
    el("section", {class: "block"}, el("h2", {}, "Tasks for each department"), p("What the order tells each office to do."),
      d.tasks.length ? el("dl", {class: "join"}, d.tasks.map(t => el("div", {class: "qa"}, el("dt", {}, t.who), el("dd", {}, t.what)))) : p("No tasks were approved.")),
    el("section", {class: "block"}, el("h2", {}, "Other details"),
      el("dl", {class: "join"}, Object.entries({...d.technical, "Loudspeaker warnings by": d.warning_bodies.join(", ") || NONE}).map(([k, v]) =>
        el("div", {class: "qa"}, el("dt", {}, k), el("dd", {}, v.replace(/\b\d\d:\d\d\b/, clock)))))),
    button("Back to the facts", () => go(order, "approve")));
}

window.addEventListener("popstate", async () => { await route(); refocus(); });
// The same order open in two tabs: show the newest checks.
window.addEventListener("storage", e => { if (e.key === "orders" && setup?.public && order && !editing) { order = saved()[order.id] || order; render(); } });
call("setup").then(s => { setup = s; return route(); }).catch(e => fill(el("h1", {tabIndex: -1}, "PuzhaAlert couldn't start"), el("p", {class: "row"}, e.message), el("div", {class: "row"}, button("Try again", () => location.reload(), "lime"))));
