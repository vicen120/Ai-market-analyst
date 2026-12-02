"""
Design system.

Principles: data first, hairline rules instead of boxes, one restrained accent, colour used only
where it carries meaning (gain / loss / caution), monospaced figures that line up in columns.
Every text and background pair below was checked against the 4.5:1 contrast minimum.
"""

from __future__ import annotations

import html

import streamlit as st

P = {
    "bg": "#eceff2",
    "panel": "#f8f9fb",
    "panel2": "#e6eaef",
    "line": "#cdd4dc",
    "line_soft": "#dde2e8",
    "ink": "#14202e",
    "ink2": "#3a4a5c",
    "muted": "#5a6a7e",
    "brand": "#0b1f3a",
    "accent": "#1f5fa6",
    "up": "#0a7347",
    "down": "#b42318",
    "warn": "#8a5c0a",
    "up_bg": "#dcefe5",
    "down_bg": "#f6d9d5",
    "warn_bg": "#f5e8cc",
    "info_bg": "#d9e5f2",
}

FONT_SANS = "IBM Plex Sans, Segoe UI, Arial, sans-serif"
FONT_MONO = "IBM Plex Mono, Consolas, monospace"
COLORWAY = ["#0b1f3a", "#1f5fa6", "#0f8b8d", "#c9822b", "#6b7a90", "#8a4f9e", "#a3b4c8"]
PLOT_CONFIG = {"displayModeBar": False}

# --------------------------------------------------
# FORMATTING HELPERS
# --------------------------------------------------


def flat(markup: str) -> str:
    """Strip indentation and newlines so Streamlit never treats HTML as a code block."""
    return "".join(line.strip() for line in markup.splitlines())


def esc(text) -> str:
    """Escape text for safe HTML and collapse newlines."""
    return html.escape(" ".join(str(text).split()))


def render(markup: str) -> None:
    st.markdown(flat(markup), unsafe_allow_html=True)


def fmt_price(value) -> str:
    if value is None or value != value:
        return "&ndash;"
    if abs(value) >= 10:
        return f"{value:,.2f}"
    if abs(value) >= 1:
        return f"{value:,.4f}"
    return f"{value:,.5f}"


def fmt_num(value, digits: int = 2, suffix: str = "") -> str:
    if value is None or value != value:
        return "&ndash;"
    return f"{value:,.{digits}f}{suffix}"


def fmt_pct(value, digits: int = 2, sign: bool = True) -> str:
    if value is None or value != value:
        return "&ndash;"
    text = f"{abs(value):,.{digits}f}%"
    if value < 0:
        return "&minus;" + text
    return ("+" + text) if sign and value > 0 else text


def tone(value, invert: bool = False) -> str:
    """CSS class for a signed number: gain, loss or flat."""
    if value is None or value != value or abs(value) < 1e-12:
        return "t-flat"
    positive = value > 0
    if invert:
        positive = not positive
    return "t-up" if positive else "t-down"


def num(value, digits: int = 2, pct: bool = False, sign: bool = False, invert: bool = False, colour: bool = True) -> str:
    """A table-ready figure: monospaced, optionally coloured by sign."""
    text = fmt_pct(value, digits, sign=True) if pct else (
        f"{value:+,.{digits}f}" if sign and value is not None and value == value else fmt_num(value, digits)
    )
    cls = tone(value, invert) if colour else ""
    return f"<span class='mono {cls}'>{text}</span>"


# --------------------------------------------------
# STYLESHEET
# --------------------------------------------------

STYLESHEET = """
<style>
@import url('https://fonts.googleapis.com/css2?family=IBM+Plex+Mono:wght@400;500;600&family=IBM+Plex+Sans:wght@400;500;600;700&display=swap');

:root {
    --bg: #eceff2; --panel: #f8f9fb; --panel2: #e6eaef; --line: #cdd4dc; --line-soft: #dde2e8;
    --ink: #14202e; --ink2: #3a4a5c; --muted: #5a6a7e; --brand: #0b1f3a; --accent: #1f5fa6;
    --up: #0a7347; --down: #b42318; --warn: #8a5c0a;
    --up-bg: #dcefe5; --down-bg: #f6d9d5; --warn-bg: #f5e8cc; --info-bg: #d9e5f2;
    --primary-color: #0b1f3a; --background-color: #eceff2; --secondary-background-color: #f8f9fb;
    --text-color: #14202e;
    --sans: 'IBM Plex Sans', 'Segoe UI', Arial, sans-serif;
    --mono: 'IBM Plex Mono', Consolas, monospace;
}

:root, html, body, .stApp, .stApp * { color-scheme: light !important; }
html, body, .stApp { background: var(--bg) !important; }
.stApp, .stApp p, .stApp li, .stApp label, .stApp h1, .stApp h2, .stApp h3, .stApp h4,
.stApp input, .stApp textarea, .stApp [data-baseweb="select"] div,
.stApp [data-testid="stCaptionContainer"] { font-family: var(--sans) !important; }
.stApp { color: var(--ink); }
.stApp p, .stApp li, .stApp label { color: var(--ink); }

[data-testid="stMainBlockContainer"], .block-container {
    padding: 3.8rem 2rem 3rem !important; max-width: 1440px;
}
#MainMenu, footer { visibility: hidden; }
[data-testid="stHeader"] { background: transparent; }
[data-testid="stSidebar"] { background: var(--panel2) !important; border-right: 1px solid var(--line); }
[data-testid="stSidebar"] [data-testid="stMarkdownContainer"] p { font-size: 13px; }
[data-testid="stVerticalBlock"] { gap: 0.6rem; }
h1, h2, h3, h4 { color: var(--brand) !important; font-weight: 600 !important; letter-spacing: -0.01em; }
hr { border-color: var(--line) !important; }
[data-testid="stCaptionContainer"], [data-testid="stCaptionContainer"] p { color: var(--muted) !important; font-size: 12px; }
a { color: var(--accent); }

/* ---------- Streamlit widgets ---------- */
[data-testid="stWidgetLabel"] p {
    font-size: 11px !important; font-weight: 600 !important; letter-spacing: 0.07em;
    text-transform: uppercase; color: var(--muted) !important;
}
.stApp [data-baseweb="select"] > div, .stApp [data-baseweb="input"] > div, .stApp [data-baseweb="textarea"] > div {
    background: var(--panel) !important; border-color: var(--line) !important; color: var(--ink) !important;
    border-radius: 3px !important; min-height: 38px;
}
.stApp [data-testid="stMultiSelect"] [data-baseweb="select"] > div { background: var(--panel) !important; }
.stApp [data-testid="stMultiSelect"] [role="group"],
.stApp [data-testid="stSelectbox"] [role="group"] {
    background: var(--panel) !important; border: 1px solid var(--line) !important;
    color: var(--ink) !important;
}
.stApp [data-testid="stMultiSelectTagsContainer"] [role="group"] > span {
    background: var(--brand) !important; color: #ffffff !important; border-color: var(--brand) !important;
}
.stApp [data-testid="stMultiSelectTagsContainer"] [role="group"] > span * {
    color: #ffffff !important; fill: #ffffff !important;
}
.stApp input, .stApp textarea { color: var(--ink) !important; }
.stApp input::placeholder { color: var(--muted); opacity: 1; }
.stApp input[type="checkbox"], .stApp input[type="radio"] { accent-color: var(--brand) !important; }
.stApp [data-baseweb="tag"] { background: var(--brand) !important; border-radius: 2px !important; }
.stApp [data-baseweb="tag"] * { color: #ffffff !important; fill: #ffffff !important; }
[data-baseweb="popover"], [data-baseweb="menu"], [role="listbox"] {
    background: var(--panel) !important; color: var(--ink) !important;
}
[data-baseweb="popover"] *, [data-baseweb="menu"] *, [role="listbox"] * { color: var(--ink) !important; }
[role="option"] { background: var(--panel) !important; color: var(--ink) !important; }
[role="option"][aria-selected="true"] { background: var(--panel2) !important; }
[data-testid="stRadio"] [role="radiogroup"] { color: var(--ink) !important; }
[data-testid="stButtonGroup"] [role="radio"] {
    background: var(--panel2) !important; border-color: var(--line) !important; color: var(--ink2) !important;
}
[data-testid="stButtonGroup"] [role="radio"] * { color: inherit !important; }
[data-testid="stButtonGroup"] [role="radio"][aria-checked="true"] {
    background: var(--info-bg) !important; border-color: #b4cae2 !important; color: var(--brand) !important;
}
[data-testid="stSegmentedControl"] [role="radiogroup"] {
    background: var(--panel2) !important; border: 1px solid var(--line) !important;
}
[data-testid="stSegmentedControl"] [role="radio"] { color: var(--ink2) !important; }
[data-testid="stSegmentedControl"] [role="radio"][aria-checked="true"] {
    background: var(--panel) !important; color: var(--brand) !important;
}

.stApp button[kind="primary"], .stApp [data-testid="stBaseButton-primary"] {
    background: var(--brand); border: 1px solid var(--brand); border-radius: 3px;
}
.stApp button[kind="primary"] p, .stApp [data-testid="stBaseButton-primary"] p {
    color: #ffffff !important; font-weight: 600; font-size: 13px;
}
.stApp button[kind="secondary"], .stApp [data-testid="stBaseButton-secondary"] {
    background: var(--panel); border: 1px solid #aab6c4; border-radius: 3px;
}
.stApp button[kind="secondary"] p, .stApp [data-testid="stBaseButton-secondary"] p {
    color: var(--brand); font-weight: 600; font-size: 13px;
}

[data-baseweb="tab-list"] { gap: 2px; border-bottom: 1px solid var(--line); }
button[data-baseweb="tab"] { padding: 10px 16px; height: auto; background: transparent; }
button[data-baseweb="tab"] p { font-size: 13px; font-weight: 600; letter-spacing: 0.03em; color: var(--muted); }
button[data-baseweb="tab"][aria-selected="true"] p { color: var(--brand) !important; }
[data-baseweb="tab-highlight"] { background-color: var(--brand) !important; height: 2px !important; }
[data-baseweb="tab-border"] { background-color: var(--line) !important; }
[data-baseweb="tab-panel"] { padding-top: 14px; }

[data-testid="stExpander"] details { background: var(--panel); border: 1px solid var(--line); border-radius: 3px; }
[data-testid="stExpander"] summary p { font-size: 13px; font-weight: 600; color: var(--brand); }
[data-testid="stPlotlyChart"] { background: var(--panel); border: 1px solid var(--line); border-radius: 3px; padding: 2px; }
[data-testid="stAlert"] { border-radius: 3px; }

/* ---------- Top bar and market strip ---------- */
.topbar {
    display: flex; justify-content: space-between; align-items: center; gap: 16px;
    background: var(--brand); border-radius: 3px; padding: 12px 20px;
}
.brand { color: #ffffff; font-size: 15px; font-weight: 700; letter-spacing: 0.14em; text-transform: uppercase; }
.brand span { color: #aebdd0; font-weight: 400; letter-spacing: 0.04em; text-transform: none; margin-left: 12px; }
.topbar-meta { color: #aebdd0; font-size: 12px; font-family: var(--mono); text-align: right; }

.strip {
    display: flex; overflow-x: auto; background: var(--panel);
    border: 1px solid var(--line); border-top: none; border-radius: 0 0 3px 3px; margin-bottom: 4px;
}
.strip-item { flex: 1 0 auto; padding: 9px 16px; border-right: 1px solid var(--line-soft); white-space: nowrap; }
.strip-item:last-child { border-right: none; }
.strip-label { font-size: 10.5px; font-weight: 600; letter-spacing: 0.08em; color: var(--muted); }
.strip-row { display: flex; gap: 10px; align-items: baseline; margin-top: 1px; }
.strip-value { font-family: var(--mono); font-size: 14px; font-weight: 500; color: var(--ink); }
.strip-delta { font-family: var(--mono); font-size: 12px; }

/* ---------- Typography ---------- */
.mono { font-family: var(--mono); font-variant-numeric: tabular-nums; }
.t-up { color: var(--up); }
.t-down { color: var(--down); }
.t-flat { color: var(--muted); }
.t-warn { color: var(--warn); }
.t-accent { color: var(--accent); }
.muted { color: var(--muted); }
.page-title { font-size: 20px; font-weight: 600; color: var(--brand); margin: 6px 0 2px; letter-spacing: -0.01em; }
.page-sub { font-size: 13px; color: var(--muted); margin-bottom: 14px; }
.section {
    display: flex; justify-content: space-between; align-items: baseline;
    border-bottom: 1px solid var(--line); margin: 26px 0 12px; padding-bottom: 6px;
}
.section-title { font-size: 12px; font-weight: 700; letter-spacing: 0.1em; text-transform: uppercase; color: var(--brand); }
.section-note { font-size: 12px; color: var(--muted); }
.prose { font-size: 14.5px; line-height: 1.65; color: var(--ink); margin: 0; }
.eyebrow { font-size: 10.5px; font-weight: 600; letter-spacing: 0.08em; text-transform: uppercase; color: var(--muted); }

/* ---------- Key figures ---------- */
.kpis {
    display: grid; grid-template-columns: repeat(auto-fit, minmax(140px, 1fr));
    background: var(--panel); border: 1px solid var(--line); border-radius: 3px; margin: 0 0 14px;
}
.kpi { padding: 12px 16px; border-right: 1px solid var(--line-soft); }
.kpi:last-child { border-right: none; }
.kpi-label { font-size: 10.5px; font-weight: 600; letter-spacing: 0.08em; text-transform: uppercase; color: var(--muted); }
.kpi-value { font-family: var(--mono); font-size: 19px; font-weight: 500; color: var(--ink); margin-top: 3px; }
.kpi-value.big { font-family: var(--sans); font-size: 24px; font-weight: 700; letter-spacing: -0.01em; }
.kpi-sub { font-family: var(--mono); font-size: 12px; color: var(--muted); margin-top: 2px; }

/* ---------- Panels, lists, key-value rows ---------- */
.panel { background: var(--panel); border: 1px solid var(--line); border-radius: 3px; padding: 14px 18px; margin-bottom: 12px; }
.panel-title {
    font-size: 11px; font-weight: 700; letter-spacing: 0.09em; text-transform: uppercase;
    color: var(--brand); padding-bottom: 8px; margin-bottom: 8px; border-bottom: 1px solid var(--line-soft);
}
.plain-list { margin: 0; padding-left: 18px; }
.plain-list li { font-size: 14px; line-height: 1.55; margin-bottom: 6px; color: var(--ink); }
.kv-row { display: flex; justify-content: space-between; gap: 12px; padding: 6px 0; border-bottom: 1px solid var(--line-soft); font-size: 13px; }
.kv-row:last-child { border-bottom: none; }
.kv-k { color: var(--muted); }
.kv-v { font-family: var(--mono); font-variant-numeric: tabular-nums; color: var(--ink); text-align: right; }

/* ---------- Tables ---------- */
.table-wrap { overflow-x: auto; background: var(--panel); border: 1px solid var(--line); border-radius: 3px; margin-bottom: 8px; }
.dt { width: 100%; border-collapse: collapse; font-size: 13px; }
.dt th {
    padding: 9px 12px; font-size: 10.5px; font-weight: 600; letter-spacing: 0.07em; text-transform: uppercase;
    color: var(--muted); background: var(--panel2); border-bottom: 1px solid var(--line); white-space: nowrap;
}
.dt td { padding: 8px 12px; border-bottom: 1px solid var(--line-soft); white-space: nowrap; vertical-align: middle; color: var(--ink); }
.dt tr:last-child td { border-bottom: none; }
.dt tbody tr:hover td { background: var(--panel2); }
.dt tr.hl td { background: var(--up-bg); }
.dt .l { text-align: left; }
.dt .r { text-align: right; }
.dt .c { text-align: center; }
.dt .name { font-weight: 600; color: var(--brand); }
.dt .sub { font-size: 11px; color: var(--muted); font-family: var(--mono); margin-left: 6px; font-weight: 400; }
.dt td.wrap { white-space: normal; min-width: 220px; line-height: 1.45; }
.spark { display: block; margin-left: auto; }

/* ---------- Tags and bars ---------- */
.tag {
    display: inline-block; padding: 0 7px; border-radius: 2px; border: 1px solid transparent;
    font-size: 11px; font-weight: 700; letter-spacing: 0.06em; line-height: 18px;
}
.tag-buy { color: var(--up); background: var(--up-bg); border-color: #b5d7c4; }
.tag-sell { color: var(--down); background: var(--down-bg); border-color: #e4b8b2; }
.tag-watch { color: var(--accent); background: var(--info-bg); border-color: #b4cae2; }
.tag-warn { color: var(--warn); background: var(--warn-bg); border-color: #e0cc9c; }
.tag-neutral { color: var(--ink2); background: var(--panel2); border-color: var(--line); }
.bar { display: inline-block; width: 70px; height: 6px; background: var(--line-soft); border-radius: 1px; vertical-align: middle; }
.bar i { display: block; height: 100%; border-radius: 1px; }
.bar-buy i { background: var(--up); }
.bar-sell i { background: var(--down); }
.bar-watch i { background: var(--accent); }

/* ---------- Notes ---------- */
.note { background: var(--panel); border: 1px solid var(--line); border-radius: 3px; padding: 10px 14px; font-size: 13px; color: var(--ink2); line-height: 1.5; }
.note.warn { background: var(--warn-bg); border-color: #e0cc9c; color: #4d3a0d; }
.note.good { background: var(--up-bg); border-color: #b5d7c4; color: #0b3d28; }
.note.info { background: var(--info-bg); border-color: #b4cae2; color: #17375c; }

/* ---------- News ---------- */
.news-item { display: grid; grid-template-columns: 92px 1fr; gap: 16px; padding: 13px 0; border-bottom: 1px solid var(--line); }
.news-time { font-family: var(--mono); font-size: 12px; color: var(--muted); padding-top: 2px; }
.news-src { font-size: 10.5px; font-weight: 600; letter-spacing: 0.08em; text-transform: uppercase; color: var(--accent); margin-bottom: 2px; }
.news-title a { color: var(--brand); font-size: 15px; font-weight: 600; text-decoration: none; line-height: 1.35; }
.news-title a:hover { text-decoration: underline; }
.news-sum {
    color: var(--ink2); font-size: 13px; line-height: 1.5; margin-top: 3px;
    display: -webkit-box; -webkit-line-clamp: 2; -webkit-box-orient: vertical; overflow: hidden;
}

.footer { color: var(--muted); font-size: 12px; line-height: 1.6; padding: 18px 0 4px; border-top: 1px solid var(--line); margin-top: 30px; }

@media (max-width: 700px) {
    [data-testid="stMainBlockContainer"], .block-container {
        padding: 3.2rem 0.75rem 2rem !important;
    }
    .topbar { align-items: flex-start; flex-direction: column; gap: 6px; padding: 12px; }
    .brand { font-size: 13px; }
    .brand span { display: block; margin: 3px 0 0; }
    .topbar-meta { text-align: left; font-size: 10px; }
    .strip-item { padding: 8px 10px; }
    .strip-value { font-size: 12px; }
    .strip-delta { font-size: 11px; }
    .kpis { grid-template-columns: repeat(auto-fit, minmax(125px, 1fr)); }
    .kpi { padding: 10px; }
    .kpi-value { font-size: 16px; }
    .kpi-value.big { font-size: 20px; }
    .panel { padding: 12px; }
    .section { align-items: flex-start; flex-direction: column; gap: 3px; }
    .news-item { grid-template-columns: 1fr; gap: 4px; }
    .news-time { font-size: 11px; }
    .dt { font-size: 12px; }
    .dt th, .dt td { padding: 7px 9px; }
    button[data-baseweb="tab"] { padding: 8px 10px; }
}
</style>
"""


def apply_theme() -> None:
    st.markdown(flat(STYLESHEET), unsafe_allow_html=True)


# --------------------------------------------------
# CHARTS
# --------------------------------------------------


def style_fig(fig, height: int = 420, **layout):
    """Apply the house chart style to a Plotly figure."""
    base = dict(
        template="plotly_white",
        paper_bgcolor=P["panel"],
        plot_bgcolor=P["panel"],
        font=dict(family=FONT_SANS, size=12, color=P["ink2"]),
        colorway=COLORWAY,
        height=height,
        margin=dict(l=8, r=8, t=26, b=8),
        hoverlabel=dict(
            bgcolor="#ffffff", bordercolor=P["line"],
            font=dict(family=FONT_SANS, size=12, color=P["ink"]),
        ),
        legend=dict(
            orientation="h", yanchor="bottom", y=1.0, xanchor="left", x=0,
            font=dict(size=11), bgcolor="rgba(0,0,0,0)",
        ),
    )
    base.update(layout)
    fig.update_layout(**base)
    fig.update_xaxes(
        showgrid=False, linecolor=P["line"], ticks="outside", tickcolor=P["line"],
        tickfont=dict(size=11, color=P["muted"]), automargin=True,
    )
    fig.update_yaxes(
        gridcolor="#e1e6eb", zeroline=False, linecolor=P["line"],
        tickfont=dict(size=11, color=P["muted"]), automargin=True,
    )
    return fig


def show_chart(fig, key: str | None = None) -> None:
    """Draw a figure full width. Works on old and new Streamlit versions."""
    try:
        st.plotly_chart(fig, use_container_width=True, config=PLOT_CONFIG, key=key)
    except TypeError:
        st.plotly_chart(fig, width="stretch", config=PLOT_CONFIG, key=key)
