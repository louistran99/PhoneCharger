# How to Use — Etsy Market Research Tool

Operational guide for local setup, OAuth, fetching reviews, and GitHub Actions scheduling.

## Prerequisites

- Python 3.10 or newer
- An approved Etsy Personal App ([Etsy Developer Portal](https://www.etsy.com/developers/your-apps))
- Git and access to this GitHub repo

## First-time local setup

From the repo root:

```bash
cd /path/to/PhoneCharger
python3 -m venv .venv
source .venv/bin/activate
pip install -r market-research/requirements.txt
```

In Cursor or VS Code, select the Python interpreter at `.venv/bin/python`.

## Etsy credentials

In the [Etsy Developer Portal](https://www.etsy.com/developers/your-apps), open your app and note:

| Value | Used for |
|-------|----------|
| **Keystring** | `ETSY_CLIENT_ID` and the first part of `ETSY_API_KEY` |
| **Shared secret** | Second part of `ETSY_API_KEY` |

Format for `ETSY_API_KEY`:

```
{keystring}:{shared_secret}
```

Example:

```
ETSY_API_KEY=1aa2bb33c44d55eeeeee6fff:a1b2c3d4e5
ETSY_CLIENT_ID=1aa2bb33c44d55eeeeee6fff
```

## One-time OAuth setup

Review endpoints require an OAuth access token. You authorize once locally; the refresh token is reused by CI.

### 1. Register a redirect URI

In your Etsy app settings, add:

```
http://localhost:8080/callback
```

### 2. Create a local `.env` file

In the repo root (gitignored):

```bash
cp market-research/.env.example .env
```

Edit `.env` with your keystring, shared secret, and client ID.

### 3. Run the OAuth script

```bash
source .venv/bin/activate
python market-research/scripts/oauth_setup.py
```

This opens a browser for Etsy authorization. After you approve, the script writes `ETSY_REFRESH_TOKEN` to `.env`.

### 4. Add secrets to GitHub

In the repo: **Settings → Secrets and variables → Actions → New repository secret**

| Secret | Value |
|--------|-------|
| `ETSY_API_KEY` | `keystring:shared_secret` |
| `ETSY_CLIENT_ID` | keystring only |
| `ETSY_REFRESH_TOKEN` | from `.env` after OAuth setup |

## Configure target shops

[config/shops.yaml](config/shops.yaml) is the committed list used by GitHub Actions.

Locally, the first run copies that file to **`config/shops.local.yaml`** (gitignored). Edit the local copy; do not commit it.

```yaml
shops:
  - name: CompetitorShop1
  - name: CompetitorShop2
```

Use the shop name as it appears in the Etsy URL (e.g. `https://www.etsy.com/shop/ShopName` → `ShopName`).

Invalid names are logged and skipped. Valid shops are still fetched and written to CSV. The process exits `1` if any name is invalid so the typo is not silent. Exit `0` only when every configured shop resolves.

## Run locally

```bash
source .venv/bin/activate
python market-research/main.py
```

That uses `config/shops.local.yaml` (created from `shops.yaml` on first run). Or pass an explicit config / shop names:

```bash
python market-research/main.py --config market-research/config/shops.yaml
python market-research/main.py --shop-name CompetitorShop1 --shop-name CompetitorShop2
```

### Incremental vs full fetch

| Flag | Behavior |
|------|----------|
| `--since last` (default) | Only reviews at or after the per-shop bookmark in the state file. Merges into the existing CSV and drops duplicates. |
| `--since all` | Ignore bookmarks, re-download all reviews, overwrite the CSV. |
| `--state PATH` | Bookmark file to read and update. Defaults to `state.json` next to `--output` (`output/state.json`, gitignored). |

First run has no bookmark, so it behaves like a full fetch and then saves `state.json`.

Each run logs every Etsy API call (method, path, query params, status). For each shop it also logs the fetch mode (`since=last min_created=…` or `full fetch`), and a closing summary: API calls made, reviews returned, and how the bookmark moved.

Output is written to `market-research/output/reviews.csv`.

## Tests

```bash
source .venv/bin/activate
pytest market-research/tests
```

Uses a mocked Etsy client (no live API calls).

## GitHub Actions

### Manual test (workflow_dispatch)

1. Ensure GitHub Secrets are configured (see above).
2. Go to **Actions → Fetch Etsy Reviews → Run workflow**.
3. Leave **since** at `last`, or pick `all` to re-fetch every review and reset the bookmarks.
4. When the job completes, download the `reviews-<run id>` artifact for the CSV.

### Incremental fetch in CI

CI runs `--since last` against `market-research/state/state.json` on the [`state`](https://github.com/louistran99/PhoneCharger/blob/state/market-research/state/state.json) branch. `main` stays pull-request-only, so the daily job never pushes bookmarks there.

Create the branch once from current `main` before the first run of this workflow:

```bash
git fetch origin main
git push origin origin/main:refs/heads/state
```

- The job checks out the triggering ref for code, then overwrites the runner's working copy of `state.json` with the file from `origin/state`. After a successful artifact upload, it commits the updated bookmarks to `state` as `github-actions[bot]`. If the upload fails, the bookmarks are not committed, so the next run fetches those reviews again instead of skipping them. If no bookmark moved, nothing is committed. The job also commits after a partial failure, because bookmarks only advance for shops whose fetch completed. A `workflow_dispatch` from a branch other than `main` can fetch and upload, but it does not update `state`.
- The copy of [`state/state.json`](state/state.json) on `main` is only a seed. Live CI bookmarks are the ones on `state`.
- Each bookmark records which endpoint produced it (`"source": "shop"` or `"listings"`). An empty shop-level response counts as "no new reviews" only when the source is `shop`. Otherwise, including old bookmarks with no source, the run still checks every listing, so shops whose reviews only appear per listing are never skipped.
- Each run's artifact holds **only the reviews that run fetched**, not the full history. The first run with empty bookmarks, or any `since=all` run, is a full baseline. Artifacts expire after the repository's retention period (90 days by default), so download a baseline you want to keep.
- To check that a run was incremental, open its log: every shop should show `since=last min_created=…`, and every `GET /shops/<id>/reviews` line should carry `min_created`.
- Local runs use the gitignored `output/state.json` and never touch the committed file.

### Daily schedule

The workflow runs automatically at **12:00 UTC** daily once enabled on the default branch. Scheduled runs can be delayed during high GitHub load.

## Security

- Never commit `.env` or paste real keys into source files. `.env.example` holds placeholders only.
- Secrets are read from environment variables only.
- Every pull request and push to `main` runs a [gitleaks](https://github.com/gitleaks/gitleaks) scan over the full git history (`.github/workflows/secret-scan.yml`, rules in `.gitleaks.toml`). To catch a leak before it is committed, install the local hook once: `pip install pre-commit && pre-commit install`.
- Keep browser profiles, invoices, chat exports and other personal files out of the repo folder. `.gitignore` covers the known ones (`.chrome-tmp/`, `Invoices/`, `conversation-export-*.md`, `*.zip`); check `git status` before `git add .`.
- The script does not log headers, tokens, or full API request objects.
- CSV output contains review data only — no credentials.
- If a secret is ever committed: rotate it in the Etsy Developer Portal immediately and update GitHub Secrets. Then remove it from the file, and add the finding's fingerprint (from the scan log) to `.gitleaksignore` with a note saying it was rotated, so the old commit stops failing the scan.

## Troubleshooting

| Error | Likely cause | Fix |
|-------|--------------|-----|
| **401 Unauthorized** | Invalid or expired access token | Re-run OAuth setup; check `ETSY_REFRESH_TOKEN` |
| **403 Forbidden** | Missing OAuth scope or endpoint restriction | Re-run OAuth; shop-level reviews may be restricted — tool falls back to per-listing fetch |
| **Invalid shop '…': No shop found** | Shop name does not match Etsy | Fix the name in `shops.local.yaml` (local) or `shops.yaml` (CI), or remove it |
| **404 Not Found** | Wrong shop name or listing ID | Verify shop name in `shops.yaml` / `shops.local.yaml` |
| **429 Too Many Requests** | Rate limit hit | Script retries automatically; reduce shop count or wait |
| **Refresh token expired** | Token older than ~90 days | Re-run `oauth_setup.py` and update GitHub Secrets |

### Rate limits

Etsy uses a sliding 24-hour window. Response headers include:

- `x-remaining-today` — calls left in the current window
- `x-remaining-this-second` — calls left this second
- `retry-after` — seconds to wait after a 429

### Which review endpoint is used?

The tool tries shop-level reviews first (`GET /shops/{shop_id}/reviews`). If that returns 403 or empty results, it falls back to fetching active listings and reviews per listing.
