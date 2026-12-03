"""Hybrid retrieval (pgvector cosine similarity + PostgreSQL full-text RRF) with metadata filters."""
from datetime import date, datetime
import re
from typing import Any

from src.rag.chunk_embed import encode_texts, get_connection, vector_to_pg_literal

STOPWORDS = {
    "a", "an", "and", "are", "about", "at", "be", "by", "can", "did", "do", "does",
    "email", "emails", "for", "from", "get", "give", "has", "have", "how", "i", "in",
    "into", "is", "it", "last", "me", "mention", "mentions", "my", "notice", "notifies",
    "notify", "of", "on", "or", "please", "regarding", "say", "says", "show", "students",
    "summarize", "summarise", "tell", "that", "the", "their", "them", "there", "these",
    "this", "to", "was", "were", "what", "when", "where", "which", "who", "will", "with",
    "announces", "announce", "covers", "reminds", "asks", "confirms",
}


def _format_sender(sender_name: str | None, sender_email: str | None, sender_domain: str | None) -> str:
    if sender_name and sender_email:
        return f"{sender_name} <{sender_email}>"
    return sender_name or sender_email or sender_domain or "Unknown"


def _build_or_tsquery(query: str) -> str:
    """Build a safe PostgreSQL OR tsquery string from meaningful keywords."""
    tokens = re.findall(r"[a-zA-Z0-9]+", query.lower())
    keywords = [t for t in tokens if t not in STOPWORDS and (len(t) > 1 or t.isdigit())]
    if not keywords:
        keywords = [t for t in tokens if len(t) > 1]
    # Deduplicate preserving order, cap at 12 terms
    unique = list(dict.fromkeys(keywords))[:12]
    return " | ".join(unique)


def _build_filters(
    category: str | None,
    date_from: str | date | datetime | None,
    date_to: str | date | datetime | None,
    sender_domain: str | None,
) -> tuple[list[str], list[Any]]:
    where_clauses: list[str] = []
    filter_params: list[Any] = []

    if category and category.strip() and category.strip().lower() != "all":
        where_clauses.append("category = %s")
        filter_params.append(category.strip())

    if date_from:
        where_clauses.append("sent_at >= %s::date")
        filter_params.append(str(date_from)[:10])

    if date_to:
        # Include the full end date regardless of timestamp time-of-day
        where_clauses.append("sent_at < (%s::date + INTERVAL '1 day')")
        filter_params.append(str(date_to)[:10])

    if sender_domain and sender_domain.strip():
        where_clauses.append("sender_domain = %s")
        filter_params.append(sender_domain.strip().lower())

    return where_clauses, filter_params


def _row_to_item(row: tuple) -> dict[str, Any]:
    chunk_text, email_id, subject, s_name, s_email, s_domain, sent_at, cat, score = row[:9]
    return {
        "chunk_text": chunk_text,
        "email_id": int(email_id),
        "subject": subject or "(no subject)",
        "sender": _format_sender(s_name, s_email, s_domain),
        "sent_at": sent_at.isoformat() if hasattr(sent_at, "isoformat") else (str(sent_at) if sent_at else None),
        "category": cat or "other",
        "score": round(float(score), 4),
    }


def _cap_per_email(items: list[dict[str, Any]], top_k: int, max_per_email: int = 2) -> list[dict[str, Any]]:
    results: list[dict[str, Any]] = []
    per_email_counts: dict[int, int] = {}
    for item in items:
        eid = item["email_id"]
        count = per_email_counts.get(eid, 0)
        if count >= max_per_email:
            continue
        per_email_counts[eid] = count + 1
        results.append(item)
        if len(results) >= top_k:
            break
    return results


def rrf_merge(
    vector_rows: list[tuple],
    fts_rows: list[tuple],
    k: int = 60,
) -> list[dict[str, Any]]:
    """Merge vector and FTS candidate rows using Reciprocal Rank Fusion."""
    fused: dict[tuple[int, str], dict[str, Any]] = {}

    for rank, row in enumerate(vector_rows, start=1):
        item = _row_to_item(row)
        key = (item["email_id"], item["chunk_text"])
        entry = fused.setdefault(key, {"item": item, "rrf": 0.0})
        entry["rrf"] += 1.0 / (k + rank)

    for rank, row in enumerate(fts_rows, start=1):
        item = _row_to_item(row)
        key = (item["email_id"], item["chunk_text"])
        entry = fused.setdefault(key, {"item": item, "rrf": 0.0})
        entry["rrf"] += 1.0 / (k + rank)

    ranked = sorted(
        fused.values(),
        key=lambda e: (e["rrf"], e["item"]["score"]),
        reverse=True,
    )
    return [e["item"] for e in ranked]


def search(
    query: str,
    top_k: int = 5,
    category: str | None = None,
    date_from: str | date | datetime | None = None,
    date_to: str | date | datetime | None = None,
    sender_domain: str | None = None,
    hybrid: bool = False,
) -> list[dict[str, Any]]:
    """
    Search email chunks with optional metadata filters.

    Combines pgvector cosine similarity and PostgreSQL full-text search via
    Reciprocal Rank Fusion when hybrid=True, capping at 2 chunks per email_id.
    """
    cleaned_query = (query or "").strip()
    if not cleaned_query:
        return []

    top_k = max(1, min(int(top_k), 20))
    candidate_limit = top_k * 4 if hybrid else top_k * 3

    query_vec = encode_texts([cleaned_query])[0]
    vec_literal = vector_to_pg_literal(query_vec)

    where_clauses, filter_params = _build_filters(category, date_from, date_to, sender_domain)
    where_sql = f"WHERE {' AND '.join(where_clauses)}" if where_clauses else ""

    vec_sql = f"""
        SELECT
            chunk_text,
            email_id,
            subject,
            sender_name,
            sender_email,
            sender_domain,
            sent_at,
            category,
            1.0 - (embedding <=> %s::vector) AS score
        FROM rag.email_chunks
        {where_sql}
        ORDER BY embedding <=> %s::vector ASC
        LIMIT %s;
    """
    vec_params = [vec_literal, *filter_params, vec_literal, candidate_limit]

    ts_or = _build_or_tsquery(cleaned_query) if hybrid else ""
    fts_rows: list[tuple] = []

    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(vec_sql, vec_params)
            vec_rows = cur.fetchall()

            if hybrid and ts_or:
                fts_where = [*where_clauses, "to_tsvector('english', chunk_text) @@ to_tsquery('english', %s)"]
                fts_where_sql = f"WHERE {' AND '.join(fts_where)}"
                fts_sql = f"""
                    SELECT
                        chunk_text,
                        email_id,
                        subject,
                        sender_name,
                        sender_email,
                        sender_domain,
                        sent_at,
                        category,
                        1.0 - (embedding <=> %s::vector) AS score
                    FROM rag.email_chunks
                    {fts_where_sql}
                    ORDER BY ts_rank_cd(to_tsvector('english', chunk_text), to_tsquery('english', %s)) DESC
                    LIMIT %s;
                """
                fts_params = [vec_literal, *filter_params, ts_or, ts_or, candidate_limit]
                cur.execute(fts_sql, fts_params)
                fts_rows = cur.fetchall()

    if not hybrid or not fts_rows:
        items = [_row_to_item(r) for r in vec_rows]
    else:
        items = rrf_merge(vec_rows, fts_rows)

    return _cap_per_email(items, top_k=top_k)
