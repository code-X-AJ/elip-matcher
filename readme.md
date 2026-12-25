Demo Video Link: https://drive.google.com/file/d/1EzX0x040AzF-mqPFzlpBGhuQUh2xvDcc/view?usp=drive_link

# Elip Matcher

**An LLM job matcher that reads each posting once, not on every search.**

Hard SQL filters, pgvector retrieval, and LLM reranking over precomputed *job cards*, with evidence cited by sentence number and resolved by code, so the model cannot invent a quote.

> Independent prototype inspired by Elip's public problem statement ("good matches have reasons"). Not affiliated with or endorsed by Elip. Built on public job-board data (Greenhouse and Lever APIs).

## Results at a glance

Measured on 10 hand-written profiles over a frozen candidate pool (15 jobs per profile), same model and same prompts apart from job representation.

| Per search | Traditional (`snippet700`) | Improved (`cards_full`) |
|---|---|---|
| **Total tokens** | 4,694 | **3,560 (−23.5%, 95% CI −25.5% to −21.2%)** |
| **Prompt tokens** | 2,765 | **1,811 (−34.5%)** |
| Top-5 agreement with the old system | 0.78 (old system vs. its own repeat run) | **0.78** |
| Valid evidence | 95% (retyped quotes) | **100%** (cited by sentence number) |
| Profiles with fewer tokens | n/a | **9 of 9** (range −16.9% to −27.6%) |

Cards cost 220,118 tokens to build once (115 cards) and repay that after about 200 searches. `cards_lean` cuts tokens by 31.6% at lower top-5 agreement (0.69). Details, methodology and caveats are in [Performance Benchmarks](#4-performance-benchmarks). Agreement with the old system is **not** a ranking-quality measure; ranking quality was not evaluated.

---

## 1. Project Overview

**Problem.** Job titles hide what people want and what they would never take. A keyword search returns roles that look right and get rejected. An LLM can judge fit well, but the straightforward design re-reads the same raw posting text on every search, and that cost grows with every user.

**Solution.** A pipeline that separates *what is cheap and deterministic* from *what needs a model*:

1. A scripted chat captures what the person wants, where, and what they would never take.
2. **Hard SQL filters** enforce location, never-take words and level exclusions before any model runs.
3. **pgvector** retrieves the 15 closest postings.
4. One **LLM call** ranks the 15 and explains the top 5.
5. Code **verifies the evidence** behind every explanation.

In the improved architecture each posting is read **once, offline**, into a compact *job card* of facts that each point to numbered sentences of the posting. Searches rerank on cards, and the model cites a sentence number that code resolves to the exact stored text.

**Key features**

- Never-take words, location (segment-aware, word-boundary safe) and level exclusions enforced in SQL, not left to the model.
- Two interchangeable ranking pipelines (`snippet`, `cards`) behind one API parameter, so they can be compared side by side.
- Evidence by sentence number: invented citations are structurally impossible.
- Visible fallback to embedding order when the LLM is unavailable; a request that cannot run returns `429` instead of queuing.
- Per-attempt LLM logging (prompt, completion and reasoning tokens), validated-output-only caching, and bounded retries.
- Reproducible experiment harness: frozen pools, uncached runs, a repeat-run noise floor, bootstrap intervals, and an accept rule fixed in advance.
- React chat UI with a results screen showing score, reason, evidence and apply link, plus a token counter.

---

## 2. Traditional vs. Improved Architecture

### Traditional: read raw text on every search

Each search cuts the top 15 postings down to 700-character snippets and sends them all to the model. The model retypes a quote as evidence and code checks that the quote appears in the snippet.

```mermaid
flowchart LR
  U["User search"] --> F["SQL hard filters<br/>location, never-words, levels"]
  F --> V["pgvector top 15<br/>cosine similarity"]
  V --> S["Cut each posting to a<br/>700-character snippet<br/>at search time"]
  S --> L["One LLM call<br/>reads 15 snippets"]
  L --> R["Ranking, scores,<br/>retyped quotes"]
  R --> C{"Quote found<br/>in snippet?"}
  C -->|yes| OK["Verified evidence"]
  C -->|no| NO["Flagged unverified"]
  OK --> T["Top 5 + 5 extras"]
  NO --> T
```

**Limitations measured or observed**

- **Cost scales with traffic.** About 2,765 prompt tokens of job text are re-sent on every search.
- **A snippet is a crude summary.** It is the first 700 characters of the responsibilities section (or of the posting), including boilerplate.
- **Evidence can be invented.** About 5% of retyped quotes failed the substring check in the experiment.
- **Hidden reasoning dominates the call.** About 1,650 of 4,694 tokens (35%) are reasoning tokens.

### Improved: read once offline, search over cards

```mermaid
flowchart LR
  subgraph OFF["Offline: once per posting"]
    P["Posting text"] --> G["Segment into<br/>numbered sentences"]
    G --> X["LLM extracts a card:<br/>facts + sentence numbers"]
    X --> VAL{"Code validates<br/>numbers in range"}
    VAL -->|ok| DB[("job_cards<br/>job_sentences")]
    VAL -->|invalid| RT["Retry once.<br/>Bad output is never cached"]
  end
  subgraph ON["Online: every search"]
    U["User search"] --> F["SQL hard filters"]
    F --> V["pgvector top 15"]
    V --> LD["Load 15 cards"]
    LD --> L["One LLM call<br/>reads cards"]
    L --> R["Ranking, scores,<br/>sentence numbers"]
    R --> E["Code resolves each number<br/>to the stored sentence"]
    E --> T["Top 5 + 5 extras"]
  end
  DB -.-> LD
```

**What changed**

| Concern | Traditional | Improved |
|---|---|---|
| Job text per search | 15 × 700-char snippets | 15 compact cards (about 46% of the characters) |
| When text is read by an LLM | Every search | Once, at build time |
| Evidence | Model retypes a quote; code checks it | Model cites a sentence number; code fetches the sentence |
| Unknown facts | Absent from snippet | Explicit `not_stated`; silence is never "no" |
| Cost shape | Grows with each search | One-time build, then lower per-search cost |

### Final design

Both pipelines are implemented and selectable per request (`/match?pipeline=snippet|cards`) or by `MATCH_PIPELINE`. The cards pipeline is the headline design. If any of the 15 candidates lacks a card, the request transparently falls back to snippets and reports `pipeline: "snippet"`. `CARDED_ONLY=1` restricts retrieval to carded jobs so both pipelines rank the same candidate set.

---

## 3. End-to-End Workflow

```mermaid
sequenceDiagram
  actor U as User
  participant UI as React chat
  participant API as FastAPI /match
  participant DB as Postgres + pgvector
  participant LLM as Groq gpt-oss-120b
  U->>UI: answers 3 prompts: wants, city, never-words
  UI->>API: POST /match with profile
  API->>API: validate profile, take the single-request lock
  API->>DB: SQL filters, then cosine top 15
  alt cards pipeline and all 15 have cards
    API->>DB: load cards and stored sentences
  else snippet pipeline or a card is missing
    API->>DB: load descriptions, cut to 700-char snippets
  end
  API->>LLM: one request: rank 15, cite evidence for top 5
  alt LLM responds
    LLM-->>API: ranking and top-5 scores, reasons, evidence
    API->>API: repair ranking, verify or resolve evidence
  else LLM error or throttled
    API->>API: fall back to embedding order
  end
  API-->>UI: top 5, 5 extras, mode, pipeline, tokens used
  UI-->>U: cards with score, reason, evidence and apply link
```

**Step by step**

1. **Intake.** A scripted chat (no LLM call) collects the wants sentence, a city and never-take words, and builds a validated `FormProfile`.
2. **Hard filters.** SQL drops jobs whose location has no matching segment, whose title or description contains a never-take word (whole-word, case-insensitive), or whose estimated level is excluded.
3. **Retrieval.** The wants sentence is embedded locally and pgvector returns the 15 nearest postings by cosine distance.
4. **Rerank.** One LLM request ranks all 15 and returns scores, one-sentence reasons and evidence for the top 5.
5. **Evidence.** Snippet pipeline: the quote must appear in the snippet. Cards pipeline: the cited number must be one shown on that job's card, and the stored sentence is returned.
6. **Response.** Top 5 with details, 5 further jobs from the model's order, `mode` (`llm`, `fallback`, `empty`), `pipeline`, and tokens used.

**API**

```http
POST /match?pipeline=cards        # pipeline optional: snippet | cards
{ "wants_text": "...", "location": "India", "never_terms": ["sales"], "exclude_levels": [] }
```

Returns `429` with `Retry-After` while another search is running.

---

## 4. Performance Benchmarks

### Methodology

- **Pools:** 10 profiles, 15 candidates each, frozen once (`pools_v1.json`) so every arm ranks identical jobs.
- **Reference:** `snippet700` (the traditional system), run **twice uncached** per profile. Its agreement with itself is the noise floor (**0.78** top-5 overlap).
- **Arms:** `snippet700`, `cards_full`, `cards_lean`. All calls bypass the cache and use `openai/gpt-oss-120b` on Groq. Cards were built with `openai/gpt-oss-20b` at low reasoning effort.
- **Metrics:** tokens from provider usage (summed over attempts), top-5 overlap and Kendall tau against the reference, bootstrap 95% intervals across profiles.
- **Accept rule, fixed before running:** keep an arm only if mean tokens fall **and** its top-5 overlap with the reference is within one job (0.20) of the reference's own repeat-run overlap.

### Results

| Arm | n | Tokens / search | Change vs. reference (95% CI) | Prompt | Completion | of which reasoning | Top-5 overlap | Kendall τ | Valid evidence | Accepted |
|---|---|---|---|---|---|---|---|---|---|---|
| `snippet700` (reference) | 10 | 4,694 | n/a | 2,765 | 1,929 | 1,651 | 0.78 (self) | 0.80 (self) | 95% | n/a |
| **`cards_full`** | 9 | **3,560** | **−23.5% (−25.5 to −21.2)** | **1,811** | 1,749 | 1,516 | **0.78** | 0.71 | **100%** | **yes** |
| `cards_lean` | 9 | 3,174 | −31.6% (−36.5 to −26.4) | 1,376 | 1,798 | 1,559 | 0.69 | 0.70 | 100% | yes |
| `snippet400` | not run | | | | | | | | | |
| `*@low` (low reasoning effort) | not run | | | | | | | | | |

**Best-performing approach: `cards_full`.** It cuts tokens per search by about a quarter while its top-5 agreement with the old system matches the old system's own repeat-run agreement. `cards_lean` saves more tokens but agrees less (0.69), so it is a trade-off, not a free win.

### Per-profile consistency (`cards_full`)

| Profile | Old | Cards | Change | Agrees with old top 5 | Old vs. old |
|---|---|---|---|---|---|
| technical product | 4,675 | 3,383 | −27.6% | 4/5 | 3/5 |
| SRE reliability | 4,890 | 3,573 | −26.9% | 4/5 | 4/5 |
| platform SRE | 4,958 | 3,701 | −25.3% | 2/5 | 3/5 |
| generalist tech | 4,220 | 3,181 | −24.6% | 3/5 | 3/5 |
| data engineering | 4,647 | 3,538 | −23.9% | 4/5 | 5/5 |
| applied ML | 4,812 | 3,666 | −23.8% | 5/5 | 5/5 |
| security engineer | 4,549 | 3,492 | −23.2% | 4/5 | 3/5 |
| forward deployed | 5,001 | 4,041 | −19.2% | 4/5 | 4/5 |
| full-stack general | 4,174 | 3,469 | −16.9% | 5/5 | 4/5 |

Tokens fell on **every** profile (median −23.9%). With 5 jobs per list, a one-job difference is within noise; per-profile agreement should not be ranked.

### Cost of building cards

- 115 cards built with `gpt-oss-20b`: **220,118 tokens** (about 1,900 per card).
- Saving per search: 1,098 tokens (`cards_full`), 1,485 (`cards_lean`).
- **Break-even: about 200 searches** (`cards_full`), about 150 (`cards_lean`), for the pooled jobs. Carding the whole corpus would cost proportionally more and push break-even out; the saving is a volume play, not a single-search win.
- Card quality: **0 of 30 hand-checked facts** (10 cards) were unsupported by the cited sentences.

### What was and was not measured

| Verified | Not measured |
|---|---|
| Tokens per search, prompt/completion/reasoning split | **Ranking quality.** Agreement with the old top 5 is consistency, not correctness |
| Top-5 agreement vs. a repeat-run noise floor | Latency (the logged column includes rate-limit waits, so it is excluded) |
| Evidence validity (quotes found / numbers valid) | `snippet400` and low-reasoning-effort arms (supported by the harness, not run) |
| Card build cost and break-even | Generalisation beyond 10 profiles, one model and about 115 carded jobs |

Raw artifacts live in `data/experiments/` (`pools_v1.json`, `runs.jsonl`, `report.md`, `cards_review.csv`).

---

## 5. Technical Stack

| Layer | Technology | Responsibility |
|---|---|---|
| API | **FastAPI**, Pydantic v2 | `/match` endpoint, input validation, single-request lock, CORS |
| Database | **PostgreSQL 16 + pgvector** | Postings, vectors, sentences, cards; SQL filters and vector ordering in one query |
| Embeddings | **BAAI/bge-small-en-v1.5** via sentence-transformers (384-dim, local, free) | Query and posting vectors; no API cost or rate limit |
| Vector index | **HNSW**, cosine ops | Fast nearest-neighbour search over posting vectors |
| LLM | **Groq** `openai/gpt-oss-120b` | Rerank 15 candidates, scores and reasons |
| LLM (offline) | **Groq** `openai/gpt-oss-20b`, low effort | Card extraction at build time |
| LLM layer | Custom `llm.py` | JSON mode, validated-output-only cache, bounded retries, `retry-after` handling, per-attempt token logging, provider switch |
| Frontend | **React + Vite + Tailwind** | Scripted chat intake, results with evidence and token line |
| Packaging | Docker Compose | Postgres with pgvector |
| Tests | pytest | Segmentation, card schema, evidence resolution, LLM retry/cache, metrics, API |

**Retrieval design.** One SQL statement applies the hard filters, then orders by `embedding <=> query` and returns the top 15. Location is matched per `;`-separated segment with word boundaries (so "india" cannot match "Indiana"); never-take words use whole-word regex on title and description.

---

## 6. Database Design

```mermaid
erDiagram
  jobs ||--o{ job_sentences : "segmented into"
  jobs ||--o| job_cards : "summarised by"
  jobs {
    int id PK
    text source_url UK
    text source
    text title
    text company
    text location
    text job_type
    text rough_level "title-based hint"
    text description
    text content_hash "change detection"
    vector embedding "384-dim, HNSW cosine"
    timestamptz updated_at
  }
  job_sentences {
    int job_id PK, FK
    int idx PK "1-based sentence number"
    text text
  }
  job_cards {
    int job_id PK, FK
    text text_hash "hash of segmented text"
    int prompt_version
    text model
    jsonb card "facts + sentence numbers"
    jsonb support "lexical support check"
    int build_total_tokens "build cost"
    timestamptz built_at
  }
```

- **`jobs`**: one row per posting. `content_hash` makes ingestion idempotent (a rerun embeds nothing unchanged). `rough_level` is a *hint* parsed from the title and used only when a person states a level exclusion.
- **`job_sentences`**: the numbered sentences evidence points to. Segments are capped at 280 characters and built from the newline-preserving source text.
- **`job_cards`**: one card per posting. A card is rebuilt when `text_hash` or `prompt_version` changes. Build token counts are stored so cost is auditable.
- **Card shape:** `role`, `level`, up to 4 `responsibilities`, up to 6 `skills`, and five work facts (`on_call`, `people_mgmt`, `travel`, `remote`, `customer_facing`) valued `yes`, `no` or `not_stated`. Every fact carries sentence numbers; a `yes` or `no` without evidence is stored as `not_stated`.

---

## 7. Engineering Decisions

| Decision | Alternative | Why / trade-off |
|---|---|---|
| **Never-takes as SQL filters** | Ask the LLM to avoid them | Deterministic and testable; the model can never return an excluded job. Cost: keyword matching over-filters common words and misses paraphrases |
| **Local embeddings (bge-small)** | Hosted embedding API | Free, no rate limit, reproducible. Cost: 512-token input limit, so long postings are only partly embedded |
| **Retrieve 15, rerank with one call** | Rerank everything, or rank by similarity only | Bounds cost and fits the free-tier token cap; the model adds judgment where embeddings only measure topic |
| **Job cards computed offline** | Re-read snippets each search | Moves reading from per-search to once; saves 34.5% of prompt tokens. Cost: build tokens and card-extraction errors that repeat in every search |
| **Evidence by sentence number** | Retyped quotes | Citations cannot be invented. Cost: it proves the sentence exists, not that the reason is right |
| **Segment from newline-preserving text** | Segment the flattened DB text | Bullets stay separate sentences instead of one giant block |
| **`not_stated` is distinct from `no`** | Boolean facts | Silence in a posting is not a guarantee; unsupported `yes`/`no` degrade to `not_stated` |
| **Cache only validated output** | Cache any parseable JSON | Prevents a bad model reply from replaying; retries wait out the rate window instead of failing |
| **Scripted chat intake** | LLM intake | Saves a call per user and keeps never-takes structured |
| **Visible fallback and a `429` guard** | Queue requests | Honest behaviour on a free-tier rate limit; the UI shows when AI ranking was unavailable |
| **Frozen pools, uncached runs, noise floor, pre-set accept rule** | Ad-hoc comparison | Prevents cherry-picking; separates real change from run-to-run variation |
| **Levels as a hint, not a filter** | Title-based hard filter | Regex title parsing is too crude to silently hide jobs |

---

## 8. Project Structure

```text
elip-matcher/
├── docker-compose.yml           # Postgres 16 + pgvector
├── backend/
│   ├── app/
│   │   ├── main.py              # FastAPI app, /match, /health
│   │   ├── matcher.py           # one request end to end, pipeline switch, fallback
│   │   ├── retrieval.py         # SQL filters + pgvector search
│   │   ├── rerank.py            # traditional snippet rerank + quote verification
│   │   ├── llm.py               # LLM gateway: cache, retries, throttle, token logging
│   │   ├── embeddings.py        # bge-small wrapper
│   │   ├── snippets.py, levels.py, schemas.py, config.py, db.py
│   │   ├── metrics.py           # token meter, overlap, Kendall tau, bootstrap CI
│   │   ├── experiment.py        # pools and run-log helpers
│   │   └── cards/               # improved architecture
│   │       ├── segment.py       # numbered sentences
│   │       ├── schema.py        # card model and validation
│   │       ├── extract.py       # LLM card extraction
│   │       ├── build.py, store.py, support.py
│   │       └── rerank.py        # rerank on cards, resolve evidence
│   ├── db/schema.sql, migrations/
│   ├── scripts/                 # collect, ingest, build_cards, compare_modes, report_experiment, ...
│   └── tests/
├── frontend/src/                # App.jsx, api.js, components/ (Chat, Results, JobCard, ...)
├── data/
│   ├── postings_v1.json         # frozen corpus
│   └── experiments/             # pools, runs, report, card review
└── evals/profiles.json          # hand-written test profiles
```

---

## 9. Setup and Execution

**Prerequisites:** Python 3.10+, Node.js (current LTS), Docker, a free [Groq](https://console.groq.com) API key.

```bash
git clone <your-repo-url> && cd elip-matcher

# 1. Database (host port 5433 -> container 5432)
docker compose up -d

# 2. Backend dependencies
python -m venv backend/.venv
source backend/.venv/bin/activate        # Windows: backend\.venv\Scripts\activate
pip install -r backend/requirements.txt
pip install pytest httpx                 # for tests
```

**Configure** `backend/.env` (never commit it):

```ini
DATABASE_URL=postgresql://app:app@localhost:5433/matcher
LLM_PROVIDER=groq
GROQ_API_KEY=your_key
GROQ_MODEL=openai/gpt-oss-120b
GROQ_RPM=1                  # free tier is token-limited; one call a minute is safe
MATCH_PIPELINE=snippet      # or: cards
# CARDED_ONLY=1             # search only jobs that have a card (see below)
# GROQ_REASONING_EFFORT=low # optional
```

**Database:** `schema.sql` loads on first start. If your volume already exists, apply the migrations:

```bash
docker compose exec -T db psql -U app -d matcher < backend/db/migrations/002_cards.sql
```

**Load data** (the frozen corpus is `data/postings_v1.json`; the first run downloads the embedding model, about 130 MB):

```bash
python backend/scripts/ingest.py
```

**Run**

```bash
cd backend && uvicorn app.main:app --reload          # API on :8000
cd frontend && npm install && npm run dev            # UI on :5173 (VITE_API_URL defaults to localhost:8000)
```

**Build cards** (needed for the cards pipeline; resumable, stops on repeated failures or daily limits):

```bash
python backend/scripts/freeze_pools.py               # freeze the experiment pools
python backend/scripts/build_cards.py --trial 10     # small trial first
python backend/scripts/check_cards.py --sample 10    # fill the verdict column, then:
python backend/scripts/check_cards.py --score
python backend/scripts/build_cards.py --all
```

Then run with `MATCH_PIPELINE=cards`. Until every job has a card, set `CARDED_ONLY=1` so each search retrieves only carded jobs; otherwise most searches fall back to snippets.

**Reproduce the benchmark**

```bash
python backend/scripts/compare_modes.py --dry-run    # shows remaining runs
python backend/scripts/compare_modes.py              # resumable, one call a minute
python backend/scripts/report_experiment.py          # writes data/experiments/report.md
python backend/scripts/per_profile.py                # per-profile table
python backend/scripts/size_report.py                # no-LLM estimate of prompt shrinkage
```

**Tests**

```bash
python -m pytest backend/tests -q
```

Database tests need the running Postgres with the card migration applied; retrieval tests need the embedding model and loaded corpus.

---

## Limitations and next steps

- **Ranking quality is unmeasured.** Results show cost and consistency with the old system, not which ranking is better.
- **Small sample.** 10 profiles, one model, about 115 carded jobs, and 30 hand-checked card facts (zero errors, which bounds the true error rate only loosely).
- **Corpus.** About 290 public postings, skewed toward large companies and senior roles; level tags are title-based estimates.
- **Never-take words** are keyword matches: common words can over-filter, and paraphrases slip through.
- **Hidden reasoning** is the largest remaining cost (about 1,500 tokens per search). Lowering reasoning effort is supported by the harness but was not tested.
- **Free-tier operation:** one search at a time, and one LLM call a minute by default.
