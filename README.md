# AI Market Analyst

A research terminal for markets: live-ish prices, a rule-based buy/sell signal, risk statistics,
holding-period evidence, news, an AI analyst (Gemini), a track record that scores past calls, and a paper
portfolio. For research and education only. Nothing here is financial advice.

## Quick start

1. Install Python 3.10 or newer.
2. Open a terminal in this folder and run:
   ```
   pip install -r requirements.txt
   ```
3. Copy `.env.example` to `.env` and put your Gemini key in it (`GEMINI_API_KEY=...`).
   If you already have a `.env` from the previous version, copy it into this folder instead.
4. Start the app:
   ```
   streamlit run app.py
   ```
   Always run this command from the folder that contains `app.py`.

## Pages

| Page | What it does |
| --- | --- |
| Overview | Screener for every asset (price, 1D/1W/1M/3M, 60-day trend line, RSI, trend, volatility, BUY / WATCH / SELL signal and strength), top movers, relative performance and a correlation heatmap. |
| Analysis | One asset in depth: candlestick or line chart with selectable interval (5 minutes to 2 days), SMA, Bollinger bands, volume, RSI and MACD panels, risk and performance statistics, key price levels, buy/sell gauges and the holding-period study. |
| AI Advisor | Gemini interprets the data Python computes and returns a structured recommendation with evidence, risks, invalidation conditions and holding advice. Results stay on screen while you browse. Download any analysis as a Markdown report. |
| News | Business and world headlines with search, category and source filters. |
| Track Record | Every logged analysis, scored against what the price did next, for both the AI and the rule-based signal, compared with the S&P 500. |
| Paper Portfolio | Practise with simulated money, with a warning when one position would dominate the portfolio. |

## How the design keeps the AI honest

* Python computes every number: prices, indicators, risk, signal, holding study and position sizing.
* Gemini only interprets that data and must cite the source ID of each claim. Citations to unknown sources are removed.
* The answer is forced into a fixed JSON schema.
* Position size comes from fixed rules (volatility-scaled, capped at 10%), never from the model.
* Every analysis is logged with the price at the time, so the Track Record page can check whether the calls
  have any edge. Expect to need 30 or more scored calls before conclusions mean anything.

## Project layout

```
app.py                 entry point, navigation, sidebar
core/assets.py         asset catalogue: add or remove assets here
core/data.py           prices, intraday bars, macro readings, news (all cached)
core/analytics.py      indicators, risk metrics, signal, holding study (pure functions)
core/advisor.py        Gemini prompt, schema, retries, logging, report builder
core/tracker.py        track-record scoring and the paper-trading ledger
ui/theme.py            design system: palette, CSS, chart styling
ui/components.py       tables, key-figure strips, gauges, holding-period panel
views/                 one module per page
data/                  created automatically: logged analyses and paper portfolio
.streamlit/config.toml theme and toolbar settings
```

## Configuration

Set these in `.env`:

* `GEMINI_API_KEY` (required for the AI Advisor)
* `GEMINI_MODEL` (optional) model name. Names change often, so check Google AI Studio for current ones.
* `GEMINI_FALLBACK_MODEL` (optional) used when the first model is overloaded (HTTP 503).

Tuning knobs live next to the code they affect: signal weights and thresholds in `core/analytics.py`
(`SIGNAL_WEIGHTS`, `ACT_THRESHOLD`, `DOMINANCE_MARGIN`), holding-period criteria (`FAVOURABLE_WIN_RATE`,
`MIN_MEDIAN_RETURN_PCT`), and position sizing (`MAX_POSITION_WEIGHT`, `TARGET_POSITION_VOL`).

## Data limits to know about

* Prices come from Yahoo Finance and can be delayed (often up to about 15 minutes for US stocks).
  Crypto and currencies are usually closer to real time.
* Daily data is cached for 5 minutes and intraday data for 60 seconds. Use **Refresh data** in the sidebar.
* Yahoo limits intraday history: about 60 days for 5, 15 and 30 minutes and about 2 years for 1 hour.
  4-hour and 2-day candles are built by combining 1-hour and 1-day data.
* Yahoo may rate-limit requests. If the Overview is empty, wait a minute and refresh.

## Putting it online

For a stable, shareable URL, deploy to a hosting service rather than using `localhost` or a temporary
tunnel. The simplest option is Streamlit Community Cloud:

1. Create a GitHub repository and push this project to it. Do not upload `.env`, `.streamlit/secrets.toml`,
   or `data/`; they are excluded by `.gitignore`.
2. Sign in to Streamlit Community Cloud with GitHub and create a new app from that repository.
3. Select `app.py` as the app's entry point and deploy.
4. In the deployed app's settings, add `GEMINI_API_KEY` under **Secrets** (and `GEMINI_MODEL` or
   `GEMINI_FALLBACK_MODEL` only if you use them). Do not put keys in the repository.
5. Share the deployed app URL. It remains usable while the hosting app and repository remain available;
   redeploys update the same app URL. For a branded custom domain or stronger uptime guarantees, use a
   hosting provider and plan that support those features.

The app's layout adapts to narrow screens, and Streamlit provides the mobile browser interface. Check
the deployed app on an actual phone and in a narrow browser window before sharing. Keep these deployment
limitations in mind:

* The `data/` folder on most hosts is wiped when the app restarts, so the track record and paper portfolio
  will not persist there. Use a host with a persistent disk or a database for that.
* A public app lets anyone spend your Gemini quota. Restrict access or add a password before sharing the link.
* Free Yahoo data is licensed for personal use. Check its terms before running a public service.

## Troubleshooting

* `ImportError` or `ModuleNotFoundError`: you are not running from the project folder, or a file is missing.
  The folders `core`, `ui` and `views` must sit next to `app.py`.
* Gemini `404 NOT_FOUND`: the model name is retired. Set a current one in `GEMINI_MODEL`.
* Gemini `503 UNAVAILABLE`: the model is overloaded. The app retries automatically; set a fallback model.
* Text or buttons look wrong: make sure `.streamlit/config.toml` is present, then restart Streamlit.
* After editing any file, stop Streamlit (Ctrl+C) and start it again.
