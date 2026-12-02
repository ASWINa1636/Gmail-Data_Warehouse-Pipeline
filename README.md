# Ask My Inbox — Email Data Warehouse & RAG Pipeline

An end-to-end data engineering and local-first RAG system that ingests a raw Gmail export, cleans and classifies emails into a layered PostgreSQL warehouse (`raw -> staging -> marts`), embeds non-empty emails into `pgvector` (`rag.email_chunks`), and serves a FastAPI + React chat UI (**Ask My Inbox**) backed by a local Ollama LLM.

> **Privacy & security**:
> - Source exports (`data/*.xlsx`, `data/*.mbox`), `.env`, and vector/database dumps are excluded via `.gitignore` and never committed.
> - Default LLM inference uses **local Ollama** (`LLM_PROVIDER=ollama`) so no email text leaves your machine.
> - **Cloud LLM warning**: setting `LLM_PROVIDER=anthropic` sends retrieved email snippets to Anthropic's cloud API. Keep it off unless you explicitly opt in.
> - Email content is treated as untrusted data: prompts isolate email text inside `<email_data>` tags and the React UI renders plain text only (`dangerouslySetInnerHTML` is never used).

---

## Architecture

```
Email export (.xlsx)
        │
        ▼
   [EXTRACT]   src/extract/extract_emails.py
        │        pandas read, zero business logic
        ▼
   raw.emails  (PostgreSQL landing zone, near-verbatim)
        │
        ▼
  [TRANSFORM]  src/transform/clean.py
        │        - parse dates/timezones, split sender name/email/domain
        │        - strip zero-width-space noise from bodies
        │        - normalize labels & apply rule-based category tags
        │        - dedupe on stable synthetic email_id
        ▼
   staging.stg_emails  (cleaned, typed, one row per email)
        │
        ├──────────────────────────────┐
        ▼                              ▼
   [BUILD MARTS]                  [CHUNK + EMBED]  src/rag/chunk_embed.py
   sql/02_build_marts.sql              │            ~800 char chunks, 100 overlap
        │                              │            all-MiniLM-L6-v2 (384-dim, normalized)
        ▼                              ▼
   marts.* (star schema)          rag.email_chunks  (pgvector HNSW cosine index)
                                       │
                                       ▼
                                  [RETRIEVE + ANSWER]  src/rag/retrieve.py, answer.py, llm.py
                                       │                metadata filters + cosine top-k -> Ollama/Anthropic
                                       ▼
                                  [API + CHAT UI]  src/api/main.py (FastAPI) -> frontend/ (React)
```

Orchestrated end-to-end as a **Prefect flow** (`flow.py`) with task-level retries, incremental embedding (`embed_new_emails`), and a validation gate that checks staging, marts, and RAG chunk integrity.

---

## Setup & Running (Under 10 Steps)

### 1. Start PostgreSQL with `pgvector`
If your local PostgreSQL does not have the `pgvector` extension installed, start the included Docker service (default port `5433` to avoid colliding with a local Postgres on `5432`):
```bash
docker compose up -d
```
*(If using your own local PostgreSQL with `pgvector` on port `5432`, create user `etl_user` with password `etl_pass` and database `email_warehouse`.)*

### 2. Configure environment variables
Copy `.env.example` to `.env` and adjust `PG_PORT` if using Docker (`5433`) or local Postgres (`5432`):
```bash
cp .env.example .env
```

### 3. Install Python dependencies
```bash
pip install -r requirements.txt
```

### 4. Add your email export
Place your export at `data/gmail_emails.xlsx` with columns:
`Date, From, To, CC, BCC, Subject, Labels, Attachments, Body, Message ID`

### 5. Run the Prefect pipeline (ETL + incremental embeddings)
```bash
python flow.py
```
To rebuild all embeddings from scratch later:
```bash
python -m src.rag.chunk_embed --rebuild
```

### 6. Start Ollama (local LLM)
Make sure [Ollama](https://ollama.com) is running and pull the default model:
```bash
ollama pull llama3.2
```

### 7. Start the FastAPI backend
```bash
uvicorn src.api.main:app --reload
```
Interactive API docs are available at `http://localhost:8000/docs`.

### 8. Start the React chat frontend
```bash
cd frontend
npm install
npm run dev
```
Open `http://localhost:5173` in your browser to use **Ask My Inbox**.

### 9. Run retrieval evaluation & unit tests
```bash
pytest -v
python -m src.rag.evaluate
```
Evaluation metrics (**Hit@5** and **MRR**) are printed to the console and saved to `eval/results.md`.

---

## Warehouse Sample Output (4,886 Deduplicated Emails)

| category      | emails | unread |
|---------------|-------:|-------:|
| learning      |  1,349 |  1,116 |
| academic_ops  |  1,321 |    998 |
| placement     |  1,158 |    786 |
| promotional   |    704 |    575 |
| other         |    264 |    145 |
| personal      |     90 |     29 |

---

## Project Structure

```
email_data_engineering_pipeline/
├── data/                           # source export (gitignored)
├── eval/
│   └── questions.jsonl             # 26 evaluation questions mapped to real email_ids
├── frontend/                       # React + Vite chat UI
│   └── src/
│       ├── App.jsx
│       ├── api.js
│       ├── styles.css
│       └── components/
├── sql/
│   ├── 01_schema.sql               # raw / staging / marts DDL
│   ├── 02_build_marts.sql          # staging -> star schema
│   ├── 03_sample_queries.sql       # example BI queries
│   └── 04_rag_schema.sql           # pgvector extension + rag.email_chunks
├── src/
│   ├── config.py                   # warehouse DB config
│   ├── extract/extract_emails.py
│   ├── transform/clean.py          # parsing + rule-based classification
│   ├── load/load_postgres.py
│   ├── rag/
│   │   ├── settings.py             # RAG & LLM env configuration
│   │   ├── chunk_embed.py          # chunking + sentence-transformers embedding
│   │   ├── retrieve.py             # filtered pgvector cosine search
│   │   ├── llm.py                  # ollama / anthropic provider switch
│   │   ├── answer.py               # grounded prompt + source formatting
│   │   └── evaluate.py             # Hit@5 and MRR evaluator
│   └── api/main.py                 # FastAPI (/health, /stats, /search, /ask)
├── tests/
│   └── test_rag.py                 # chunking, filter, API, and prompt-injection tests
├── docker-compose.yml              # pgvector/pgvector:pg16 service
├── .env.example
├── flow.py                         # Prefect flow (ETL + marts + embed + validate)
└── requirements.txt
```

---

## Honest Limitations & Next Steps

- **Empty bodies in source export**: In the current 4,886-email dataset, 2,585 rows have empty `body_clean` (e.g., image-only or stripped emails) and are skipped by chunking; those emails can only be queried via SQL marts unless subject-only indexing is added.
- **Vector-only retrieval**: Exact acronyms or codes (like `TCS`, `NPTEL`, or specific course IDs) rely on dense embeddings (`all-MiniLM-L6-v2`). Adding PostgreSQL `tsvector` hybrid search + Reciprocal Rank Fusion is a straightforward next step if `eval/results.md` shows keyword misses.
- **No attachments**: PDF/DOCX email attachments are not parsed yet.
- **Single-turn chat**: Each `/ask` call retrieves independently from the current question without multi-turn conversation re-writing.
