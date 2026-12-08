#!/usr/bin/env python3
"""CLI entry point for fetching Etsy competitor reviews."""

from __future__ import annotations

import argparse
import logging
import sys
from pathlib import Path
from typing import Any

from dotenv import load_dotenv

sys.path.insert(0, str(Path(__file__).resolve().parent))

from src.config import DEFAULT_SHOPS_YAML, load_shop_names, resolve_config_path
from src.etsy_client import EtsyClient, EtsyClientError
from src.export import commit_results, merge_reviews, read_reviews_csv
from src.fetch_reviews import fetch_reviews_for_shop
from src.state import load_state, merge_bookmarks, min_created_for
from src.validate import exit_code, validate_shops

DEFAULT_OUTPUT = Path(__file__).parent / "output" / "reviews.csv"

logger = logging.getLogger(__name__)


def run(
    shop_names: list[str],
    client: Any,
    output_path: Path,
    state_path: Path,
    since: str,
    config_hint: str = "shops.yaml",
) -> int:
    """Validate shops, fetch reviews, persist CSV then bookmarks. Returns exit code."""
    valid, invalid = validate_shops(client, shop_names)
    for name, message in invalid:
        logger.error(
            "Invalid shop '%s': %s Fix the name or remove it from %s.",
            name,
            message,
            config_hint,
        )

    if not valid:
        logger.error("No valid shops to fetch. Fix or remove the invalid names.")
        return exit_code(valid=valid, invalid=invalid)

    state = load_state(state_path)
    fetched: list[dict[str, Any]] = []
    fetch_errors: list[str] = []
    fetched_names: list[str] = []

    for entry in valid:
        shop_name = entry["name"]
        min_created = min_created_for(state, shop_name, since)
        try:
            result = fetch_reviews_for_shop(
                client,
                shop_name,
                shop=entry["shop"],
                min_created=min_created,
            )
        except EtsyClientError as exc:
            logger.error("Failed to fetch reviews for %s: %s", shop_name, exc)
            fetch_errors.append(shop_name)
            continue
        fetched.extend(result.reviews)
        if result.complete:
            fetched_names.append(shop_name)
        else:
            logger.error(
                "Incomplete review fetch for %s; leaving its bookmark unchanged.",
                shop_name,
            )
            fetch_errors.append(shop_name)

    existing = read_reviews_csv(output_path)
    if since == "all" and not fetch_errors:
        to_write = fetched
    else:
        to_write = merge_reviews(existing, fetched)

    new_state = merge_bookmarks(state, to_write, fetched_names)
    commit_results(to_write, output_path, new_state, state_path)
    logger.info("Wrote %s reviews to %s", len(to_write), output_path)

    if invalid:
        logger.error(
            "Finished with %s invalid shop name(s). Fix or remove: %s",
            len(invalid),
            ", ".join(name for name, _ in invalid),
        )

    return exit_code(valid=valid, invalid=invalid, fetch_errors=fetch_errors)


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
        "--since",
        choices=("last", "all"),
        default="last",
        help="Fetch only reviews since the last bookmark (default) or all reviews",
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

    config_path = args.config
    if config_path is None and not args.shop_names:
        config_path = DEFAULT_SHOPS_YAML

    resolved = resolve_config_path(config_path)
    shop_names = load_shop_names(resolved, args.shop_names)
    hint = str(resolved) if resolved is not None else "the shop list"
    code = run(
        shop_names,
        EtsyClient(),
        args.output,
        args.output.parent / "state.json",
        args.since,
        config_hint=hint,
    )
    raise SystemExit(code)


if __name__ == "__main__":
    main()
