# Gmail Data Warehouse — ETL Pipeline

An end-to-end data engineering pipeline that ingests a raw Gmail export
(4,887 emails), cleans and classifies it, and loads it into a layered
PostgreSQL warehouse ready for BI. Built to demonstrate real pipeline
engineering — not just a notebook — on genuinely messy, real-world
inbox data (inconsistent date formats, HTML/zero-width-space noise,
missing fields, mixed timezones).

## Architecture

```
Gmail Export (.xlsx)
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

Orchestrated end-to-end as a **Prefect flow** (`flow.py`) with task-level
retries, logging, and a validation gate that fails the run if staging
or fact tables come out empty.

## Why a layered warehouse instead of one big table

- **raw** — exact landing zone. If a downstream bug is found, you can
  always rebuild staging/marts from here without re-extracting.
- **staging** — one clean, deduplicated, typed row per email. This is
  where all the "data engineering" work lives (parsing, cleaning,
  classification).
- **marts** — a small star schema (`dim_sender`, `dim_date`,
  `fct_emails`) that a BI tool (Power BI / Streamlit) queries directly
  without needing to know about any cleaning logic.

## Classification approach

Emails are tagged into `category` / `subcategory` using a rule engine
based on sender domain, subject keywords, and Gmail labels — e.g.
`haveloc.com` + "New Job" in subject → `placement / job_alert`;
`nptel.iitm.ac.in` → `learning / course_platform`; `Category
Promotions` label → `promotional / marketing`. This mirrors how a
real rules-based classification stage works before a team ever
reaches for an ML model — cheap, explainable, and easy to extend.

Result on this dataset (4,886 rows after dedup):

| category      | emails |
|---------------|--------|
| learning      | 1,349  |
| academic_ops  | 1,321  |
| placement     | 1,158  |
| promotional   |   704  |
| other         |   264  |
| personal      |    90  |

## Setup & running

```bash
# 1. Install dependencies
pip install -r requirements.txt

# 2. Postgres — create user/db (adjust as needed)
sudo -u postgres psql -c "CREATE USER etl_user WITH PASSWORD 'etl_pass';"
sudo -u postgres psql -c "CREATE DATABASE email_warehouse OWNER etl_user;"

# 3. Put the source file at data/gmail_emails.xlsx

# 4. Run the full pipeline
python flow.py
```

Environment variables (all optional, sensible defaults included):
`PG_HOST`, `PG_PORT`, `PG_DB`, `PG_USER`, `PG_PASSWORD`, `RAW_XLSX_PATH`.

## Project structure

```
email_pipeline/
├── data/gmail_emails.xlsx        # source export
├── sql/
│   ├── 01_schema.sql             # raw / staging / marts DDL
│   ├── 02_build_marts.sql        # staging -> star schema
│   └── 03_sample_queries.sql     # example BI queries
├── src/
│   ├── config.py                 # DB connection config
│   ├── extract/extract_emails.py
│   ├── transform/clean.py        # parsing + classification logic
│   └── load/load_postgres.py
├── flow.py                       # Prefect orchestration
└── requirements.txt
```

## Example insight (from `sql/03_sample_queries.sql`)

Monthly email volume tracks placement-season intensity directly —
volume triples in Jan–Mar 2026 versus the same months in 2025,
consistent with active final-year placement drives.

## Possible extensions

- Swap `extract_from_excel` for a live Gmail API pull — nothing
  downstream needs to change since raw.emails is the contract.
- Add a `dbt` layer on top of the SQL in `sql/02_build_marts.sql` for
  testing, lineage, and docs generation.
- Schedule the Prefect flow (`prefect deploy`) to run daily.
- Add a Streamlit/Power BI dashboard on top of `marts.*`.#