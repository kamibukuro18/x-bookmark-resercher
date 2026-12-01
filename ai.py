"""Low-cost AI enrichments applied only to newly synced bookmarks."""

from __future__ import annotations

from openai import OpenAI

from config import OPENAI_API_KEY, TRANSLATION_MODEL
from database import pending_translation_bookmarks, save_translations

# X API language identifiers. Japanese is retained as-is; these languages are
# translated into Japanese after a bookmark is fetched.
TRANSLATABLE_LANGUAGES = {"en", "zh", "zh-cn", "zh-tw", "ko", "he", "ar"}


class TranslationConfigurationError(RuntimeError):
    """Raised when translation was requested without an OpenAI API key."""


def translate_posts(posts: list[dict]) -> tuple[int, int]:
    """Translate eligible posts, returning ``(translated, failed)``.

    Each successful result is written immediately, so a temporary API error does
    not discard translations already completed in the same run.
    """
    eligible_posts = [
        post
        for post in posts
        if post.get("lang", "").lower() in TRANSLATABLE_LANGUAGES and post.get("text", "").strip()
    ]
    if not eligible_posts:
        return 0, 0
    if not OPENAI_API_KEY:
        raise TranslationConfigurationError(
            "翻訳には .env の OPENAI_API_KEY が必要です。設定後、アプリを再起動してください。"
        )

    client = OpenAI(api_key=OPENAI_API_KEY)
    translated = 0
    failed = 0
    for post in eligible_posts:
        try:
            response = client.responses.create(
                model=TRANSLATION_MODEL,
                instructions="Translate the provided X post into natural Japanese. Preserve URLs, hashtags, mentions, line breaks, and the original meaning. Return only the Japanese translation.",
                input=post["text"],
                store=False,
            )
            translation = response.output_text.strip()
            if translation:
                save_translations([(post["id"], translation)])
                translated += 1
            else:
                failed += 1
        except Exception:
            failed += 1
    return translated, failed


def translate_new_posts(posts: list[dict]) -> tuple[int, int]:
    """Translate only posts added in this sync; no historic backfill cost."""
    return translate_posts(posts)


def translate_pending_bookmarks() -> tuple[int, int]:
    """Translate previously saved bookmarks on explicit user request."""
    return translate_posts(pending_translation_bookmarks())
