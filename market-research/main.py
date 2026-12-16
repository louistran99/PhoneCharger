#!/usr/bin/env python3
"""CLI entry point for fetching Etsy competitor reviews."""

from __future__ import annotations

import argparse
import logging
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from dotenv import load_dotenv

sys.path.insert(0, str(Path(__file__).resolve().parent))

from src.config import DEFAULT_SHOPS_YAML, load_shop_names, resolve_config_path
from src.etsy_client import EtsyClient, EtsyClientError
from src.export import commit_results, merge_reviews, read_reviews_csv
from src.fetch_reviews import SOURCE_SHOP, fetch_reviews_for_shop
from src.state import bookmark_source, load_state, merge_bookmarks, min_created_for
from src.validate import exit_code, validate_shops

DEFAULT_OUTPUT = Path(__file__).parent / "output" / "reviews.csv"

logger = logging.getLogger(__name__)


def _format_bookmark(value: Any) -> str:
    if value is None or value == "":
        return "none"
    ts = int(value)
    iso = datetime.fromtimestamp(ts, tz=timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    return f"{ts} ({iso})"


def _log_fetch_mode(
    shop_name: str, since: str, min_created: int | None, source: str | None
) -> None:
    if since == "all":
        logger.info("Shop %s: since=all, full fetch", shop_name)
    elif min_created is None:
        logger.info("Shop %s: since=last, no bookmark, full fetch", shop_name)
    else:
        logger.info(
            "Shop %s: since=last min_created=%s source=%s",
            shop_name,
            _format_bookmark(min_created),
            source or "unknown",
        )


def _bookmark(state: dict[str, Any], shop_name: str) -> Any:
    return (state.get("shops") or {}).get(shop_name, {}).get("max_created_timestamp")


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
    fetched_sources: dict[str, str] = {}
    # shop name -> (API calls made, reviews returned) for the end-of-run summary.
    stats: dict[str, tuple[int, int]] = {}

    for entry in valid:
        shop_name = entry["name"]
        min_created = min_created_for(state, shop_name, since)
        source = bookmark_source(state, shop_name)
        _log_fetch_mode(shop_name, since, min_created, source)
        calls_before = client.request_count
        try:
            result = fetch_reviews_for_shop(
                client,
                shop_name,
                shop=entry["shop"],
                min_created=min_created,
                trust_empty_shop_reviews=(
                    min_created is not None and source == SOURCE_SHOP
                ),
            )
        except EtsyClientError as exc:
            logger.error("Failed to fetch reviews for %s: %s", shop_name, exc)
            fetch_errors.append(shop_name)
            stats[shop_name] = (client.request_count - calls_before, 0)
            continue
        stats[shop_name] = (client.request_count - calls_before, len(result.reviews))
        fetched.extend(result.reviews)
        if result.complete:
            fetched_sources[shop_name] = result.source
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

    new_state = merge_bookmarks(state, to_write, fetched_sources)
    commit_results(to_write, output_path, new_state, state_path)
    logger.info("Wrote %s reviews to %s", len(to_write), output_path)

    for shop_name, (calls, review_count) in stats.items():
        logger.info(
            "Shop %s: %s API calls, %s reviews, bookmark %s -> %s",
            shop_name,
            calls,
            review_count,
            _format_bookmark(_bookmark(state, shop_name)),
            _format_bookmark(_bookmark(new_state, shop_name)),
        )

    if invalid:
        logger.error(
            "Finished with %s invalid shop name(s). Fix or remove: %s",
            len(invalid),
            ", ".join(name for name, _ in invalid),
        )

    return exit_code(valid=valid, invalid=invalid, fetch_errors=fetch_errors)


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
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
        "--state",
        type=Path,
        default=None,
        help="Bookmark file for --since last (default: state.json next to --output)",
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
    args = parser.parse_args(argv)
    if args.state is None:
        args.state = args.output.parent / "state.json"
    return args


def main() -> None:
    load_dotenv()
    args = parse_args()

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
        args.state,
        args.since,
        config_hint=hint,
    )
    raise SystemExit(code)


if __name__ == "__main__":
    main()
