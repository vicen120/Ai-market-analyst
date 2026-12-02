"""
AI Market Analyst.  Run with:  streamlit run app.py

Pages are loaded one at a time (only the selected page runs), so the app stays fast and the
first load only downloads what the Overview needs.
"""

import streamlit as st

st.set_page_config(page_title="AI Market Analyst", layout="wide", initial_sidebar_state="expanded")

from datetime import datetime, timezone  # noqa: E402

from core.advisor import GEMINI_MODEL  # noqa: E402
from core.advisor import _get_api_key as get_api_key  # noqa: E402
from core.assets import ASSETS, NEWS_FEEDS, STRIP  # noqa: E402
from core.data import clear_caches, get_news, get_quotes  # noqa: E402
from ui.components import footer, kv_panel, market_strip, topbar  # noqa: E402
from ui.theme import apply_theme  # noqa: E402
from views import advisor_view, analysis, news, overview, portfolio, track  # noqa: E402

PAGES = ["Overview", "Analysis", "AI Advisor", "News", "Track Record", "Paper Portfolio"]


def navigation() -> str:
    """Page selector. Uses the native segmented control when available, otherwise a horizontal radio."""
    if hasattr(st, "segmented_control"):
        choice = st.segmented_control("Page", PAGES, default=PAGES[0], key="nav", label_visibility="collapsed")
        page = choice or st.session_state.get("last_page", PAGES[0])
    else:
        page = st.radio("Page", PAGES, horizontal=True, key="nav", label_visibility="collapsed")

    st.session_state["last_page"] = page
    return page


def safe(view, *args) -> None:
    """Show a clean error instead of a crashed page if one section fails."""
    try:
        view(*args)
    except Exception as exc:
        st.error(f"This page could not be displayed: {exc}")
        with st.expander("Technical details"):
            st.exception(exc)


apply_theme()

# ---------- sidebar ----------
with st.sidebar:
    st.markdown("**Workspace**")
    watchlist = st.multiselect("Watchlist", list(ASSETS), default=list(ASSETS), key="watchlist")

    if st.button("Refresh data", key="refresh"):
        clear_caches()
        st.rerun()

    kv_panel("Status", [
        ("AI model", GEMINI_MODEL),
        ("Gemini key", "configured" if get_api_key() else "<span class='t-down'>missing</span>"),
        ("Daily data cache", "5 minutes"),
        ("Intraday data cache", "60 seconds"),
    ])
    st.caption("Research and educational use only. Not financial advice.")

# ---------- header ----------
topbar(datetime.now(timezone.utc).strftime("%d %b %Y %H:%M UTC"))
market_strip(get_quotes(tuple(ticker for _, ticker, _, _ in STRIP)))

page = navigation()

# ---------- pages ----------
if page == "Overview":
    safe(overview.render, watchlist)
elif page == "Analysis":
    safe(analysis.render)
elif page == "AI Advisor":
    articles = get_news(NEWS_FEEDS["Business"]) + get_news(NEWS_FEEDS["World"])
    safe(advisor_view.render, articles)
elif page == "News":
    safe(news.render)
elif page == "Track Record":
    safe(track.render)
else:
    safe(portfolio.render)

footer()
