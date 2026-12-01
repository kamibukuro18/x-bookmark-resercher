"""Keyword, semantic, and hybrid search ranking."""

from database import search as keyword_search
from embeddings import semantic_search


def hybrid_search(query: str, limit: int = 20, mode: str = "hybrid"):
    if mode == "keyword":
        return keyword_search(query, limit)
    if mode == "ai":
        return semantic_search(query, limit)

    keyword_results = keyword_search(query, 100)
    semantic_results = semantic_search(query, 100)
    merged: dict[str, dict] = {}
    for rank, item in enumerate(keyword_results, start=1):
        item = dict(item)
        item["combined_score"] = 1 / (40 + rank) + (0.08 if item.get("exact_match") else 0)
        merged[item["tweet_id"]] = item
    for rank, item in enumerate(semantic_results, start=1):
        item = dict(item)
        contribution = 1 / (40 + rank)
        if item["tweet_id"] in merged:
            merged[item["tweet_id"]]["combined_score"] += contribution
            merged[item["tweet_id"]]["semantic_score"] = item["semantic_score"]
        else:
            item["combined_score"] = contribution
            merged[item["tweet_id"]] = item
    return sorted(merged.values(), key=lambda item: item["combined_score"], reverse=True)[:limit]
