#!/usr/bin/env python3
"""CLI entry point for fetching Etsy competitor reviews."""

from __future__ import annotations

import argparse
import logging
import sys
from pathlib import Path

import yaml
from dotenv import load_dotenv

sys.path.insert(0, str(Path(__file__).resolve().parent))

from src.etsy_client import EtsyClient, EtsyClientError
from src.export import write_reviews_csv
from src.fetch_reviews import fetch_reviews_for_shop

DEFAULT_OUTPUT = Path(__file__).parent / "output" / "reviews.csv"


def _load_shop_names(config_path: Path | None, cli_names: list[str]) -> list[str]:
    names = list(cli_names)
    if config_path:
        with config_path.open(encoding="utf-8") as f:
            data = yaml.safe_load(f) or {}
        for entry in data.get("shops", []):
            if isinstance(entry, str):
                names.append(entry)
            elif isinstance(entry, dict) and "name" in entry:
                names.append(entry["name"])
    if not names:
        raise SystemExit("No shop names provided. Use --shop-name or --config.")
    return names


def main() -> None:
    load_dotenv()

    parser = argparse.ArgumentParser(
        description="Fetch Etsy competitor reviews for market research."
    )
    parser.add_argument(
        "--config",
        type=Path,
        help="Path to shops.yaml config file",
    )
    parser.add_argument(
        "--shop-name",
        action="append",
        default=[],
        dest="shop_names",
        help="Etsy shop name (repeatable)",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=DEFAULT_OUTPUT,
        help=f"Output CSV path (default: {DEFAULT_OUTPUT})",
    )
    parser.add_argument(
        "-v",
        "--verbose",
        action="store_true",
        help="Enable debug logging",
    )
    args = parser.parse_args()

    logging.basicConfig(
        level=logging.DEBUG if args.verbose else logging.INFO,
        format="%(levelname)s: %(message)s",
    )

    shop_names = _load_shop_names(args.config, args.shop_names)
    client = EtsyClient()

    all_reviews: list[dict] = []
    for shop_name in shop_names:
        try:
            reviews = fetch_reviews_for_shop(client, shop_name)
            all_reviews.extend(reviews)
        except EtsyClientError as exc:
            logging.error("Failed to fetch reviews for %s: %s", shop_name, exc)
            sys.exit(1)

    write_reviews_csv(all_reviews, args.output)
    logging.info("Wrote %s reviews to %s", len(all_reviews), args.output)


if __name__ == "__main__":
    main()
