"""FastAPI backend for Ask My Inbox."""
from datetime import date
import logging
from typing import Any

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field, field_validator, model_validator

from src.rag.answer import answer_question
from src.rag.chunk_embed import get_connection
from src.rag.llm import LLMError
from src.rag.retrieve import search
from src.rag.settings import get_settings

logger = logging.getLogger("api.main")

app = FastAPI(
    title="Ask My Inbox API",
    description="RAG backend over the PostgreSQL email warehouse.",
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


class ChatTurn(BaseModel):
    role: str = Field(..., pattern="^(user|assistant)$")
    text: str = Field(..., max_length=1000)


class QueryRequest(BaseModel):
    query: str = Field(..., min_length=1, max_length=500, description="User question or search query")
    top_k: int = Field(default=5, ge=1, le=10, description="Number of chunks to retrieve (1-10)")
    category: str | None = Field(default=None, max_length=64)
    date_from: date | None = Field(default=None)
    date_to: date | None = Field(default=None)
    sender_domain: str | None = Field(default=None, max_length=128)
    history: list[ChatTurn] = Field(default_factory=list, max_length=10)

    @field_validator("query")
    @classmethod
    def validate_query_non_blank(cls, v: str) -> str:
        stripped = v.strip()
        if not stripped:
            raise ValueError("Query must not be blank.")
        return stripped

    @model_validator(mode="after")
    def validate_date_order(self):
        if self.date_from and self.date_to and self.date_from > self.date_to:
            raise ValueError("date_from must be on or before date_to.")
        return self


@app.get("/health")
def health() -> dict[str, Any]:
    cfg = get_settings()
    model = cfg.ollama_model if cfg.llm_provider == "ollama" else cfg.anthropic_model
    try:
        with get_connection() as conn:
            with conn.cursor() as cur:
                cur.execute("SELECT COUNT(*) FROM rag.email_chunks;")
                chunk_count = int(cur.fetchone()[0])
        return {
            "status": "ok",
            "db": "ok",
            "chunk_count": chunk_count,
            "provider": cfg.llm_provider,
            "model": model,
        }
    except Exception as exc:
        logger.exception("Health check failed")
        raise HTTPException(
            status_code=503,
            detail=f"Database check failed: {exc}",
        ) from exc


@app.get("/stats")
def stats() -> dict[str, Any]:
    try:
        with get_connection() as conn:
            with conn.cursor() as cur:
                cur.execute("SELECT COUNT(*) FROM staging.stg_emails;")
                total_emails = int(cur.fetchone()[0])

                cur.execute("SELECT COUNT(*), COUNT(DISTINCT email_id) FROM rag.email_chunks;")
                total_chunks, embedded_emails = [int(x) for x in cur.fetchone()]

                cur.execute(
                    """
                    SELECT COALESCE(category, 'other') AS category, COUNT(*) AS cnt
                    FROM staging.stg_emails
                    GROUP BY COALESCE(category, 'other')
                    ORDER BY cnt DESC, category ASC;
                    """
                )
                rows = cur.fetchall()
    except Exception as exc:
        logger.exception("Stats query failed")
        raise HTTPException(status_code=503, detail=f"Failed to query stats: {exc}") from exc

    category_counts = {cat: int(cnt) for cat, cnt in rows}
    categories = list(category_counts.keys())

    return {
        "total_emails": total_emails,
        "embedded_emails": embedded_emails,
        "total_chunks": total_chunks,
        "categories": categories,
        "category_counts": category_counts,
    }


@app.post("/search")
def search_emails(req: QueryRequest) -> dict[str, Any]:
    try:
        results = search(
            query=req.query,
            top_k=req.top_k,
            category=req.category,
            date_from=req.date_from.isoformat() if req.date_from else None,
            date_to=req.date_to.isoformat() if req.date_to else None,
            sender_domain=req.sender_domain,
        )
    except Exception as exc:
        logger.exception("Search failed")
        raise HTTPException(status_code=500, detail=f"Search failed: {exc}") from exc

    return {"query": req.query, "count": len(results), "results": results}


@app.post("/ask")
def ask_emails(req: QueryRequest) -> dict[str, Any]:
    try:
        return answer_question(
            query=req.query,
            top_k=req.top_k,
            category=req.category,
            date_from=req.date_from.isoformat() if req.date_from else None,
            date_to=req.date_to.isoformat() if req.date_to else None,
            sender_domain=req.sender_domain,
            history=[t.model_dump() for t in req.history],
        )
    except LLMError as exc:
        logger.warning("LLM error during /ask: %s", exc)
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    except Exception as exc:
        logger.exception("Ask failed")
        raise HTTPException(status_code=500, detail=f"Failed to answer question: {exc}") from exc
