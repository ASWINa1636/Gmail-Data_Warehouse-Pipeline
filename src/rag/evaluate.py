"""Evaluate retrieval Hit@5 and MRR against eval/questions.jsonl (vector vs hybrid RRF)."""
import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
from typing import Any

from src.rag.retrieve import search
from src.rag.settings import get_settings


def load_questions(path: Path) -> list[dict[str, Any]]:
    items: list[dict[str, Any]] = []
    with path.open("r", encoding="utf-8") as f:
        for line_no, raw in enumerate(f, start=1):
            line = raw.strip()
            if not line:
                continue
            obj = json.loads(line)
            expected = [int(eid) for eid in obj.get("expected_email_ids", [])]
            items.append({"line": line_no, "question": obj["question"], "expected": set(expected)})
    return items


def _run_mode(items: list[dict[str, Any]], top_k: int, hybrid: bool) -> dict[str, Any]:
    rows: list[dict[str, Any]] = []
    hits = 0
    rr_sum = 0.0

    for idx, item in enumerate(items, start=1):
        results = search(item["question"], top_k=top_k, hybrid=hybrid)
        retrieved_ids = [int(r["email_id"]) for r in results]

        rank_found: int | None = None
        for rank, eid in enumerate(retrieved_ids, start=1):
            if eid in item["expected"]:
                rank_found = rank
                break

        hit = 1 if rank_found is not None else 0
        rr = (1.0 / rank_found) if rank_found is not None else 0.0
        hits += hit
        rr_sum += rr

        top_subject = results[0]["subject"] if results else "(none)"
        rows.append({
            "idx": idx,
            "question": item["question"],
            "hit": hit,
            "rr": round(rr, 4),
            "rank": rank_found,
            "top_subject": top_subject,
        })

    n = len(items)
    return {
        "mode": "Vector + FTS (RRF)" if hybrid else "Vector-only",
        "total": n,
        "hits": hits,
        "hit_at_k": hits / n,
        "mrr": rr_sum / n,
        "rows": rows,
    }


def evaluate(questions_path: str = "eval/questions.jsonl", results_path: str = "eval/results.md", top_k: int = 5) -> dict[str, Any]:
    items = load_questions(Path(questions_path))
    if not items:
        raise ValueError(f"No evaluation questions found in {questions_path}")

    vec_res = _run_mode(items, top_k=top_k, hybrid=False)
    hyb_res = _run_mode(items, top_k=top_k, hybrid=True)

    print(f"\nEvaluated {len(items)} questions (top_k={top_k}, filters=off)")
    print("-" * 64)
    print(f"{'Mode':<22} | {'Hit@5':>12} | {'MRR':>8}")
    print("-" * 64)
    for res in (vec_res, hyb_res):
        hit_str = f"{res['hit_at_k']:.4f} ({res['hits']}/{res['total']})"
        print(f"{res['mode']:<22} | {hit_str:>12} | {res['mrr']:>8.4f}")
    print("-" * 64)

    print(f"\nPer-question breakdown ({hyb_res['mode']}):")
    print("-" * 96)
    print(f"{'#':>2} | {'Hit@5':>5} | {'RR':>6} | {'Rank':>4} | {'Question':<45} | Top Match")
    print("-" * 96)
    for r in hyb_res["rows"]:
        q_short = (r["question"][:42] + "...") if len(r["question"]) > 45 else r["question"]
        clean_subj = " ".join(r["top_subject"].split())
        t_short = (clean_subj[:25] + "...") if len(clean_subj) > 28 else clean_subj
        rank_str = str(r["rank"]) if r["rank"] is not None else "-"
        print(f"{r['idx']:>2} | {r['hit']:>5} | {r['rr']:>6.4f} | {rank_str:>4} | {q_short:<45} | {t_short}")
    print("-" * 96)

    cfg = get_settings()
    ts = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    lines = [
        "# Ask My Inbox — Retrieval Evaluation Results",
        "",
        f"- **Run at:** {ts}",
        f"- **Embedding model:** `{cfg.embed_model}`",
        f"- **Questions evaluated:** {len(items)}",
        f"- **Filters:** None (`top_k={top_k}`)",
        "",
        "## Vector-only vs Hybrid (Vector + PostgreSQL FTS RRF)",
        "",
        f"| Mode | Hit@{top_k} | MRR |",
        "|---|---:|---:|",
        f"| Vector-only | **{vec_res['hit_at_k']:.4f}** ({vec_res['hits']}/{vec_res['total']}) | **{vec_res['mrr']:.4f}** |",
        f"| Vector + FTS (RRF) | **{hyb_res['hit_at_k']:.4f}** ({hyb_res['hits']}/{hyb_res['total']}) | **{hyb_res['mrr']:.4f}** |",
        "",
        f"## Per-Question Results ({hyb_res['mode']})",
        "",
        f"| # | Question | Vector Hit@{top_k} | Hybrid Hit@{top_k} | Hybrid RR | Hybrid Rank | Top Retrieved Subject |",
        "|---:|---|---:|---:|---:|---:|---|",
    ]
    for vr, hr in zip(vec_res["rows"], hyb_res["rows"]):
        q_esc = " ".join(hr["question"].split()).replace("|", "\\|")
        s_esc = " ".join(hr["top_subject"].split()).replace("|", "\\|")
        rank_str = str(hr["rank"]) if hr["rank"] is not None else "-"
        lines.append(f"| {hr['idx']} | {q_esc} | {vr['hit']} | {hr['hit']} | {hr['rr']:.4f} | {rank_str} | {s_esc} |")

    out_path = Path(results_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text("\n".join(lines) + "\n", encoding="utf-8")

    return {"vector": vec_res, "hybrid": hyb_res, "results_path": str(out_path)}


def main():
    parser = argparse.ArgumentParser(description="Evaluate RAG retrieval on eval/questions.jsonl")
    parser.add_argument("--questions", default="eval/questions.jsonl")
    parser.add_argument("--out", default="eval/results.md")
    parser.add_argument("--top-k", type=int, default=5)
    args = parser.parse_args()
    evaluate(questions_path=args.questions, results_path=args.out, top_k=args.top_k)


if __name__ == "__main__":
    main()
