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
  - The server's disk is small. Since 21 Dec: one chain at a time (`SALKAL_KEYS`), only yesterday's and today's files (`when_date`), `prune()` after each chain, 40 min cap per chain and day. On 20 Dec without this the disk filled (1000 old files per chain) and the last chains never downloaded.
- `collect.yml` — "עדכון קטלוג מוצרים". Job 1 downloads `dumps-il` from the newest successful israel.yml run (≤36 h), runs `collect.py` + `prices.py`, commits, publishes `ver.json`. Job 2 downloads `dumps-il` again and runs `promos.py`.
- Trigger manually with REST: `gh api -X POST repos/devshadowai-ui/salkal-data/actions/workflows/israel.yml/dispatches -f ref=main` (GraphQL is blocked, so `gh run`/`gh workflow` subcommands may fail; use `gh api`). Logs: `gh api repos/.../actions/jobs/<id>/logs`.

## Files
- `extras.py` — downloads with the `il-supermarket-scraper` library (`RUNNER` script in a subprocess), `IL_KEYS`/`WANTED` chain map, `prune()`, `local_sources()`, `local_promo_sources()`. Library enum names e.g. YAYNO_BITAN_AND_CARREFOUR (= Carrefour), VICTORY_NEW_SOURCE, FRESH_MARKET_AND_SUPER_DOSH, SHEFA_BARCART_ASHEM.
- `prices.py` — per-branch prices, national averages per store brand, `prices/index.json`, `prices/c/*.json`, `prices/bcp.json`; prefers local (Israel) files, falls back to online only for chains missing locally. `SUB_BRANDS`, `NOT_STORE`, `HIDDEN_BRANDS` **must match app.js** in salkal-app.
- `promos.py` — promos per branch (`promos/`), with regular price `rp` and saving `sv`; reads local PromoFull files first.
- `collect.py` — catalog + departments (`categories.json`, `words.json`).
- Reports: `report.txt`, `prices-report.txt`, `promos-report.txt` — check these after a run.

## Known issues (Dec 2026)
- Verify after the 21 Dec fix that every chain arrives (📁 lines in the israel run log), incl. Rami Levy, Osher Ad, Fresh Market (Super Haviv), Yohananof, Tiv Taam, Keshet, Stop Market, Polizer, Super Yuda, Dor Alon (AM:PM), Salach Dabach.
- Carrefour and Victory showed 1 branch on 20 Dec; the Israel run then got 167 Carrefour price files — check the branch count after the next catalog run.
- Victory branch hours need Victory's stores file to match ids.
- Not in the scraper library at all = can't be downloaded. Available but not used: Meshnat Yosef (candidate), Wolt Market, Yellow, Super-Pharm (removed by decision), Good Pharm.
