"""Vector similarity retrieval over rag.email_chunks with metadata filtering."""
from datetime import date, datetime
from typing import Any

from src.rag.chunk_embed import encode_texts, get_connection, vector_to_pg_literal


def _format_sender(sender_name: str | None, sender_email: str | None, sender_domain: str | None) -> str:
    if sender_name and sender_email:
        return f"{sender_name} <{sender_email}>"
    return sender_name or sender_email or sender_domain or "Unknown"


def search(
    query: str,
    top_k: int = 5,
    category: str | None = None,
    date_from: str | date | datetime | None = None,
    date_to: str | date | datetime | None = None,
    sender_domain: str | None = None,
) -> list[dict[str, Any]]:
    """
    Search email chunks by cosine similarity with optional metadata filters.

    Fetches top_k * 3 candidates and caps at most 2 chunks per email_id
    so a single long email does not dominate the results.
    """
    cleaned_query = (query or "").strip()
    if not cleaned_query:
        return []

    top_k = max(1, min(int(top_k), 20))
    candidate_limit = top_k * 3

    query_vec = encode_texts([cleaned_query])[0]
    vec_literal = vector_to_pg_literal(query_vec)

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

    where_sql = f"WHERE {' AND '.join(where_clauses)}" if where_clauses else ""

    sql = f"""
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

    params = [vec_literal, *filter_params, vec_literal, candidate_limit]

    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(sql, params)
            rows = cur.fetchall()

    results: list[dict[str, Any]] = []
    per_email_counts: dict[int, int] = {}

    for row in rows:
        chunk_text, email_id, subject, s_name, s_email, s_domain, sent_at, cat, score = row
        count = per_email_counts.get(email_id, 0)
        if count >= 2:
            continue
        per_email_counts[email_id] = count + 1

        results.append({
            "chunk_text": chunk_text,
            "email_id": int(email_id),
            "subject": subject or "(no subject)",
            "sender": _format_sender(s_name, s_email, s_domain),
            "sent_at": sent_at.isoformat() if hasattr(sent_at, "isoformat") else (str(sent_at) if sent_at else None),
            "category": cat or "other",
            "score": round(float(score), 4),
        })
        if len(results) >= top_k:
            break

    return results
