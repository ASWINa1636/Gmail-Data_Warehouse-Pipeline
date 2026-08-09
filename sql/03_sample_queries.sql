-- ============================================================
-- Sample analytical queries against marts.* — useful for a
-- Power BI / Streamlit layer on top of this warehouse.
-- ============================================================

-- 1. Email volume by category
SELECT category, COUNT(*) AS emails, SUM(is_unread::int) AS unread
FROM marts.fct_emails
GROUP BY category
ORDER BY emails DESC;

-- 2. Top senders by volume
SELECT sender_name, sender_email, total_emails
FROM marts.dim_sender
ORDER BY total_emails DESC
LIMIT 15;

-- 3. Monthly email volume trend (all categories)
SELECT dd.year, dd.month_num, dd.month_name, COUNT(*) AS emails
FROM marts.fct_emails f
JOIN marts.dim_date dd ON f.date_id = dd.date_id
GROUP BY dd.year, dd.month_num, dd.month_name
ORDER BY dd.year, dd.month_num;

-- 4. Placement drive activity over time (job alerts specifically)
SELECT dd.year, dd.month_name, COUNT(*) AS job_alerts
FROM marts.fct_emails f
JOIN marts.dim_date dd ON f.date_id = dd.date_id
WHERE f.category = 'placement' AND f.subcategory = 'job_alert'
GROUP BY dd.year, dd.month_num, dd.month_name
ORDER BY dd.year, dd.month_num;

-- 5. Unread ratio by sender domain (inbox triage insight)
SELECT ds.sender_domain,
       COUNT(*) AS total,
       SUM(f.is_unread::int) AS unread,
       ROUND(100.0 * SUM(f.is_unread::int) / COUNT(*), 1) AS unread_pct
FROM marts.fct_emails f
JOIN marts.dim_sender ds ON f.sender_id = ds.sender_id
GROUP BY ds.sender_domain
HAVING COUNT(*) > 20
ORDER BY unread_pct DESC;

-- 6. Weekday vs weekend email traffic
SELECT dd.is_weekend, COUNT(*) AS emails
FROM marts.fct_emails f
JOIN marts.dim_date dd ON f.date_id = dd.date_id
GROUP BY dd.is_weekend;
