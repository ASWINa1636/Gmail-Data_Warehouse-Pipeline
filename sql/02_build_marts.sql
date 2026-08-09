-- ============================================================
-- Build marts.dim_sender, marts.dim_date, marts.fct_emails
-- from staging.stg_emails. Idempotent: truncates and rebuilds.
-- ============================================================

TRUNCATE TABLE marts.fct_emails;
TRUNCATE TABLE marts.dim_sender CASCADE;
TRUNCATE TABLE marts.dim_date CASCADE;

-- ---- dim_sender ----
INSERT INTO marts.dim_sender (sender_email, sender_name, sender_domain, is_srmist, total_emails)
SELECT
    COALESCE(sender_email, 'unknown'),
    MAX(sender_name),
    sender_domain,
    sender_domain LIKE '%srmist.edu.in%',
    COUNT(*)
FROM staging.stg_emails
GROUP BY sender_email, sender_domain;

-- ---- dim_date (spans the min/max sent_at in staging) ----
INSERT INTO marts.dim_date (date_id, full_date, day_name, month_name, month_num, year, week_of_year, is_weekend)
SELECT
    TO_CHAR(d, 'YYYYMMDD')::INT,
    d::DATE,
    TO_CHAR(d, 'Day'),
    TO_CHAR(d, 'Month'),
    EXTRACT(MONTH FROM d)::INT,
    EXTRACT(YEAR FROM d)::INT,
    EXTRACT(WEEK FROM d)::INT,
    EXTRACT(ISODOW FROM d) IN (6, 7)
FROM generate_series(
    (SELECT MIN(sent_at)::DATE FROM staging.stg_emails WHERE sent_at IS NOT NULL),
    (SELECT MAX(sent_at)::DATE FROM staging.stg_emails WHERE sent_at IS NOT NULL),
    INTERVAL '1 day'
) AS d;

-- ---- fct_emails ----
INSERT INTO marts.fct_emails (email_id, date_id, sender_id, category, subcategory,
                               is_unread, is_important, has_attachment, body_char_count, sent_at)
SELECT
    s.email_id,
    TO_CHAR(s.sent_at, 'YYYYMMDD')::INT,
    ds.sender_id,
    s.category,
    s.subcategory,
    s.is_unread,
    s.is_important,
    s.has_attachment,
    s.body_char_count,
    s.sent_at
FROM staging.stg_emails s
LEFT JOIN marts.dim_sender ds ON COALESCE(s.sender_email, 'unknown') = ds.sender_email
WHERE s.sent_at IS NOT NULL;
