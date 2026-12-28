# PuzhaAlert

**PuzhaAlert turns official dam release orders into warnings people can read.**
*Puzha* means "river" in Malayalam.

**Try it now: [puzha-alert.vercel.app](https://puzha-alert.vercel.app)** (no sign-in needed)

![An order in Malayalam becomes alerts in four languages](docs/1-home.png)

## The problem

When a dam on the Chalakudy River in Kerala must release water, the district signs an order. It says which dam, how much water, at what hours, and what people must not do at the river.

That order is a scanned legal letter of 2 to 4 pages, mostly in Malayalam. Many visitors at places like Athirappilly can't read it. The orders are published on the [Thrissur district website](https://thrissur.nic.in/en/document-category/disaster-management-authority/). In December 2026 we counted 22 of them for the Chalakudy River since 2020, by going through its list by hand.

## What PuzhaAlert does

| Step | What happens |
|---|---|
| **1. Upload** | Someone adds the official order as a PDF. |
| **2. Check** | AI lists 15 facts, reading the order in two separate ways. Each fact sits beside the scanned line it came from. |
| **3. Approve** | If the two readings disagree, the app doesn't guess. A person picks the right one, then approves. |
| **4. Drafts** | You get tourist alerts in English, Malayalam, Tamil and Hindi, and a task list for each department. |

It writes drafts only. It has no way to send a message.

## See it in one minute

Open [puzha-alert.vercel.app](https://puzha-alert.vercel.app) and press **Try the 1-minute demo**. It uses a real order from 22 October 2025. You need no PDF, account or key.

We pre-checked 14 facts. One is left for you, because the AI's two readings disagree:

![One reading says playing, the other says bathing](docs/2-check.png)

Pick the right one, approve, and see the alerts:

![Alert drafts in four languages](docs/3-drafts.png)

There is also a short [demo video](for-ppt/puzhaalert-demo.mp4).

## Why it's different

- **It shows its evidence.** You check a fact against the order itself, not against the AI's word.
- **It admits doubt.** In our test, one AI reading turned "bathing" into "playing" in 2 of 5 orders. One letter changed a safety rule. That is why the app is built to read twice and ask a person.
- **It can't make up an alert.** Alerts are fixed sentences filled with approved facts. AI doesn't write each alert.

## How accurate is it?

We tested one AI reading on five real orders from 2020 to 2026, 10 facts in each. **38 of 50 were fully right.** We scored strictly: a fact counts only if nothing the order says about it is wrong or missing.

| Order | 1 Aug 2026 | 22 Oct 2025 | 20 Aug 2025 | 7 Jul 2023 | 3 Aug 2020 |
|---|---|---|---|---|---|
| Correct out of 10 | 7 | 9 | 6 | 8 | 8 |

- **3 were wrong:** "bathing" read as "playing" in two orders, and one wrong count of local offices.
- **9 were incomplete:** mostly rules left out, such as the fishing limits or "until the flood threat ends".
- Every order number, date, dam name, water level and clock time was correct.

That is the reason a person checks every fact. Two limits on this score: it was checked with AI, so a Malayalam reader still has to confirm it. And we haven't measured how much the second reading helps. The full list of mistakes is in [docs/reading-test.md](docs/reading-test.md).

## What it can't do

- An order gives **permission** to release water. It doesn't say exactly when the gates open.
- If no order is published, PuzhaAlert can't warn anyone.
- AI wrote the Malayalam, Tamil and Hindi sentences. Native speakers must check them before real use.
- The five example orders use saved AI readings made during our test, not live ones. In them, 11 of the 15 facts were read twice and four (river, water already flowing, loudspeaker offices, tasks) once.
- Reading a new order is built, but not yet tested with a live AI key. The app is built to read all 15 facts twice.

## Who would use it

- **A district or panchayat office** uploads the order, checks the facts and approves.
- **A Malayalam reader should do the checking.** The English line under each fact is an AI translation, so it is a help, not proof.
- **Resorts, lifeguards and tourist police** could then share the approved text on their usual channels, such as notice boards or WhatsApp groups.

We haven't tested this with a real office or resort yet. That is our next step.

## Run it yourself

**Windows:** install [Python](https://www.python.org/downloads/), then double-click `start.bat`. The first start takes a few minutes. Open http://localhost:8765.

**Mac or Linux:**

```
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python -m uvicorn app:app --port 8765
```

The demo and the five real orders work straight away. To read a **new** order, sign in to Claude first:

`ant auth login   # or set ANTHROPIC_API_KEY, ant CLI: https://platform.claude.com/docs/en/cli-sdks-libraries/cli/quickstart`

Without that, you can type the facts in by hand.

## For technical judges

```
PDF -> page images -> AI reading 1: images to text to facts --\
                   -> AI reading 2: images to facts + line  ---> compare -> person checks -> fixed sentences -> drafts
```

- **Why two readings?** They work in different ways, so they are less likely to make the same mistake. A difference is a warning sign. If both make the same mistake, only the person checking can catch it.
- **Why no AI in the final step?** A safety alert must not contain a time or place that nobody approved.
- **What the server enforces:** approval is refused until all 15 facts are checked, and any later change cancels it.
- **AI model:** Claude Opus 5.6. If it declines a page, another Claude model takes over.
- **Tests:** `python -m pytest`

| File | What it does |
|---|---|
| `reader.py` | The two AI readings |
| `facts.py` | The 15 facts, their checks, and how readings are compared |
| `drafts.py` | The alert sentences in four languages |
| `app.py` | The full app, which runs on your own computer |
| `public_version/`, `build_public.py` | The public website. It has no AI key, receives no PDFs and stores nothing about visitors |
| `samples/` | Five real orders with saved readings |
| `test-pdfs/` | Two PDFs to try. The real one works everywhere. The made-up practice one works only in the full app, where you type its facts in |

## Credits

We used Claude, an AI model made by Anthropic, to help build the app, write its code and read the orders. Orders come from the Thrissur district website. The font is Fira Sans (licence in `static/fonts/`). This is a student project and is not connected to the Kerala government.
