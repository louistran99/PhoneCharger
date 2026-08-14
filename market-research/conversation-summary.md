# Conversation Summary — Aug 9, 2026

## Project: Etsy competitor review research tool

- Goal: download customer reviews from other (competitor) Etsy shops for market research, using Etsy's Open API v3 (per-listing reviews endpoint; no shop-wide bulk endpoint exists).
- Plan: resolve competitor shop name → shop ID → active listings → loop reviews per listing → export to CSV.
- Stack decisions made: **Python** (over Node — sync/pandas fits this workload better than async since Etsy's rate limit, not local throughput, is the bottleneck), hosted on **GitHub**, scheduled via **GitHub Actions** (cron trigger), editor: **VS Code**.
- Repo created: `github.com/louistran99/PhoneCharger` (now public, so its README can serve as the required "Website URL" on the Etsy app registration form).
- README.md already drafted and pushed — describes the tool as read-only market research (buyer-side), explicitly not seller tools/account actions.
- In progress: registering an Etsy "Personal App" (app name: "Phone Charger") to get an API key — description field and "Buyer Tools" checkbox guidance already given.
- Not yet done: the actual `main.py` script, `requirements.txt`, and the GitHub Actions workflow YAML (cron + secrets for the API key) — offered but not yet built.
- Reminder flagged: once the API key exists, keep it out of the public repo via `.gitignore`/GitHub Secrets.

## Separate idea: USB-C retractable charger station (hardware)

- Wants a charging station where the USB-C connector retracts after being released.
- Discussed two mechanisms:
  1. Spring-loaded cable reel/spool — the practical, easily-sourced option (bare reel mechanisms on AliExpress/Alibaba, or gut a consumer retractable charger for its reel module).
  2. Push-push spring plunger where the connector itself slides into the housing — exists but mostly custom-engineered, not an off-the-shelf part.
- Noted limitation: slip-ring reels handle power + USB-C PD negotiation (CC lines) fine, but not high-speed data lines.
- No decision made yet on which mechanism to pursue.

## Reference details covered in this conversation

- Etsy API: registration required, reviews only fetchable per-listing (not bulk by shop), rate limits apply, scraping tools violate Etsy's Terms of Service — official API is the compliant route.
- GitHub is owned by Microsoft (acquired 2018); GitLab is an independent public company (NASDAQ: GTLB). VS Code is also a Microsoft product.
- Download links: code.visualstudio.com (VS Code), cursor.com (Cursor).
- How to make a GitHub repo public: Settings → Danger Zone → Change visibility → Change to public.
