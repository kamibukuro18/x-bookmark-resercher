"""OpenAI embedding generation and local cosine-similarity search."""

from __future__ import annotations

import math
from collections.abc import Callable
from dataclasses import dataclass

from openai import OpenAI

from config import EMBEDDING_MODEL, OPENAI_API_KEY
from database import embedded_bookmarks, embedding_candidates, save_embeddings


class AIConfigurationError(RuntimeError):
    pass


class AIIndexNotReadyError(RuntimeError):
    pass


@dataclass
class EmbeddingReport:
    processed: int
    total: int


def _client() -> OpenAI:
    if not OPENAI_API_KEY:
        raise AIConfigurationError("OPENAI_API_KEY が未設定です。.env にOpenAI APIキーを追加してください。")
    return OpenAI(api_key=OPENAI_API_KEY)


def bookmark_embedding_text(bookmark: dict) -> str:
    tags = bookmark.get("tags_json", "[]")
    return "\n".join(
        part for part in [
            bookmark.get("text", ""),
            bookmark.get("summary") or "",
            f"投稿者: {bookmark.get('author_name') or ''} @{bookmark.get('author_username') or ''}",
            f"タグ: {tags}",
        ] if part
    )


def build_embedding_index(progress: Callable[[int, int], None] | None = None, batch_size: int = 100) -> EmbeddingReport:
    pending = embedding_candidates()
    total = len(pending)
    if not total:
        return EmbeddingReport(processed=0, total=0)

    client = _client()
    processed = 0
    for start in range(0, total, batch_size):
        batch = pending[start : start + batch_size]
        response = client.embeddings.create(
            model=EMBEDDING_MODEL,
            input=[bookmark_embedding_text(item) for item in batch],
        )
        vectors = sorted(response.data, key=lambda item: item.index)
        save_embeddings([(item["tweet_id"], vector.embedding) for item, vector in zip(batch, vectors, strict=True)])
        processed += len(batch)
        if progress:
            progress(processed, total)
    return EmbeddingReport(processed=processed, total=total)


def _cosine_similarity(left: list[float], right: list[float]) -> float:
    numerator = sum(a * b for a, b in zip(left, right, strict=True))
    left_norm = math.sqrt(sum(value * value for value in left))
    right_norm = math.sqrt(sum(value * value for value in right))
    return numerator / (left_norm * right_norm) if left_norm and right_norm else 0.0


def semantic_search(query: str, limit: int = 100) -> list[dict]:
    client = _client()
    bookmarks = embedded_bookmarks()
    if not bookmarks:
        raise AIIndexNotReadyError("AI検索の準備がまだできていません。サイドバーの「AI検索を準備」を実行してください。")
    query_vector = client.embeddings.create(model=EMBEDDING_MODEL, input=query).data[0].embedding
    for bookmark in bookmarks:
        bookmark["semantic_score"] = _cosine_similarity(query_vector, bookmark.pop("embedding"))
    return sorted(bookmarks, key=lambda item: item["semantic_score"], reverse=True)[:limit]
