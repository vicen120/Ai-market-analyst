"""News: business and world headlines with search and filters."""

from __future__ import annotations

import html
import re

import streamlit as st

from core.assets import NEWS_FEEDS
from core.data import get_news, time_ago
from ui.components import note, page_head, section
from ui.theme import esc
from ui.theme import render as html_out

MAX_ITEMS = 60


def _summary(text: str, limit: int = 260) -> str:
    text = re.sub("<[^<]+?>", "", text or "")
    text = " ".join(html.unescape(text).split())
    return esc(text[:limit].rstrip() + ("..." if len(text) > limit else ""))


def _item(article: dict) -> str:
    link = article["link"]
    title = esc(article["title"])
    headline = (
        f"<a href='{html.escape(link, quote=True)}' target='_blank' rel='noopener noreferrer'>{title}</a>"
        if link.startswith(("http://", "https://")) else title
    )
    return (
        "<div class='news-item'>"
        f"<div class='news-time'>{esc(time_ago(article['timestamp']))}</div>"
        f"<div><div class='news-src'>{esc(article['source'])} &nbsp;|&nbsp; {esc(article['category'])}</div>"
        f"<div class='news-title'>{headline}</div>"
        f"<div class='news-sum'>{_summary(article['description'])}</div></div></div>"
    )


def render() -> None:
    page_head("News", "Business, markets and world headlines from the original publishers.")

    articles = []
    for category, feeds in NEWS_FEEDS.items():
        articles += [dict(a, category=category) for a in get_news(feeds)]
    articles.sort(key=lambda a: a["timestamp"], reverse=True)

    if not articles:
        note("No articles could be retrieved. Check your internet connection and try Refresh data in the sidebar.", "warn")
        return

    c1, c2, c3 = st.columns([2.2, 1.4, 2])
    query = c1.text_input("Search", placeholder="Nvidia, inflation, oil, China...", key="news_query")
    category = c2.radio("Category", ["All"] + list(NEWS_FEEDS), horizontal=True, key="news_category")
    sources = c3.multiselect("Sources (empty means all)", sorted({a["source"] for a in articles}), key="news_sources")

    shown = [
        a for a in articles
        if (category == "All" or a["category"] == category)
        and (not sources or a["source"] in sources)
        and (not query or query.lower() in (a["title"] + " " + a["description"]).lower())
    ]

    section("Latest headlines", f"{min(len(shown), MAX_ITEMS)} of {len(shown)} matching articles")

    if not shown:
        note("No articles match these filters.")
        return

    html_out("".join(_item(a) for a in shown[:MAX_ITEMS]))
    st.caption("Headlines link to the original publishers. This application does not reproduce full articles.")
