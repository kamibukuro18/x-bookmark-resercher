from __future__ import annotations

import html
import re

import streamlit as st

from ai import TranslationConfigurationError, translate_pending_bookmarks
from database import count_bookmarks, count_embeddings, count_pending_translations, initialize, recent
from demo import demo_results
from embeddings import AIConfigurationError, AIIndexNotReadyError, build_embedding_index
from search import hybrid_search
from sync import XApiConfigurationError, sync_bookmarks

initialize()

st.set_page_config(page_title="X Bookmark Search", page_icon="🔖", layout="wide")

st.markdown(
    """<style>
    .block-container { max-width: 1280px; padding-top: 3rem; }
    .results-grid { display:grid; grid-template-columns:repeat(3, minmax(0, 1fr)); gap:14px; margin-top:1rem; }
    .result { background: color-mix(in srgb, var(--secondary-background-color) 90%, transparent); border: 1px solid rgba(128,128,128,.28); border-radius:16px; padding:1.1rem; min-width:0; }
    .result.article-card { background:color-mix(in srgb, #7c3aed 14%, var(--secondary-background-color)); border-color:color-mix(in srgb, #8b5cf6 58%, transparent); box-shadow:inset 3px 0 #8b5cf6; }
    .card-footer { color:color-mix(in srgb, var(--text-color) 58%, transparent); font-size:.72rem; display:flex; justify-content:space-between; align-items:center; gap:.5rem; margin-top:.65rem; }
    .tag { display:inline-block; background:#eff6ff; color:#1d4ed8; border-radius:999px; padding:.1rem .45rem; margin:.3rem .2rem 0 0; font-size:.72rem; }
    .card-lead { color:var(--text-color); font-size:1.2rem; font-weight:750; line-height:1.4; overflow:hidden; text-overflow:ellipsis; white-space:nowrap; margin:.3rem 0 .55rem; }
    .result-text { line-height:1.5; color:var(--text-color); white-space:pre-wrap; font-size:.92rem; margin:.45rem 0; display:-webkit-box; -webkit-box-orient:vertical; -webkit-line-clamp:3; overflow:hidden; }
    .original-text { border-left:2px solid color-mix(in srgb, var(--text-color) 35%, transparent); color:color-mix(in srgb, var(--text-color) 60%, transparent); font-size:.76rem; line-height:1.4; margin:.6rem 0 .2rem; padding-left:.55rem; display:-webkit-box; -webkit-box-orient:vertical; -webkit-line-clamp:2; overflow:hidden; }
    .article-label { color:#7c3aed; font-size:.72rem; font-weight:650; }
    .article-title { font-size:1.42rem; font-weight:800; line-height:1.32; margin:.3rem 0 .6rem; }
    .result a { color:#2563eb; text-decoration:none; font-size:.82rem; }
    .media-grid { display:grid; grid-template-columns:repeat(2, minmax(0,1fr)); gap:5px; margin:.7rem 0; }
    .media-grid img { width:100%; height:125px; object-fit:cover; display:block; border-radius:10px; background:#e5e7eb; }
    .media-grid.single { grid-template-columns:minmax(0, 1fr); }
    .media-grid.single img { height:145px; object-fit:cover; }
    @media (max-width: 900px) { .results-grid { grid-template-columns:repeat(2, minmax(0, 1fr)); } }
    @media (max-width: 640px) { .results-grid { grid-template-columns:1fr; } .media-grid img { height:160px; } }
    </style>""",
    unsafe_allow_html=True,
)

with st.sidebar:
    language = st.selectbox("Language / 言語", ["日本語", "English"])
    en = language == "English"
    def tr(ja: str, english: str) -> str:
        return english if en else ja
    demo = st.toggle(tr("デモモード", "Demo mode"), value=count_bookmarks() == 0, key="demo_mode")
    st.header(tr("ライブラリ", "Library"))
    st.metric(tr("保存済み", "Saved"), f"{len(demo_results()) if demo else count_bookmarks():,}")
    if demo:
        st.info(tr("架空の投稿でキーワード検索を体験できます。API接続や保存は行いません。", "Explore fictional posts with keyword search. No API calls or saved changes."))
    if not demo:
        st.caption(tr("実際のブックマーク", "Your bookmarks"))
    if translation_result := st.session_state.pop("translation_result", None):
        st.success(translation_result)
    embedded = count_embeddings()
    if not demo:
        st.caption(f"{tr('AI検索の準備', 'AI search index')}: {embedded:,} / {count_bookmarks():,}")
    if not demo and st.button(tr("Xから同期", "Sync from X"), use_container_width=True):
        with st.spinner(tr("Xのブックマークを同期しています…", "Syncing bookmarks from X…")):
            try:
                report = sync_bookmarks()
                st.success(tr(f"{report.fetched:,} 件を確認、{report.inserted:,} 件を新規保存、{report.translated:,} 件を翻訳しました。", f"Checked {report.fetched:,}, added {report.inserted:,}, translated {report.translated:,}."))
                if report.translation_notice:
                    st.warning(f"新規投稿の翻訳は未実行です。{report.translation_notice}")
                elif report.translation_failed:
                    st.warning(f"{report.translation_failed:,} 件は翻訳できませんでした。下のボタンから再試行できます。")
            except XApiConfigurationError as error:
                st.error(str(error))
            except Exception as error:
                st.error(f"{tr('同期に失敗しました', 'Sync failed')}: {error}")
    pending_translations = count_pending_translations()
    if not demo and pending_translations:
        st.caption(tr(f"日本語訳待ち: {pending_translations:,} 件", f"Awaiting Japanese translation: {pending_translations:,}"))
        if st.button(tr("未翻訳を日本語に変換", "Translate pending posts into Japanese"), use_container_width=True):
            with st.spinner(tr(f"{pending_translations:,} 件を日本語に翻訳しています…", f"Translating {pending_translations:,} posts into Japanese…")):
                try:
                    translated, failed = translate_pending_bookmarks()
                    result_text = tr(f"{translated:,} 件を日本語に翻訳しました。", f"Translated {translated:,} posts into Japanese.")
                    if failed:
                        result_text += f" {failed:,} 件は翻訳できませんでした。もう一度実行すると再試行できます。"
                    st.session_state.translation_result = result_text
                    st.rerun()
                except TranslationConfigurationError as error:
                    st.error(str(error))
    if not demo and embedded < count_bookmarks():
        if st.button(tr("AI検索を準備", "Prepare AI search"), use_container_width=True, type="primary"):
            progress = st.progress(0, text=tr("Embeddingを作成しています…", "Preparing embeddings…"))
            try:
                report = build_embedding_index(lambda done, total: progress.progress(done / total, text=f"{tr('AI検索を準備中', 'Preparing AI search')}… {done:,}/{total:,}"))
                progress.empty()
                st.success(tr(f"AI検索を {report.processed:,} 件分準備しました。", f"Prepared {report.processed:,} posts for AI search."))
            except AIConfigurationError as error:
                progress.empty()
                st.error(str(error))
            except Exception as error:
                progress.empty()
                st.error(f"{tr('AI検索の準備に失敗しました', 'AI search preparation failed')}: {error}")
    if not demo:
        st.caption(tr("同期には .env のX認証情報が必要です。", "X credentials in .env are required for sync."))

st.title("X Bookmark Search")
st.caption(tr("過去に価値を感じた情報を、すばやく見つける。", "Find the ideas you saved, when you need them."))

query = st.text_input(tr("ブックマークを検索", "Search bookmarks"), placeholder=tr("例: AIエージェント / ブラウザ自動化", "Try: design, browser, or Blender"), label_visibility="collapsed", key="search_query")
if demo:
    mode, mode_label = "keyword", tr("キーワード", "Keyword")
else:
    mode = st.radio(tr("検索方法", "Search mode"), ["ai", "hybrid", "keyword"], format_func=lambda value: {"ai": tr("AI検索", "AI search"), "hybrid": tr("ハイブリッド", "Hybrid"), "keyword": tr("キーワード", "Keyword")}[value], horizontal=True, label_visibility="collapsed")
    mode_label = {"ai": tr("AI検索", "AI search"), "hybrid": tr("ハイブリッド", "Hybrid"), "keyword": tr("キーワード", "Keyword")}[mode]


def highlight(text: str, terms: list[str]) -> str:
    escaped = html.escape(text)
    return re.sub("(" + "|".join(terms) + ")", r"<mark>\1</mark>", escaped, flags=re.IGNORECASE) if terms else escaped

if demo or query.strip() or count_bookmarks() > 0:
    if demo:
        results = demo_results(query)
        result_label = tr(f"デモ投稿 {len(results)} 件", f"{len(results)} demo posts")
    elif query.strip():
        try:
            results = hybrid_search(query, mode=mode)
        except (AIConfigurationError, AIIndexNotReadyError) as error:
            st.warning(str(error))
            results = []
        result_label = tr(f"{mode_label} · 「{query}」の検索結果 {len(results)} 件", f"{mode_label} · {len(results)} results for ‘{query}’")
    else:
        results = recent(count_bookmarks())
        result_label = tr(f"保存済みブックマーク {len(results):,} 件 · 新しい順", f"{len(results):,} saved bookmarks · Newest first")
    results.sort(key=lambda item: item.get("created_at") or "", reverse=True)
    st.caption(result_label)
    cards = []
    for item in results:
        is_article = bool(item.get("article_text"))
        original_text = item["text"]
        translation = item.get("translated_text") or ""
        # For translated posts, make the Japanese text the content users scan.
        # The original remains available as a compact reference below it.
        display_text = item.get("article_text") if is_article else (translation or original_text)
        terms = [re.escape(term) for term in re.findall(r"[\w\-]+", query) if term]
        if is_article:
            lead_html = ""
            body_html = highlight(display_text, terms)
        else:
            first_line, _, remaining_lines = display_text.partition("\n")
            lead_text = first_line[:72]
            body_text = (first_line[72:] + ("\n" + remaining_lines if remaining_lines else "")).strip()
            lead_html = highlight(lead_text, terms)
            body_html = highlight(body_text, terms)
        date = item["created_at"] or "日時不明"
        tags = "".join(f'<span class="tag">{html.escape(tag)}</span>' for tag in item["tags"])
        post_url = html.escape(item["post_url"], quote=True)
        excerpt = body_html if len(body_html) <= 210 else f"{body_html[:210]}…"
        original_html = ""
        if translation and not is_article:
            original_html = f'<div class="original-text">{tr("原文", "Original")}: {html.escape(original_text)}</div>'
        article_title = html.escape(item.get("article_title") or "")
        article_html = f'<div class="article-label">{tr("X記事", "X Article")}</div><div class="article-title">{article_title}</div>' if is_article else ""
        card_class = "result article-card" if is_article else "result"
        media_urls = [
            media.get("url") or media.get("preview_image_url")
            for media in item["media"]
            if media.get("url") or media.get("preview_image_url")
        ][:1]
        media_html = ""
        if media_urls:
            image_tags = "".join(
                f'<a href="{post_url}" target="_blank" rel="noopener noreferrer"><img src="{html.escape(url, quote=True)}" loading="lazy" alt="投稿に含まれるメディア"></a>'
                for url in media_urls
            )
            media_html = f'<div class="media-grid{" single" if len(media_urls) == 1 else ""}">{image_tags}</div>'
        link_html = f'<a href="{post_url}" target="_blank" rel="noopener noreferrer">{tr("記事を開く" if is_article else "元の投稿を開く", "Open article" if is_article else "Open post")} ↗</a>' if post_url else ""
        cards.append(
            f'''<article class="{card_class}">{article_html}{f'<div class="card-lead">{lead_html}</div>' if lead_html else ''}<div class="result-text">{excerpt}</div>{original_html}{media_html}{tags}
            <div class="card-footer"><span>{date}</span>{link_html}</div></article>''',
        )
    if cards:
        st.markdown(f'<div class="results-grid">{"".join(cards)}</div>', unsafe_allow_html=True)
elif count_bookmarks() == 0:
    st.info(tr("左の「Xから同期」を押してください。設定方法は README を参照してください。", "Select ‘Sync from X’ to begin. See the README for setup."))
