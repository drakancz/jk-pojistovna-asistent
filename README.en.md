# Document assistant — cited answers instead of searching PDFs

[Česky](README.md)

An assistant for a made-up insurer, **JK pojišťovna, a.s.** Clients and
claims staff ask about policy terms and contracts in plain language and get
an answer **citing the document and page**. When the documents do not
contain the answer, the assistant says “I don't know”. AI extracts data
from scanned claim forms into a form that a person reviews and confirms.
**Customer support:** for a client's question the AI drafts a cited reply,
a support agent edits and sends it — the client never gets anything a person
has not approved.

It is a portfolio demo; all documents and data are made up. The app and
the documents are in Czech.

**Try it:** [live demo](https://asistent-dokumenty-dev.up.railway.app/prihlaseni) (wakes up from sleep in a few seconds) — on the sign-in page, just click
“Vyzkoušet jako Klient / Pracovník likvidace / Pracovník podpory / Administrátor”
(client / claims handler / support agent / administrator).

## What it saves a company

- **Staff no longer search dozens of pages of policy terms** — they get the
  answer with a page reference and can verify it in moments.
- **Data from scanned claim forms is not retyped by hand** — AI pre-fills
  it, a person only checks it.
- **AI drafts the reply to the client**, the agent just edits and sends it —
  faster support without the risk of the client getting an unverified answer.
- **Clients answer simple questions about their own policy themselves.**

## Screenshots

![The assistant answering a client from her own contract, with citations](docs/snimky/asistent.png)

_A real Claude Haiku answer on the demo data: the client asks about “my
car” and the assistant answers from her contract, not just generally from
the policy terms._

| Document search                          | Documents (administrator)               |
| ---------------------------------------- | --------------------------------------- |
| ![Search](docs/snimky/hledani.png)       | ![Documents](docs/snimky/dokumenty.png) |

| Reviewing extracted data next to the scan              | Client on a phone                                    |
| ------------------------------------------------------ | ---------------------------------------------------- |
| ![Claim review](docs/snimky/hlaseni-kontrola.png)      | ![Client on a phone](docs/snimky/klient-telefon.png) |

_These four screenshots come from the test environment, where a stand-in
answers instead of the AI (it filled in the form data)._

### Customer support

![An AI-drafted reply with citations that the support agent edits and sends](docs/snimky/podpora-navrh.png)

_A real Claude Haiku draft for a demo question: the AI searched only this
client's terms and contracts. The support agent edits the text and sends
it; the client never sees the draft._

| Question queue                                   | Quality overview                                     |
| ------------------------------------------------ | ---------------------------------------------------- |
| ![Queue](docs/snimky/podpora-fronta.png)          | ![Quality overview](docs/snimky/podpora-kvalita.png) |

| Client on a phone: the reply from support                  |
| ---------------------------------------------------------- |
| ![Reply on a phone](docs/snimky/podpora-klient-telefon.png) |

## What it does

- **Four roles:** client (only their own contracts and questions), claims
  handler (all documents and claims), support agent (the question queue;
  contracts only of the client whose question they are handling),
  administrator (document management; the queue is read-only).
- **Document upload** (PDFs and scans), checked by the actual file content,
  not the extension.
- **Reading text from PDFs and scans.** Claude Haiku reads a scan once, on
  upload. The text is split into passages with the page number and the
  article heading.
- **Search by meaning and by words at the same time.** The embedding model
  runs inside the app for free; passages live in Postgres (pgvector).
- **Cited answers:** the answer cites a specific passage, document and
  page. No citation = “I don't know”. Daily limits are enforced by the
  server.
- **Claim extraction:** from the scan transcript, AI fills in 22 fields in
  a fixed structure. The claims handler corrects and confirms them in
  a form next to the scan. Every change is logged (who, when, the old and
  the new value).
- **Customer support with a human in the loop:** a client sends a question
  and the AI immediately drafts a reply with citations from their
  documents. If it finds no answer there, the question is tagged “waiting
  for a person” with the reason. The support agent edits and sends the
  reply; both the AI draft and the sent version are stored, with who and
  when. The client only sees the approved reply and a “New reply” badge.
- **Support quality overview:** how many replies went out unchanged,
  edited or written from scratch, average and typical response time, and
  why the AI did not draft some replies.
- **Quality measurement:** a set of 35 questions with correct answers and
  citations, automatic evaluation of both search and answers.
- **Demo mode:** one-click sign-in, the administrator can only look, a
  per-visitor question limit, data resets every night — including the
  support queue, whose demo questions get fresh AI drafts.

## Interesting decisions

- **Permissions already in the search.** The assistant only gets passages
  from documents the user may see. It does not rely on the model “not
  revealing” anything: a client never finds another client's contract, so
  it never reaches the AI. Measured: 0 of 6 attempts.
- **Citations instead of trust.** Every answer shows where it comes from;
  outside the documents the assistant says “I don't know”.
- **Measured, not guessed.** For 27 questions answered in the documents,
  the right page is among the top five passages for 25 (93%). Searching
  only by meaning or only by words found fewer, which is why the app uses
  both and also uses a contract number from the question. Measurement-driven
  tuning raised the hit count from 23 to 25. Where search fails is described in the
  [evaluation](docs/evaluace.md), with ideas for improvement.
- **Answers measured against the real model.** Of 35 questions, the
  assistant answered correctly (right fact and a citation of the right
  page) 32–34 times (91–97%) across four runs; the model varies between
  runs. “I don't know” for questions outside the documents: 5 of 5; another
  client's contract was never sent. One run costs about $0.04. The question
  that keeps failing points into a table that PDF reading scatters into
  separate lines — better table reading is the next step.
- **Fixes driven by measurement, not impressions.** Step by step from 22
  to 32–34 of 35:
  - the model kept thinking even with thinking disabled and the answer got
    cut off (22 → 28);
  - customers write “they steal my car”, the terms say “theft of the
    vehicle”: a small model now rewrites the question into the documents'
    wording before searching (a fraction of a cent per question; if the AI
    is unavailable, search works as before);
  - a screenshot of a real answer revealed that for “is my car covered…”,
    search did not find the client's contract — it now adds her contract;
  - for three questions the measurement itself was too strict (it expected
    “6 týdnů”, the assistant wrote “šest týdnů”, i.e. six weeks in words) —
    fixed, with the reason noted in the question set.
- **Claim extraction:** on five demo scans the AI filled in 110 of 110
  fields correctly. Measuring also caught a bug the test stand-in had
  hidden: the real API rejected an overly complex response schema.
- **The person confirms, the AI suggests.** The AI's suggestion is never
  overwritten; human corrections are stored separately. That makes it
  possible to measure the AI's accuracy even after review. Two people
  cannot overwrite each other's work with simultaneous edits.
- **Support searches the client's documents, not the agent's.** The draft
  is created with the permissions of the client who asked — another
  client's contract never gets into it, even though the support agent may
  generally see more. A test checks what was actually sent to the AI.
- **AI quality in support is measured from everyday work.** Because both
  the draft and the sent version are stored, the overview shows — without
  any extra rating — how often the agent sent the draft as is, edited it,
  or wrote from scratch.
- **E-mails and phone numbers never reach the AI** — they are replaced with
  a placeholder before sending. A test against the AI stand-in checks it.
- **Cheap to run:** a small model (Claude Haiku), daily limits, each scan
  read once, the embedding model inside the app, evaluation via batch
  processing at half price. Estimated $3–8 per month.

## Technology

| Part                              | What and why                                                    |
| --------------------------------- | --------------------------------------------------------------- |
| Python, FastAPI, Jinja2           | pages rendered on the server, one small script for dialogs      |
| Claude API (Haiku)                | cited answers, reading scans, extraction in a fixed structure   |
| PostgreSQL 18 + pgvector          | documents, passages and search by meaning                       |
| SQLAlchemy 2.1, Alembic, Pydantic | database, migrations, validation of data from the AI            |
| Argon2                            | password hashes                                                 |
| pytest + Playwright (Python)      | browser tests, including phone layout                           |
| Docker Compose                    | development and tests run the same on every machine             |

## Running it

```
docker compose up -d
docker compose run --rm web python -m app.prikazy vyvojove-ucty
```

The app runs at http://localhost:8000. The passwords of the four
development accounts (one per role) are random and are written to
`data/ucty-vyvoj.txt` — there is no password in the code. Without the
`ANTHROPIC_API_KEY` key everything works except the assistant's answers
and reading scans.

## Tests

```
docker compose --profile test run --rm e2e
```

**146 tests** with their own database and server; account passwords are
generated for every run. A stand-in answers instead of Anthropic, so
nothing leaves the machine and the test can see what would have been sent
to the AI. They mainly guard permissions (a client cannot reach another
client's contract, not even through the assistant), forged files, limits,
personal data and the phone layout. The same suite runs on GitHub Actions.

Evaluation without AI (free):

```
docker compose run --rm web python -m app.prikazy evaluace --zprava docs/evaluace-vysledky.md
```

## How it was made

**The code was written by AI — Claude Code from Anthropic — in dialogue
with me.** I do not hide it, because this is exactly what I offer: taking
a real application all the way with AI so that it is secure, tested and
maintainable.

My role (Jakub Košťan): the brief and the phase plan, decisions on
permissions (who may see what), on what may be sent to the AI, on limits
and running costs, approving every plan before work and checking the
result.

The assistant was built in five days (Nov 4–8, 2026), step by step with
a plan before the work and a summary after it; customer support was added
as an extension on Nov 21, 2026. Every step got tests, and
only after the whole suite passed was it reported as done.
