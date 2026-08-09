# Email Data Warehouse — ETL Pipeline

An end-to-end data engineering pipeline that ingests a raw email export
(4,887 emails from a college student inbox), cleans and classifies it,
and loads it into a layered PostgreSQL warehouse ready for BI.

Built to demonstrate real pipeline engineering — not just a notebook —
on genuinely messy, real-world data: inconsistent date formats,
HTML/zero-width-space noise, missing fields, mixed timezones.

> **Note on data privacy**: this repo ships with pipeline code only.
> The source inbox export (`data/*.xlsx`) is excluded via `.gitignore`
> and is never committed — it contains personal/institutional email
> data that shouldn't be public. To run this yourself, drop your own
> export at `data/gmail_emails.xlsx`.

---

## Architecture

```
Email export (.xlsx)
        │
        ▼
   [EXTRACT]  src/extract/extract_emails.py
        │       pandas read, zero business logic
        ▼
   raw.emails  (Postgres landing zone, near-verbatim)
        │
        ▼
  [TRANSFORM]  src/transform/clean.py
        │       - parse inconsistent date/timezone formats
        │       - split sender into name / email / domain
        │       - strip HTML & zero-width-space noise from bodies
        │       - normalize labels into arrays + boolean flags
        │       - rule-based categorization (placement / academic_ops /
        │         learning / promotional / personal / other)
        │       - dedupe on a stable synthetic email_id
        ▼
   staging.stg_emails  (cleaned, typed, one row per email)
        │
        ▼
   [BUILD MARTS]  sql/02_build_marts.sql
        │       star schema: dim_sender, dim_date, fct_emails
        ▼
   marts.*  (BI-ready star schema)
```

Orchestrated end-to-end as a **Prefect flow** (`flow.py`) with
task-level retries, logging, and a validation gate that fails the run
if staging or fact tables come out empty.

## Why a layered warehouse instead of one big table

- **raw** — exact landing zone. If a downstream bug is found, you can
  always rebuild staging/marts from here without re-extracting.
- **staging** — one clean, deduplicated, typed row per email. This is
  where all the data engineering work lives (parsing, cleaning,
  classification).
- **marts** — a small star schema (`dim_sender`, `dim_date`,
  `fct_emails`) that a BI tool (Power BI / Streamlit) queries directly
  without needing to know about any cleaning logic.

## Classification approach

Emails are tagged into `category` / `subcategory` using a rule engine
based on sender domain, subject keywords, and labels — e.g.
`haveloc.com` + "New Job" in subject → `placement / job_alert`;
`nptel.iitm.ac.in` → `learning / course_platform`; a `Promotions`
label → `promotional / marketing`. This mirrors how a real rules-based
classification stage works before a team ever reaches for an ML
model — cheap, explainable, and easy to extend.

## Sample output

Category breakdown after running the pipeline (4,886 rows post-dedup):

| category      | emails | unread |
|---------------|-------:|-------:|
| learning      |  1,349 |  1,116 |
| academic_ops  |  1,321 |    998 |
| placement     |  1,158 |    786 |
| promotional   |    704 |    575 |
| other         |    264 |    145 |
| personal      |     90 |     29 |

Top senders (`marts.dim_sender`):

| sender                  | total emails |
|--------------------------|-------------:|
| NPTEL course platform    |        1,045 |
| Placement portal alerts  |          669 |
| Retail promotions        |          547 |
| Department notices       |          414 |
| Career centre            |          316 |

**Insight found in the data**: monthly email volume roughly tripled
year-over-year during placement season (e.g. March: 12 → 218 → 379
across three consecutive years) — a clear signal of escalating
placement-prep activity as final year approaches.

## Setup & running

### 1. Install PostgreSQL
- **Windows**: download from [postgresql.org/download/windows](https://www.postgresql.org/download/windows/), run the installer, set a superuser password, keep the default port `5432`.
- **macOS**: `brew install postgresql@16 && brew services start postgresql@16`
- **Linux**: `sudo apt-get install postgresql postgresql-contrib`

### 2. Create the database
Open **SQL Shell (psql)** (Windows) or a terminal `psql` session, then run:
```sql
CREATE USER etl_user WITH PASSWORD 'etl_pass';
CREATE DATABASE email_warehouse OWNER etl_user;
```

### 3. Install Python dependencies
```bash
pip install -r requirements.txt
```

### 4. Add your data
Place your email export at `data/gmail_emails.xlsx` with columns:
`Date, From, To, CC, BCC, Subject, Labels, Attachments, Body, Message ID`

### 5. Run the pipeline
```bash
python flow.py
```
You should see log lines ending in `Pipeline complete. Row counts: {...}`.

### 6. Query the results
```sql
\c email_warehouse
SELECT category, COUNT(*) AS emails FROM marts.fct_emails GROUP BY category ORDER BY emails DESC;
```
More examples in `sql/03_sample_queries.sql`.

Environment variables (all optional, sensible defaults included):
`PG_HOST`, `PG_PORT`, `PG_DB`, `PG_USER`, `PG_PASSWORD`, `RAW_XLSX_PATH`.

## Project structure

```
email_pipeline/
├── data/                          # source export (gitignored)
├── sql/
│   ├── 01_schema.sql              # raw / staging / marts DDL
│   ├── 02_build_marts.sql         # staging -> star schema
│   └── 03_sample_queries.sql      # example BI queries
├── src/
│   ├── config.py                  # DB connection config
│   ├── extract/extract_emails.py
│   ├── transform/clean.py         # parsing + classification logic
│   └── load/load_postgres.py
├── flow.py                        # Prefect orchestration
├── requirements.txt
└── .gitignore
```

## Engineering notes

Two real bugs surfaced and fixed during development — worth knowing
if you extend this:

1. A regex escape (`\uad` → needed zero-padding to `\u00ad`) that
   crashed the transform step on certain zero-width characters.
2. A silent data-loss bug: `row.message_id_raw or fallback` returned
   `NaN` for every row because `NaN` is truthy in Python, collapsing
   4,886 unique emails into 1 after deduplication. Caught by the
   pipeline's row-count validation gate — a concrete example of why
   validation steps matter in production pipelines, not just happy-path
   testing.

## Possible extensions

- Swap `extract_from_excel` for a live Gmail API pull — nothing
  downstream needs to change since `raw.emails` is the contract.
- Add a `dbt` layer on top of `sql/02_build_marts.sql` for testing,
  lineage, and docs generation.
- Schedule the Prefect flow (`prefect deploy`) to run daily.
- Add a Streamlit or Power BI dashboard on top of `marts.*`.
