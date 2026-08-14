# Etsy Market Research Tool

A personal, read-only research tool for analyzing publicly available Etsy listing and review data.

## What this does

This script pulls publicly visible data from Etsy's Open API v3 — active listings and customer reviews for specified shops — to analyze market trends such as:

- Customer sentiment across product categories
- Review volume and rating trends over time
- Pricing patterns within a market niche

## What this does NOT do

- No access to any shop's private data (orders, inventory levels, financials)
- No posting, listing, or account actions of any kind — read-only
- No automated purchasing
- No storage or redistribution of personal buyer information beyond what Etsy already displays publicly (e.g. reviewer usernames as shown on listings)

## How it works

1. Resolves a target shop name to its Etsy shop ID
2. Tries shop-level reviews; falls back to active listings + per-listing reviews
3. Aggregates results into a local CSV for personal analysis

## Requirements

- Python 3.10+
- An approved Etsy Personal App (see [Etsy's developer docs](https://developers.etsy.com/))

## Quick start

See **[market-research/HOW_TO_USE.md](market-research/HOW_TO_USE.md)** for full setup: virtual environment, OAuth, GitHub Secrets, and CI scheduling.

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r market-research/requirements.txt
python market-research/main.py --config market-research/config/shops.yaml
```

Output is written to `market-research/output/reviews.csv`.

## Status

Personal project, not for commercial distribution.
