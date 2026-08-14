"""CSV export for Etsy review data."""

from __future__ import annotations

import csv
from pathlib import Path

FIELDNAMES = [
    "shop_name",
    "shop_id",
    "listing_id",
    "rating",
    "review_text",
    "created_timestamp",
    "reviewer",
]


def write_reviews_csv(reviews: list[dict], output_path: Path) -> None:
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with output_path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=FIELDNAMES, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(reviews)
