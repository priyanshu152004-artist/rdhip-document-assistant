# RDHIP Document Assistant: cited answers from project documents (RAG)

By Priyanshu Tiwari. Full Stack Developer case study, Assignment 3.

A chatbot that answers engineers' questions **only** from a road project's documents. Every statement cites the document and page. When a circular has
amended a clause, the bot answers with the amended rule. Documents that a user is not allowed to see are
never shown to that user.

## For reviewers

**Live demo:** https://rdhip-document-assistant.onrender.com, running Groq `openai/gpt-oss-120b`. A scheduled
GitHub Actions job pings it every 10 minutes to keep Render's free instance awake. If it was asleep, the first
visit takes about a minute. Click a demo user on the login page, or type:

| Username | Password | Sees |
|---|---|---|
| `eng.pkg1` | `pkg1pass` | Engineer on PKG-1, plus project-wide documents |
| `eng.pkg2` | `pkg2pass` | Engineer on PKG-2, plus project-wide documents |
| `admin` | `admin123` | Uploads, users, feedback, time and cost per answer |
| `ho` | `hopass` | Head office: every document |

To replace a document, use `seed/corrections/minutes_mom-03_corrected.pdf` (code `MOM-03`, package `PKG-2`,
tick "corrected version"). Uploads reset when the free instance restarts. **To run it yourself with your own
key**, see sections 1 and 2.

| Deliverable | Where |
|---|---|
| Repository and README | this page |
| Presentation (12 slides) | [`docs/RDHIP_Document_Assistant.pptx`](docs/RDHIP_Document_Assistant.pptx) |
| Screen recording (3–5 min) | [Watch on Google Drive](https://drive.google.com/file/d/1EyJyTY1yxiOdVLWwYMG0ihwwlRM6n4pX/view?usp=sharing) |
| Live demo | https://rdhip-document-assistant.onrender.com |

It implements **all four variants (A, B, C and D)**, because the variant had not been assigned when this was built.
See [Variants](#variants-a-b-c-d-all-implemented).

---

## 1. Run it (one command)

```bash
cp .env.example .env          # optional: add an LLM key (see section 2)
docker compose up --build
```

Then open **http://localhost:8000**. (`make up` does the same; `make test`, `make eval` and `make scenario` run the
tests, the evaluation and the panel scenario.) On first start, the 26 sample PDFs in `seed/docs` are queued and indexed in
the background, including OCR of the 2 scanned pages. This takes under a minute. The Documents tab shows the
progress of each file.

The login page lists the demo users (dev mode):

| User | Password | Sees |
|---|---|---|
| `eng.pkg1` | `pkg1pass` | Engineer, PKG-1 plus project-wide documents |
| `eng.pkg2` | `pkg2pass` | Engineer, PKG-2 plus project-wide documents |
| `eng.pkg13` | `pkg13pass` | Engineer, PKG-1 and PKG-3 |
| `ho` | `hopass` | Head office: everything |
| `admin` | `admin123` | Admin: uploads, users, feedback, time and cost screen |

**Without Docker:** you need Python 3.11+, plus `tesseract-ocr` and `poppler-utils` from your OS package manager.

```bash
pip install -r requirements.txt
uvicorn app.main:app --port 8000
```

## Deployment: live on Render

The app is deployed at **https://rdhip-document-assistant.onrender.com** on Render's free plan, from this
repository's `render.yaml` and `Dockerfile`.

| | |
|---|---|
| Host | Render web service, free plan (512 MB RAM, 0.1 CPU), Docker runtime |
| Model | Groq `openai/gpt-oss-120b`, reasoning effort low |
| Embeddings | hashing embedder, to stay well inside 512 MB (peaks around 70 MB) |
| Documents | the 26 sample PDFs are indexed (OCR included) when the image is built, so every start is ready at once |
| API key | stored in Render's Environment settings (`LLM_API_KEY`), never in the repository |
| Keep-alive | `.github/workflows/keepalive.yml` pings `/api/health` every 10 minutes so the free instance doesn't sleep |

How the free plan behaves:
* **Sleep.** It sleeps after 15 minutes without visitors; the keep-alive job prevents that. GitHub can delay
  scheduled runs, so open the link a few minutes before a demo. Disable the workflow after the review.
* **Reset.** The disk is wiped on every restart: uploads, chats and feedback reset, and the original 26
  documents come back. For persistent data, use a paid plan with a disk at `/data` and set `DATA_DIR=/data`.
* **Updates.** Render may not redeploy on every push. Use **Manual Deploy → Deploy latest commit** if needed.

**Deploy your own copy** (optional, for reviewers):
[![Deploy to Render](https://render.com/images/deploy-to-render-button.svg)](https://render.com/deploy?repo=https://github.com/priyanshu152004-artist/rdhip-document-assistant)
Sign in to Render, paste a Groq key when asked for `LLM_API_KEY` (or leave it empty for extractive answers),
and click **Deploy Blueprint**. The first build takes 5–10 minutes.

Any other Docker host works the same way. The container listens on `$PORT` (default 8000) and needs no other setup.

## 2. LLM: which model, and how to plug in a key

The app calls **any OpenAI-compatible chat endpoint**, so the panel can use its own key with no code change. Set
three variables in `.env`:

| Provider | `LLM_BASE_URL` | `LLM_MODEL` (example) |
|---|---|---|
| **Groq (used for the deployed demo)** | `https://api.groq.com/openai/v1` | `openai/gpt-oss-120b` (also set `LLM_REASONING_EFFORT=low`) |
| Google Gemini (free tier) | `https://generativelanguage.googleapis.com/v1beta/openai` | `gemini-flash-latest` |
| OpenAI | `https://api.openai.com/v1` | `gpt-4o-mini` |
| Local Ollama | `http://ollama:11434/v1` | `llama3.1:8b` (run `docker compose --profile ollama up`) |

Put the key in `LLM_API_KEY` and restart with `docker compose up`.

* **Reasoning models** such as `openai/gpt-oss-120b`: set `LLM_REASONING_EFFORT=low` for fast answers.
  `LLM_MAX_TOKENS` (default 2000) leaves room for the model's reasoning before the answer.
* On Groq, `llama-3.3-70b-versatile` is listed as "contact sales" and returns 404 for standard keys, which is why
  the demo uses `openai/gpt-oss-120b`.

* **Embeddings** run locally with no key: `BAAI/bge-small-en-v1.5` through `fastembed`. The model is baked into the
  Docker image. You can switch to any `/embeddings` API with `EMBEDDER=openai`.
* **No key at all?** The app still works. It gives **extractive answers**, which quote the best matching sentences
  with the same citation, amendment, table, conflict and not-found handling. The header shows
  "No LLM key: extractive answers". A hosted endpoint with no key counts as no LLM, so a missing key never shows an
  error on every answer; a local Ollama URL needs no key. If the LLM fails mid-answer (bad key, quota, network), the
  app falls back to an extractive answer and says so.
* `PRICE_IN_PER_1M` and `PRICE_OUT_PER_1M` set the cost shown on the admin "time and cost per answer" screen.

## 3. What the panel will test, and where to see it

| Panel check | What happens |
|---|---|
| Answered only by a circular that amends a spec clause | The circular is pulled in with the clause. The answer states the amended rule and cites **both** the clause and the circular. An amber "Latest rule applied" card shows old → new wording and the effective date. Try *"What is the compaction requirement for WMM?"* |
| Answered only by minutes restricted to another package | As `eng.pkg1`, ask *"Is fly ash permitted in the embankment between Km 22+000 and Km 25+500?"*. The PKG-2 minutes are filtered **inside the search**, so the bot cannot see them. The PDF and passage URLs return 404 for that user. Log in as `eng.pkg2` and the same question is answered from those minutes. |
| No answer in the documents | *"What is the warranty period for street lights?"* gives **"Not found in the documents"** plus the closest passages. |
| Answered from a scanned page | *"Which quarry is approved for PKG-3 aggregate and what is its Los Angeles abrasion value?"* is answered from an image-only PDF via OCR, with a highlight on the scanned page. |
| Answered from a table | *"How often should field density be tested on WMM?"* uses the exact row and column of Table 6.1 and shows that row. |
| Replace a document, then ask about the changed text | Admin → Documents → upload `seed/corrections/minutes_mom-03_corrected.pdf` with code `MOM-03`, package `PKG-2`, and tick **"corrected version"**. When it shows *ready*, ask as `eng.pkg2`: *"How much land is yet to be handed over between Km 31+200 and Km 33?"*. The answer is 2.3 km, not the old 1.8 km. |

## 4. Architecture

![Architecture](docs/architecture.png)

![Amended rule answer with citations](docs/screenshots/02_amended_rule_and_followup.png)

```mermaid
flowchart LR
  UI[Web UI<br/>vanilla JS + PDF.js] -- JWT, SSE stream --> API[Starlette API]
  API --> Q[(SQLite<br/>documents · chunks · FTS5 · vectors · chats · feedback)]
  Admin[Admin upload] --> API --> Queue[documents.status = queued]
  Queue --> W[Indexer thread] --> X[pdfplumber text + boxes<br/>Tesseract OCR for image pages<br/>tables kept whole] --> C[Clause-aware chunker] --> E[Embedder] --> Q
  API --> R[Retrieval]
  R -- "WHERE current AND ready AND package allowed AND effective ≤ as-on" --> Q
  R --> H[BM25 + vector, fused]
  H --> K[Clause pin · amendments · table row · conflicts · coverage]
  K --> L[LLM, any OpenAI-compatible<br/>or extractive fallback]
  L --> V[Citation + number checks<br/>latest-rule and conflict notes]
  V --> API
```

**Request flow for one question**

1. **Follow-up rewrite.** *"and for DBM?"* becomes a standalone question using the conversation. With an LLM it
   rewrites the question; without one, a rule swaps the layer name. This step also translates Hindi questions when
   an LLM is set (stretch goal).
2. **Scope.** One SQL condition limits everything that follows: current version, indexed, the user's packages or
   `ALL`, and `effective_date ≤ as-on date`.
3. **Hybrid search.** SQLite FTS5 (BM25 with Porter stemming, clause numbers matched as phrases) and cosine
   similarity, both computed only over in-scope rows. The two rankings are merged with reciprocal-rank fusion.
   Project abbreviations (WMM, GSB, DBM, MDD, IPC…) are expanded on both the document and the query side.
4. **Rules.** The code pins a named clause first, pulls in amending circulars (or the clause a circular amends),
   picks the table row and column, detects same-rank conflicts, and scores how well the passages cover the question.
5. **Generate.** Passages go to the model as `[S1]…[Sn]`, with notes such as `AMENDED by [S5]…`,
   `MATCHED ROW…` and `CONFLICT…`. The answer streams to the browser token by token over server-sent events.
6. **Verify.** Citation variants that some models write (`【S1】`, `[ S1 ]`, `[S1†…]`, `(S1)`, `[S1-S3]`) are
   normalised to `[S1]` first. The server then removes citations of passages that were not retrieved. It drops sentences whose
   **numbers do not appear in the passages they cite**. It appends a note, written by the server, if the model
   skipped an amendment or a conflict. An answer with no valid citation becomes "not found". Each citation maps
   back to the stored chunk, page and highlight boxes. Nothing is parsed from the model's text.

**Why this stack.** Python is the best ecosystem for PDF, OCR and embeddings. Starlette with Uvicorn is a small
async server with native streaming, which is FastAPI without the extras. **SQLite** holds documents, the FTS5
keyword index and the vectors in one file. With ~600 pages (a few thousand chunks), brute-force cosine over the
already-filtered rows takes milliseconds. One store also means the **access filter is one SQL clause shared by every
search path**, so no second index can leak. At 100× the size, the same design moves to PostgreSQL + pgvector with
the same WHERE clause. The front end is plain JS with PDF.js: no build step, and it starts with one command.

## 5. Data model

| Table | Key columns | Notes |
|---|---|---|
| `users`, `user_packages` | role (`admin` / `engineer` / `head_office`), packages | Passwords hashed with PBKDF2-SHA256 (200k iterations) |
| `documents` | `code` (family, e.g. `SPEC`), `version`, `doc_type`, `issue_date`, `effective_date`, `package` (`ALL` or `PKG-n`), `amends_code`, `amends_clause`, `status` (`queued/processing/ready/failed/superseded`), `status_reason`, `is_current` | One row per uploaded version; a correction is version n+1 of the same code |
| `pages` | `doc_id`, `page_no`, `width`, `height`, `ocr`, `text` | |
| `chunks` | `doc_id`, `page_no`, `page_end`, `kind` (`text`/`table`), `clause_no`, `heading`, `text`, `table_json`, `boxes_json`, `embedding` | Boxes are PDF-point rectangles used for the highlight |
| `chunks_fts` | FTS5 over `text`, `heading`, `clause_no` | rowid = chunk id |
| `conversations`, `messages` | `standalone_query`, `as_on`, `payload_json` (citations, amendments…), `latency_ms`, tokens, `cost_usd`, `model` | |
| `feedback` | `message_id`, `user_id`, `rating` (±1), `comment` | One per user per answer |
| `audit_log` | `user_id`, `action`, `detail` | Uploads, re-indexing, user creation |

## 6. How each requirement is met

1. **Upload and indexing.** An admin form records type, issue date, effective date, package (or ALL) and, for
   circulars, the amended document and clause (validated). Indexing runs on a background thread. The queue is the
   `documents` table, so it survives restarts. Each document shows queued, processing, ready, or failed with a
   reason. Pages with no text layer are OCRed with Tesseract (word boxes kept). Tables are found by pdfplumber and
   stored as one chunk each; a table that continues on the next page with the same header is merged.
2. **Replace a document.** A corrected upload is indexed while the old version keeps answering. Then **one
   transaction** deletes every old chunk (rows, keyword index, vectors) and makes the new version current. If
   indexing fails, the old version stays current. Searches only read `is_current = 1`.
3. **Cited answers.** Citations are labels of retrieved passages only, mapped by the server to document and page.
   Clicking one opens the PDF in a side panel at that page with the passage highlighted. Highlights come from
   stored boxes and also work on OCR pages.
4. **No guessing.** If retrieval coverage is low (IDF-weighted share of question terms in the best passage), the
   model is not even called. The model can also return `NOT_FOUND`. Either way the user sees "not found" and the
   closest passages. Invented numbers are removed even when they carry a real citation.
5. **Latest rule wins.** Covered above. If several circulars amend one clause, they are applied in
   effective-date order and the latest wins; the as-on date can select an earlier one.
6. **Access control at retrieval.** The scope condition sits inside the FTS query, the vector scan, the clause
   lookup and the amendment lookups. The PDF and passage endpoints check the package again and return 404 rather
   than 403, so they don't confirm that a document exists. Tests call the low-level search functions directly and
   check that the model's prompt never contains restricted text.
7. **Chat.** Streaming over SSE; follow-ups use the conversation; thumbs up or down with a comment; the admin
   sees all feedback with the question and answer. Greetings, thanks and "what can you do?" get a short welcome
   with clickable example questions instead of "not found", without calling the model. A greeting in front of a
   real question ("hi, what is…") is stripped before search. Users can delete their own chats (🗑 next to a chat,
   then confirm); the chat's messages and feedback are deleted with it, and nobody else can delete it.
8. **Evaluation.** See section 8.
9. **Tests.** See section 7.

**Stretch goals done:** hybrid keyword + vector search, with exact clause matching. Hindi questions are translated
for retrieval and answered in Hindi when an LLM is set. An admin screen shows time and cost per answer.

## Variants (A, B, C, D): all implemented

| Variant | How |
|---|---|
| **A. Clause word for word** | Clause numbers in the question (`13.3`, `Sub-Clause 14.7`; quantities such as "4.5 per cent" are ignored) are looked up by number in the chunk index and **pinned first**, even if BM25 and vectors miss them. The UI shows the stored clause text verbatim. If two documents use the same number, the one named in the question wins. |
| **B. Table row and column** | Each table row is scored against the question. A row for a different layer than the one asked about is excluded. The asked-for column (frequency, acceptance, tolerance, rate…) is detected. The model gets a `MATCHED ROW` note, and the answer shows that row with the column highlighted. |
| **C. "As on" date** | A date picker in the composer. Retrieval then uses only documents whose effective date is on or before that date, and only circulars in force then. |
| **D. Same-rank disagreement** | Passages from different documents of the same rank (e.g. two sets of minutes), neither amending the other, that give different figures for the same thing on the asked topic (e.g. "4 traffic marshals" vs "6 traffic marshals") are flagged. The prompt says not to choose. If the answer doesn't cite both, the server adds a note, and the UI shows both with their dates. |

## 7. Tests

```bash
docker compose run --rm app pytest -q        # or simply: pytest -q
```

There are 65 tests, and they run in about 10 seconds against the real sample PDFs (OCR included):

* `test_chunking.py`: clause boundaries; title lines become headings; a table stays one chunk with all 12 rows; a
  table spanning pages is merged; running headers and page numbers are removed; the OCR page has text and boxes.
* `test_access.py`: restricted minutes are absent from both low-level search paths for another package; the
  model's prompt never contains them; clause and amendment side-lookups respect scope; passage access returns
  nothing for other packages.
* `test_amendment.py`: the circular is pulled in with old and new text; a circular retrieved first pulls in its
  clause; the answer cites both; a server note is added if the model ignores the circular; no amendment before
  its effective date; with two circulars on one clause, the latest wins.
* `test_replace_and_answers.py`: replacing a document removes the old text from every index; a failed
  replacement keeps the old version; invalid or invented citations are removed; citation variants are accepted;
  invented numbers are dropped; not-found handling; follow-ups; streaming; LLM failure fallback; the scanned-page
  answer; greetings; Hindi questions.
* `test_config.py`: a hosted LLM without a key is treated as no LLM; local Ollama needs no key.
* `test_variants.py`: A, B, C and D, including "clause found even when the rankers miss it".
* `test_api.py`: real server over HTTP: 401 and forged tokens; another package's file and passage give 404; the
  chat stream never contains restricted text; feedback reaches the admin; follow-ups work; users can't read or
  rate or delete each other's chats; deleting a chat removes its messages and feedback; admin-only endpoints; upload validation; the full replace flow.

**Panel scenario in one command.** With the app running, `python scripts/panel_scenario.py` runs every check
from the panel's scenario (amended clause, restricted minutes, no answer, scanned page, table, replace) and prints
PASS or FAIL for each. Against the sample data it prints 7/7 PASS.

GitHub Actions: `.github/workflows/ci.yml` runs the tests and the evaluation and builds the Docker image on every
push. `.github/workflows/keepalive.yml` keeps the live demo awake.

## 8. Evaluation

`eval/questions.json` holds 35 questions: 32 with an expected document and page, 2 with no answer, and 1
restricted. They cover contract, specification, amended rules, tables, OCR pages, package minutes, conflicts and
plans. `python eval/run_eval.py` reports how often the expected page is in the top 5 retrieved passages and how
often the answer cites it. Results go to `eval/results.md`.

| Run | Top-5 hit | Answer cites expected page | Not-found correct | Restricted never cited |
|---|---|---|---|---|
| Sample corpus, hashing embedder, no LLM (extractive) | 32/32 (100%) | 32/32 (100%) | 2/2 | 1/1 |

These questions were written against the sample corpus by its author, so they test the mechanics, not
generalisation. Re-run the script with the panel's key and the Rodic document set for honest numbers.

## 9. Assumptions

* **Packages:** each document belongs to `ALL` or one package. Engineers see `ALL` plus their packages; head
  office and admin see everything.
* **Circulars** apply to all packages and amend one named clause of one document, identified by document code
  plus clause number. Amending clause `4.12` also covers `4.12.x`.
* **"In force"** means `effective_date ≤ today` (or the as-on date). Documents and circulars with a future
  effective date are not used until then.
* **Rank for variant D:** contract (1) > specification (2) > quality manual (3) > minutes and letters (4) >
  plans and registers (5). "Same rank" means the same number. When different ranks disagree, the prompt tells the
  model the higher rank prevails.
* **Corrected versions** replace the old text completely, also for as-on questions. A correction fixes an error;
  it is not a dated amendment.
* Citations are page-level. Text chunks never span pages; a table that runs over two pages cites both pages.
* The sample corpus is fictional and generated by `seed/generate_corpus.py`: 26 PDFs, 54 pages. Rodic's ~25 PDFs
  can be uploaded through the admin screen, or listed in `seed/manifest.json`.

## 10. Submission material

| File | What |
|---|---|
| `docs/RDHIP_Document_Assistant.pptx` | 12-slide presentation (rebuild with `node docs/build_deck.js`) |
| `docs/DEMO_SCRIPT.md` | Setup and minute-by-minute script for the 3–5 minute screen recording |
| `docs/screenshots/` | Every key screen, including all four variants, OCR, access control and admin |
| `docs/architecture.png` | Architecture diagram (source: `docs/architecture.mmd`) |
| `render.yaml` | Render deployment (see "Deployment: live on Render") |
| `eval/results.md` | Latest evaluation run |

## 11. Project layout

```
app/
  main.py          HTTP API, SSE chat, auth checks
  pdf_extract.py   text lines + boxes, tables, OCR fallback, header removal
  chunker.py       clause-aware chunking, tables kept whole
  indexer.py       background queue, atomic replace, seeding
  retrieval.py     scope filter, BM25 + vectors, clause pin, amendments, tables, conflicts, coverage
  answer.py        prompt, streaming, citation and number checks, extractive fallback
  llm.py           OpenAI-compatible streaming client
  embedder.py      fastembed / OpenAI-compatible / hashing
  static/          index.html, app.js, styles.css, PDF.js (vendored)
seed/              sample PDFs, manifest, corrected version, generator
eval/              questions.json, run_eval.py, results.md
tests/             pytest suite
scripts/           panel_scenario.py (end-to-end check), build_index.py (index baked into the image), search_cli.py
docs/              deck, demo script, screenshots, architecture diagram
.github/workflows/ ci.yml (tests, evaluation, Docker build), keepalive.yml (pings the live demo)
render.yaml        one-click Render deploy
Dockerfile, docker-compose.yml, Makefile, .env.example
```

## 12. Security notes

* JWT bearer tokens (HS256). Set `JWT_SECRET` and `DEV_MODE=0` for any real deployment.
* Package filtering happens in SQL before ranking, and again on the file and passage endpoints.
* Uploads must start with `%PDF`, are capped at 60 MB, and are stored under generated names.
* Users can read and rate only their own conversations.
* The model never sees restricted text. Its output is treated as untrusted: citations are re-mapped, unsupported
  numbers are removed, and HTML is escaped in the UI.
