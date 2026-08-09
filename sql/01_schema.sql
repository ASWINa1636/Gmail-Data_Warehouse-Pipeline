-- ============================================================
-- Email Warehouse Schema
-- Layered design: raw -> staging -> marts
-- ============================================================

CREATE SCHEMA IF NOT EXISTS raw;
CREATE SCHEMA IF NOT EXISTS staging;
CREATE SCHEMA IF NOT EXISTS marts;

-- ------------------------------------------------------------
-- RAW LAYER: near-verbatim landing zone. No cleaning, no typing
-- beyond what's needed to load. This mirrors the source export
-- so the pipeline can always be re-run from here.
-- ------------------------------------------------------------
DROP TABLE IF EXISTS raw.emails CASCADE;
CREATE TABLE raw.emails (
    row_id          SERIAL PRIMARY KEY,
    date_raw        TEXT,
    from_raw        TEXT,
    to_raw          TEXT,
    cc_raw          TEXT,
    bcc_raw         TEXT,
    subject_raw     TEXT,
    labels_raw      TEXT,
    attachments_raw TEXT,
    body_raw        TEXT,
    message_id_raw  TEXT,
    ingested_at     TIMESTAMP DEFAULT NOW()
);

-- ------------------------------------------------------------
-- STAGING LAYER: cleaned, typed, deduplicated, one row per email.
-- Parses dates, splits sender into name/email/domain, strips
-- HTML/zero-width noise from bodies, normalizes labels into an
-- array, and applies rule-based categorization.
-- ------------------------------------------------------------
DROP TABLE IF EXISTS staging.stg_emails CASCADE;
CREATE TABLE staging.stg_emails (
    email_id        BIGINT PRIMARY KEY,          -- stable hash of message_id/row
    sent_at         TIMESTAMPTZ,
    sender_name     TEXT,
    sender_email    TEXT,
    sender_domain   TEXT,
    to_email        TEXT,
    subject         TEXT,
    labels          TEXT[],
    is_unread       BOOLEAN,
    is_important    BOOLEAN,
    has_attachment  BOOLEAN,
    body_clean      TEXT,
    body_char_count INTEGER,
    category        TEXT,                        -- placement / academic_ops / learning / promotional / personal / other
    subcategory     TEXT,                         -- finer tag e.g. job_alert, attendance, result
    message_id      TEXT,
    loaded_at       TIMESTAMP DEFAULT NOW()
);

CREATE INDEX idx_stg_emails_sent_at ON staging.stg_emails (sent_at);
CREATE INDEX idx_stg_emails_category ON staging.stg_emails (category);
CREATE INDEX idx_stg_emails_sender_domain ON staging.stg_emails (sender_domain);

-- ------------------------------------------------------------
-- MARTS LAYER: star-schema style, ready for BI / analytics
-- ------------------------------------------------------------
DROP TABLE IF EXISTS marts.dim_sender CASCADE;
CREATE TABLE marts.dim_sender (
    sender_id       SERIAL PRIMARY KEY,
    sender_email    TEXT UNIQUE,
    sender_name     TEXT,
    sender_domain   TEXT,
    is_srmist       BOOLEAN,
    total_emails    INTEGER
);

DROP TABLE IF EXISTS marts.dim_date CASCADE;
CREATE TABLE marts.dim_date (
    date_id         INTEGER PRIMARY KEY,   -- YYYYMMDD
    full_date       DATE,
    day_name        TEXT,
    month_name      TEXT,
    month_num       INTEGER,
    year            INTEGER,
    week_of_year    INTEGER,
    is_weekend      BOOLEAN
);

DROP TABLE IF EXISTS marts.fct_emails CASCADE;
CREATE TABLE marts.fct_emails (
    email_id        BIGINT PRIMARY KEY,
    date_id         INTEGER REFERENCES marts.dim_date(date_id),
    sender_id       INTEGER REFERENCES marts.dim_sender(sender_id),
    category        TEXT,
    subcategory     TEXT,
    is_unread       BOOLEAN,
    is_important    BOOLEAN,
    has_attachment  BOOLEAN,
    body_char_count INTEGER,
    sent_at         TIMESTAMPTZ
);

CREATE INDEX idx_fct_emails_date ON marts.fct_emails (date_id);
CREATE INDEX idx_fct_emails_sender ON marts.fct_emails (sender_id);
CREATE INDEX idx_fct_emails_category ON marts.fct_emails (category);
