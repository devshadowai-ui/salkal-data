# Sal Kal — data pipeline (salkal-data)

Nightly pipeline that builds the product catalog, prices and promos for the Sal Kal app (repo **salkal-app**). The app reads the JSON files from this repo (via jsDelivr / raw.githubusercontent).

## How to work with Tal
- Reply in **Hebrew**, short. Lead with the answer.
- **Ask before every push**: show a short list of what changed, push only after he says yes. Running a workflow manually is fine once he approved the change it tests.
- Don't edit the committed data files by hand (catalog.json, prices/, promos/, reports) — the workflows regenerate them.

## Hard rules
- Data only from the chains' official price-transparency files (חוק המזון). No scraping product images from chain sites, no bypassing bot protection, no third-party aggregators.
- No tobacco/cigarettes/vapes.
- Don't call prices "real time" — they update nightly.

## Workflows (.github/workflows)
- `israel.yml` — "רשתות מישראל". Runs on a **self-hosted runner in Jerusalem** (Oracle Always Free, labels `[self-hosted, israel]`) at 23:41 UTC, because chain sites block downloads from abroad. Since 20 Dec **all** chains (prices + promos) download here. Uploads artifact `dumps-il` (3 days).
  - Since 21 Dec (c): **3 chains at a time** (`SALKAL_PARALLEL`), each in its own folder `dumps-il/_w/<KEY>` (pruned there, then moved in), 15 min per pass, "today's files only" first and one pass without a date filter if that brings nothing (`SALKAL_NO_DATE` = YAYNO,VICTORY,FRESHMARKET,DORALON go straight without), no new chain after 110 min (`SALKAL_BUDGET_MIN`), job cap 150 min, artifact uploaded `if: always()`. (A one-chain-at-a-time run on 21 Dec took 5 h and hit the job cap before uploading.)
  - Since 21 Dec (b): starts ~05:00 Israel (cron 03:07 UTC), after the chains publish. One chain at a time (`SALKAL_KEYS`), **no date filter** (the tool's `when_date` missed most files of Carrefour, Victory, Fresh Market, AM:PM), `prune()` after each chain keeps the newest file per **chain id + branch** (two chains share a folder, e.g. Carrefour/Yeinot Bitan), 40 min cap per chain, one retry for a chain that brought no new price files. `fetch_cerberus_stores()` fetches the Stores file of each Cerberus chain over FTP when the tool didn't (without it Rami Levy/Osher Ad showed "סניף N" with no town). Writes `dumps-il/health.json` (new price files per chain + per-folder counts and sample names).
- `collect.yml` — "עדכון קטלוג מוצרים". Starts by itself when israel.yml completes (`workflow_run`); backup cron 07:41 UTC runs only if no successful update in the last 6 h (`gate` job). Opens a GitHub issue (email to Tal) when the report has ❌/⚠️/♻️ lines or a chain brought no files. Job 1 downloads `dumps-il` from the newest successful israel.yml run (≤36 h), runs `collect.py` + `prices.py`, commits, publishes `ver.json`. Job 2 downloads `dumps-il` again and runs `promos.py`.
- Trigger manually with REST: `gh api -X POST repos/devshadowai-ui/salkal-data/actions/workflows/israel.yml/dispatches -f ref=main` (GraphQL is blocked, so `gh run`/`gh workflow` subcommands may fail; use `gh api`). Logs: `gh api repos/.../actions/jobs/<id>/logs`.

## Files
- `extras.py` — downloads with the `il-supermarket-scraper` library (`RUNNER` script in a subprocess), `IL_KEYS`/`WANTED` chain map, `prune()`, `local_sources()`, `local_promo_sources()`. Library enum names e.g. YAYNO_BITAN_AND_CARREFOUR (= Carrefour), VICTORY_NEW_SOURCE, FRESH_MARKET_AND_SUPER_DOSH, SHEFA_BARCART_ASHEM.
- `prices.py` — per-branch prices, national averages per store brand, `prices/index.json`, `prices/c/*.json`, `prices/bcp.json`; prefers local (Israel) files, falls back to online only for chains missing locally. `SUB_BRANDS`, `NOT_STORE`, `HIDDEN_BRANDS` **must match app.js** in salkal-app.
- `promos.py` — promos per branch (`promos/`), with regular price `rp` and saving `sv`; reads local PromoFull files first.
- `collect.py` — catalog + departments (`categories.json`, `words.json`).
- **Quality gate** (`quality_gate()` in prices.py, and in promos.py before each chain's file is written): each chain is compared with its previous update. It fails if branches < 60%, products per branch < 50%, typical price outside 0.6–1.6×, >2% prices ≤0, or the share of branches with a town dropped >25 points (promos: promos < 50%, branches with promos < 50%, or share with deal/product name dropped >30 points). A failing chain keeps its previous data (`"kept":1`, `"ks"` = first kept day), report line ♻️ with the reason, and a GitHub issue emails Tal. A single branch missing tonight stays up to 3 days (⏳), then disappears (closed branches leave by themselves).
- `places_check.py` + `places.yml` — "בדיקת סניפים מול Google" (every 4 weeks: Monday cron, runs if the last check is 27+ days old; needs secret `GOOGLE_PLACES_KEY`, Google Cloud project `salkal-maps`, key restricted to Places API (New), budget alert 20₪): Text Search only for branches with no / approximate location (c files carry `"approx":1`) or already on Google's location → `places/google.json` (place id kept; lat/lon kept ≤30 days per Google's terms, prices.py uses them while fresh) + `places-report.txt` and a GitHub issue (closed branches, locations >1 km off, not found). Opening hours / business status are not stored. One-time full run (dispatch input all=true) also compares `places/hours-app.json` (a copy of the app's hours.json, 21 Dec) with Google's hours and reports only which days differ.
- Glued addresses (`fix_addr()` in prices.py): numbers glued to words are split, glued שדרות/דרך split, and a glued street name is matched without spaces against the town's official street list (data.gov.il, found by package_search, cached a month in `streets.json`). Report line ✏️. The app's `storeAddr()` does the number/prefix part too.
- `hours.json` (since 22 Dec): branch opening hours, **edited by hand only** (from Tal's screenshots / branch lists). No workflow writes it — never regenerate or overwrite it. Key `"chain|storeId"` → `{h:[7 strings, Sun..Sat]}`; tokens: `HH:MM-HH:MM`, `-` closed, `24`, `''` unknown, `ש` closes 2h before Shabbat / opens after it, `כש` open until Shabbat. When adding hours: only add keys that are missing unless Tal says to replace. The app reads it from raw.githubusercontent (not the pinned jsDelivr copy), so a push is live without an app release.
- Reports: `report.txt`, `prices-report.txt`, `promos-report.txt` — check these after a run.

## Known issues (Dec 2026)
- Verify after the 21 Dec fix that every chain arrives (📁 lines in the israel run log), incl. Rami Levy, Osher Ad, Fresh Market (Super Haviv), Yohananof, Tiv Taam, Keshet, Stop Market, Polizer, Super Yuda, Dor Alon (AM:PM), Salach Dabach.
- Carrefour and Victory showed 1 branch on 20 Dec; the Israel run then got 167 Carrefour price files — check the branch count after the next catalog run.
- Victory branch hours need Victory's stores file to match ids.
- Not in the scraper library at all = can't be downloaded. Available but not used: Meshnat Yosef (candidate), Wolt Market, Yellow, Super-Pharm (removed by decision), Good Pharm.
- `simple.json` (22 Dec): specific simple names → exact barcodes. `store_prices()` adds each branch's median price for them under `"~name"` in the branch `g` (chain/brand `g` averages follow). The app prices such a name only from `~name` (missing if the store lacks it). Add names here as the simple-names list grows.
