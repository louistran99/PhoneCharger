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
2. Fetches the shop's active listings via `GET /v3/application/shops/{shop_id}/listings/active`
3. Fetches reviews per listing via `GET /v3/application/listings/{listing_id}/reviews`
4. Aggregates results into a local CSV for personal analysis

## Requirements

- Python 3.10+
- An Etsy API key (see [Etsy's developer docs](https://developers.etsy.com/))

## Usage

```bash
pip install -r requirements.txt
python main.py --shop-name <etsy_shop_name>
```

Output is written to `output/reviews.csv`.

## Status

Personal project, not for commercial distribution.
