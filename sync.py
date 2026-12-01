"""Official X API bookmark synchronization, separate from search/UI code."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import requests
from dotenv import set_key

from ai import TranslationConfigurationError, translate_new_posts
from config import ROOT_DIR, X_API_BASE_URL, X_CLIENT_ID, X_CLIENT_SECRET, X_REFRESH_TOKEN, X_USER_ACCESS_TOKEN
from database import existing_tweet_ids, upsert_x_posts

_refresh_token = X_REFRESH_TOKEN

class XApiConfigurationError(RuntimeError):
    pass


@dataclass
class SyncResult:
    fetched: int = 0
    inserted: int = 0
    translated: int = 0
    translation_failed: int = 0
    translation_notice: str = ""


def _refresh_access_token() -> str:
    """Refresh and persist the rotating OAuth 2.0 credentials."""
    global _refresh_token
    if not X_CLIENT_ID or not _refresh_token:
        raise XApiConfigurationError(
            "X_CLIENT_ID または X_REFRESH_TOKEN が未設定です。.env にOAuth 2.0の認証情報を設定してください。"
        )
    request_kwargs: dict[str, Any] = {
        "data": {"refresh_token": _refresh_token, "grant_type": "refresh_token"},
        "headers": {"Content-Type": "application/x-www-form-urlencoded"},
        "timeout": 30,
    }
    if X_CLIENT_SECRET:
        request_kwargs["auth"] = (X_CLIENT_ID, X_CLIENT_SECRET)
    else:
        request_kwargs["data"]["client_id"] = X_CLIENT_ID
    response = requests.post(
        f"{X_API_BASE_URL}/oauth2/token",
        **request_kwargs,
    )
    response.raise_for_status()
    payload = response.json()
    access_token = payload["access_token"]
    refreshed_token = payload.get("refresh_token", _refresh_token)
    env_file = ROOT_DIR / ".env"
    set_key(env_file, "X_USER_ACCESS_TOKEN", access_token)
    set_key(env_file, "X_REFRESH_TOKEN", refreshed_token)
    _refresh_token = refreshed_token
    return access_token


def _headers() -> dict[str, str]:
    # OAuth 2.0 access tokens last two hours. A refresh token lets local sync keep
    # working without showing the user an authorization flow again.
    token = _refresh_access_token() if X_REFRESH_TOKEN else X_USER_ACCESS_TOKEN
    if not token:
        raise XApiConfigurationError("OAuth認証情報が未設定です。.env にX_USER_ACCESS_TOKENを設定してください。")
    return {"Authorization": f"Bearer {token}"}


def _current_user_id(headers: dict[str, str]) -> str:
    response = requests.get(f"{X_API_BASE_URL}/users/me", headers=headers, timeout=30)
    response.raise_for_status()
    return response.json()["data"]["id"]


def sync_bookmarks() -> SyncResult:
    """Fetch every API-visible bookmark; duplicates are updated without re-insertion."""
    headers = _headers()
    user_id = _current_user_id(headers)
    params: dict[str, Any] = {
        "max_results": 100,
        "tweet.fields": "article,created_at,author_id,attachments,entities,referenced_tweets,lang",
        "expansions": "author_id,attachments.media_keys",
        "user.fields": "name,username",
        "media.fields": "url,preview_image_url,type,variants,alt_text",
    }
    result = SyncResult()
    while True:
        response = requests.get(f"{X_API_BASE_URL}/users/{user_id}/bookmarks", headers=headers, params=params, timeout=45)
        response.raise_for_status()
        payload = response.json()
        posts = payload.get("data", [])
        known_ids = existing_tweet_ids([post["id"] for post in posts])
        new_posts = [post for post in posts if post["id"] not in known_ids]
        result.fetched += len(posts)
        result.inserted += upsert_x_posts(posts, payload.get("includes"))
        if new_posts and not result.translation_notice:
            try:
                translated, failed = translate_new_posts(new_posts)
                result.translated += translated
                result.translation_failed += failed
            except TranslationConfigurationError as error:
                result.translation_notice = str(error)
        next_token = payload.get("meta", {}).get("next_token")
        if not next_token:
            return result
        params["pagination_token"] = next_token
