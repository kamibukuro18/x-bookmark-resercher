"""SQLite storage and FTS5 search for X bookmarks."""

from __future__ import annotations

import json
import re
import sqlite3
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from config import DATABASE_PATH, ensure_data_dir


def now_utc() -> str:
    return datetime.now(UTC).isoformat()


def connect(db_path: Path | None = None) -> sqlite3.Connection:
    db_path = db_path or DATABASE_PATH
    ensure_data_dir()
    connection = sqlite3.connect(db_path)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")
    return connection


def initialize(db_path: Path | None = None) -> None:
    db_path = db_path or DATABASE_PATH
    with connect(db_path) as conn:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS bookmarks (
                tweet_id TEXT PRIMARY KEY,
                text TEXT NOT NULL DEFAULT '',
                post_url TEXT NOT NULL,
                author_name TEXT,
                author_username TEXT,
                author_id TEXT,
                language TEXT,
                created_at TEXT,
                bookmarked_at TEXT NOT NULL,
                fetched_at TEXT NOT NULL,
                quote_tweet_id TEXT,
                reply_to_tweet_id TEXT,
                external_urls_json TEXT NOT NULL DEFAULT '[]',
                media_json TEXT NOT NULL DEFAULT '[]',
                folder_ids_json TEXT NOT NULL DEFAULT '[]',
                summary TEXT,
                translated_text TEXT,
                article_title TEXT,
                article_text TEXT,
                article_json TEXT,
                tags_json TEXT NOT NULL DEFAULT '[]',
                embedding_json TEXT,
                raw_json TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT 'available',
                summary_generated INTEGER NOT NULL DEFAULT 0,
                tags_generated INTEGER NOT NULL DEFAULT 0,
                embedding_generated INTEGER NOT NULL DEFAULT 0,
                translation_generated INTEGER NOT NULL DEFAULT 0
            );

            CREATE INDEX IF NOT EXISTS idx_bookmarks_created_at
                ON bookmarks(created_at DESC);
            CREATE INDEX IF NOT EXISTS idx_bookmarks_author_username
                ON bookmarks(author_username);

            CREATE VIRTUAL TABLE IF NOT EXISTS bookmarks_fts USING fts5(
                text, author_name, author_username, summary, tags,
                content='bookmarks', content_rowid='rowid',
                tokenize='unicode61 remove_diacritics 2'
            );

            CREATE TRIGGER IF NOT EXISTS bookmarks_ai AFTER INSERT ON bookmarks BEGIN
                INSERT INTO bookmarks_fts(rowid, text, author_name, author_username, summary, tags)
                VALUES (new.rowid, new.text, new.author_name, new.author_username, new.summary, new.tags_json);
            END;
            CREATE TRIGGER IF NOT EXISTS bookmarks_ad AFTER DELETE ON bookmarks BEGIN
                INSERT INTO bookmarks_fts(bookmarks_fts, rowid, text, author_name, author_username, summary, tags)
                VALUES ('delete', old.rowid, old.text, old.author_name, old.author_username, old.summary, old.tags_json);
            END;
            CREATE TRIGGER IF NOT EXISTS bookmarks_au AFTER UPDATE ON bookmarks BEGIN
                INSERT INTO bookmarks_fts(bookmarks_fts, rowid, text, author_name, author_username, summary, tags)
                VALUES ('delete', old.rowid, old.text, old.author_name, old.author_username, old.summary, old.tags_json);
                INSERT INTO bookmarks_fts(rowid, text, author_name, author_username, summary, tags)
                VALUES (new.rowid, new.text, new.author_name, new.author_username, new.summary, new.tags_json);
            END;
            """
        )
        existing_columns = {row[1] for row in conn.execute("PRAGMA table_info(bookmarks)")}
        for column, definition in {
            "language": "TEXT",
            "translated_text": "TEXT",
            "translation_generated": "INTEGER NOT NULL DEFAULT 0",
            "article_title": "TEXT",
            "article_text": "TEXT",
            "article_json": "TEXT",
        }.items():
            if column not in existing_columns:
                conn.execute(f"ALTER TABLE bookmarks ADD COLUMN {column} {definition}")


def _urls_from_entities(post: dict[str, Any]) -> list[str]:
    return [item["expanded_url"] for item in post.get("entities", {}).get("urls", []) if item.get("expanded_url")]


def _reply_to_id(post: dict[str, Any]) -> str | None:
    for reference in post.get("referenced_tweets", []):
        if reference.get("type") == "replied_to":
            return reference.get("id")
    return None


def _quote_id(post: dict[str, Any]) -> str | None:
    for reference in post.get("referenced_tweets", []):
        if reference.get("type") == "quoted":
            return reference.get("id")
    return None


def _article_parts(post: dict[str, Any]) -> tuple[str, str, str]:
    """Extract readable fields while retaining the complete Article object."""
    article = post.get("article") or {}
    if not isinstance(article, dict):
        return "", "", ""
    title = str(article.get("title") or article.get("headline") or "")
    body = article.get("plain_text") or article.get("text") or article.get("content") or article.get("preview_text") or ""
    if isinstance(body, list):
        body = "\n".join(str(part.get("text", "")) if isinstance(part, dict) else str(part) for part in body)
    elif isinstance(body, dict):
        body = str(body.get("text") or body.get("plain_text") or body.get("content") or "")
    return title, str(body), json.dumps(article, ensure_ascii=False)


def upsert_x_posts(posts: list[dict[str, Any]], includes: dict[str, Any] | None = None) -> int:
    """Store posts returned by X API. Returns the number of newly inserted posts."""
    includes = includes or {}
    users = {user["id"]: user for user in includes.get("users", [])}
    media = {item["media_key"]: item for item in includes.get("media", [])}
    inserted = 0
    with connect() as conn:
        for post in posts:
            author = users.get(post.get("author_id"), {})
            selected_media = [media[key] for key in post.get("attachments", {}).get("media_keys", []) if key in media]
            article_title, article_text, article_json = _article_parts(post)
            values = {
                "tweet_id": post["id"],
                "text": post.get("text", ""),
                "post_url": f"https://x.com/{author.get('username', 'i')}/status/{post['id']}",
                "author_name": author.get("name", ""),
                "author_username": author.get("username", ""),
                "author_id": post.get("author_id", ""),
                "language": post.get("lang", ""),
                "created_at": post.get("created_at"),
                "bookmarked_at": now_utc(),
                "fetched_at": now_utc(),
                "quote_tweet_id": _quote_id(post),
                "reply_to_tweet_id": _reply_to_id(post),
                "external_urls_json": json.dumps(_urls_from_entities(post), ensure_ascii=False),
                "media_json": json.dumps(selected_media, ensure_ascii=False),
                "raw_json": json.dumps(post, ensure_ascii=False),
                "article_title": article_title,
                "article_text": article_text,
                "article_json": article_json,
                # The current FTS schema already indexes summary. Reuse it for
                # Article body text until a dedicated article index is added.
                "summary": article_text,
            }
            exists = conn.execute("SELECT 1 FROM bookmarks WHERE tweet_id = ?", (values["tweet_id"],)).fetchone()
            conn.execute(
                """
                INSERT INTO bookmarks (
                    tweet_id, text, post_url, author_name, author_username, author_id, language,
                    created_at, bookmarked_at, fetched_at, quote_tweet_id, reply_to_tweet_id,
                    external_urls_json, media_json, raw_json, article_title, article_text, article_json, summary
                ) VALUES (
                    :tweet_id, :text, :post_url, :author_name, :author_username, :author_id, :language,
                    :created_at, :bookmarked_at, :fetched_at, :quote_tweet_id, :reply_to_tweet_id,
                    :external_urls_json, :media_json, :raw_json, :article_title, :article_text, :article_json, :summary
                ) ON CONFLICT(tweet_id) DO UPDATE SET
                    fetched_at=excluded.fetched_at, raw_json=excluded.raw_json, language=excluded.language,
                    article_title=COALESCE(NULLIF(excluded.article_title, ''), bookmarks.article_title),
                    article_text=COALESCE(NULLIF(excluded.article_text, ''), bookmarks.article_text),
                    article_json=COALESCE(NULLIF(excluded.article_json, ''), bookmarks.article_json),
                    summary=COALESCE(NULLIF(excluded.summary, ''), bookmarks.summary), status='available'
                """,
                values,
            )
            inserted += exists is None
    return inserted


def existing_tweet_ids(tweet_ids: list[str]) -> set[str]:
    if not tweet_ids:
        return set()
    placeholders = ",".join("?" for _ in tweet_ids)
    with connect() as conn:
        rows = conn.execute(f"SELECT tweet_id FROM bookmarks WHERE tweet_id IN ({placeholders})", tweet_ids).fetchall()
    return {row[0] for row in rows}


def save_translations(items: list[tuple[str, str]]) -> None:
    if not items:
        return
    with connect() as conn:
        conn.executemany(
            "UPDATE bookmarks SET translated_text = ?, translation_generated = 1 WHERE tweet_id = ?",
            [(translation, tweet_id) for tweet_id, translation in items],
        )


def pending_translation_bookmarks() -> list[dict[str, str]]:
    """English/Chinese bookmarks that have not yet received a Japanese translation."""
    languages = ("ar", "en", "he", "ko", "zh", "zh-cn", "zh-tw")
    placeholders = ",".join("?" for _ in languages)
    with connect() as conn:
        rows = conn.execute(
            f"""
            SELECT tweet_id AS id, text, language AS lang
            FROM bookmarks
            WHERE lower(language) IN ({placeholders})
              AND COALESCE(TRIM(translated_text), '') = ''
              AND TRIM(text) <> ''
            ORDER BY created_at DESC
            """,
            languages,
        ).fetchall()
    return [dict(row) for row in rows]


def count_pending_translations() -> int:
    with connect() as conn:
        return conn.execute(
            """
            SELECT COUNT(*) FROM bookmarks
            WHERE lower(language) IN ('ar', 'en', 'he', 'ko', 'zh', 'zh-cn', 'zh-tw')
              AND COALESCE(TRIM(translated_text), '') = ''
              AND TRIM(text) <> ''
            """
        ).fetchone()[0]


def _fts_query(query: str) -> str:
    words = re.findall(r"[\w\-]+", query, flags=re.UNICODE)
    return " AND ".join(f'"{word.replace(chr(34), "")}"*' for word in words)


def search(query: str, limit: int = 20) -> list[dict[str, Any]]:
    fts_query = _fts_query(query)
    if not fts_query:
        return recent(limit)
    with connect() as conn:
        rows = conn.execute(
            """
            SELECT b.*, bm25(bookmarks_fts, 8.0, 3.0, 3.0, 1.0, 1.0) AS fts_score,
                   CASE WHEN lower(b.text) LIKE '%' || lower(?) || '%' THEN 1 ELSE 0 END AS exact_match
            FROM bookmarks_fts
            JOIN bookmarks b ON b.rowid = bookmarks_fts.rowid
            WHERE bookmarks_fts MATCH ? AND b.status = 'available'
            ORDER BY exact_match DESC, fts_score ASC, b.created_at DESC
            LIMIT ?
            """,
            (query, fts_query, limit),
        ).fetchall()
    return [_serialize(row) for row in rows]


def recent(limit: int = 20) -> list[dict[str, Any]]:
    with connect() as conn:
        rows = conn.execute(
            "SELECT * FROM bookmarks WHERE status = 'available' ORDER BY created_at DESC LIMIT ?", (limit,)
        ).fetchall()
    return [_serialize(row) for row in rows]


def count_bookmarks() -> int:
    with connect() as conn:
        return conn.execute("SELECT COUNT(*) FROM bookmarks").fetchone()[0]


def count_embeddings() -> int:
    with connect() as conn:
        return conn.execute("SELECT COUNT(*) FROM bookmarks WHERE embedding_generated = 1 AND embedding_json IS NOT NULL").fetchone()[0]


def embedding_candidates() -> list[dict[str, Any]]:
    """Return only the fields needed for embedding a bookmark."""
    with connect() as conn:
        rows = conn.execute(
            """
            SELECT tweet_id, text, author_name, author_username, summary, tags_json
            FROM bookmarks
            WHERE embedding_generated = 0 OR embedding_json IS NULL
            ORDER BY created_at DESC
            """
        ).fetchall()
    return [dict(row) for row in rows]


def save_embeddings(items: list[tuple[str, list[float]]]) -> None:
    with connect() as conn:
        conn.executemany(
            "UPDATE bookmarks SET embedding_json = ?, embedding_generated = 1 WHERE tweet_id = ?",
            [(json.dumps(vector), tweet_id) for tweet_id, vector in items],
        )


def embedded_bookmarks() -> list[dict[str, Any]]:
    with connect() as conn:
        rows = conn.execute(
            "SELECT * FROM bookmarks WHERE status = 'available' AND embedding_generated = 1 AND embedding_json IS NOT NULL"
        ).fetchall()
    results = []
    for row in rows:
        result = _serialize(row)
        result["embedding"] = json.loads(result.pop("embedding_json"))
        results.append(result)
    return results


def _serialize(row: sqlite3.Row) -> dict[str, Any]:
    result = dict(row)
    result["tags"] = json.loads(result.pop("tags_json", "[]"))
    result["external_urls"] = json.loads(result.pop("external_urls_json", "[]"))
    result["media"] = json.loads(result.pop("media_json", "[]"))
    return result
