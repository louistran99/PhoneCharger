"""CSV export for Etsy review data."""

from __future__ import annotations

import csv
import os
from pathlib import Path
from typing import Any

from src.state import save_state

FIELDNAMES = [
    "transaction_id",
    "shop_name",
    "shop_id",
    "listing_id",
    "rating",
    "review_text",
    "created_timestamp",
    "reviewer",
]


def review_key(review: dict[str, Any]) -> tuple:
    tid = review.get("transaction_id")
    if tid not in (None, ""):
        return ("tx", str(tid))
    return (
        "composite",
        str(review.get("shop_id") or ""),
        str(review.get("listing_id") or ""),
        str(review.get("created_timestamp") or ""),
        str(review.get("reviewer") or ""),
    )


def merge_reviews(
    existing: list[dict[str, Any]], new: list[dict[str, Any]]
) -> list[dict[str, Any]]:
    seen: set[tuple] = set()
    merged: list[dict[str, Any]] = []
    for review in existing + new:
        key = review_key(review)
        if key in seen:
            continue
        seen.add(key)
        merged.append(review)
    return merged


def read_reviews_csv(path: Path) -> list[dict[str, Any]]:
    if not path.exists():
        return []
    with path.open(newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def write_reviews_csv(reviews: list[dict], output_path: Path) -> None:
    output_path.parent.mkdir(parents=True, exist_ok=True)
    tmp = output_path.with_name(output_path.name + ".tmp")
    with tmp.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=FIELDNAMES, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(reviews)
    os.replace(tmp, output_path)


def commit_results(
    reviews: list[dict[str, Any]],
    csv_path: Path,
    state: dict[str, Any],
    state_path: Path,
) -> None:
    """Write CSV first, then bookmarks. Do not checkpoint if export fails."""
    write_reviews_csv(reviews, csv_path)
    save_state(state, state_path)
