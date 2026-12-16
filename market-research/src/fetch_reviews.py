"""Fetch reviews for competitor Etsy shops."""

from __future__ import annotations

import logging
from dataclasses import dataclass
from typing import Any

from src.etsy_client import EtsyClient, EtsyClientError

logger = logging.getLogger(__name__)

# Which endpoint produced a shop's reviews; stored with its bookmark.
SOURCE_SHOP = "shop"
SOURCE_LISTINGS = "listings"


@dataclass(frozen=True)
class ShopFetchResult:
    """Reviews for one shop, whether every request succeeded, and their source."""

    reviews: list[dict[str, Any]]
    complete: bool
    source: str


def _normalize_review(
    review: dict[str, Any],
    *,
    shop_name: str,
    shop_id: int,
    listing_id: int | None = None,
) -> dict[str, Any]:
    return {
        "transaction_id": review.get("transaction_id"),
        "shop_name": shop_name,
        "shop_id": shop_id,
        "listing_id": listing_id or review.get("listing_id"),
        "rating": review.get("rating"),
        "review_text": review.get("review") or review.get("review_text") or "",
        "created_timestamp": review.get("created_timestamp")
        or review.get("create_timestamp"),
        "reviewer": review.get("buyer_user_id") or review.get("user_id"),
    }


def fetch_reviews_for_shop(
    client: EtsyClient,
    shop_name: str,
    *,
    shop: dict[str, Any] | None = None,
    min_created: int | None = None,
    trust_empty_shop_reviews: bool = False,
) -> ShopFetchResult:
    """Fetch one shop's reviews, preferring the single shop-level endpoint.

    An empty shop-level result is ambiguous: some shops only expose reviews
    per listing. It is taken as "no new reviews" only when
    ``trust_empty_shop_reviews`` is set, i.e. the caller knows this shop's
    bookmark came from the shop-level endpoint. Otherwise it falls back to
    fetching every active listing.
    """
    if shop is None:
        shop = client.find_shop_by_name(shop_name)
    shop_id = shop["shop_id"]
    logger.info("Resolved shop %s -> shop_id %s", shop_name, shop_id)

    reviews = _try_shop_reviews(
        client,
        shop_name,
        shop_id,
        min_created=min_created,
        trust_empty=trust_empty_shop_reviews,
    )
    if reviews is not None:
        return ShopFetchResult(reviews, complete=True, source=SOURCE_SHOP)

    logger.info(
        "Shop-level reviews unavailable for %s, falling back to per-listing fetch",
        shop_name,
    )
    return _fetch_listing_reviews(
        client, shop_name, shop_id, min_created=min_created
    )


def _try_shop_reviews(
    client: EtsyClient,
    shop_name: str,
    shop_id: int,
    *,
    min_created: int | None = None,
    trust_empty: bool = False,
) -> list[dict[str, Any]] | None:
    try:
        raw = client.get_shop_reviews(shop_id, min_created=min_created)
    except EtsyClientError as exc:
        logger.warning("Shop-level reviews failed for %s: %s", shop_name, exc)
        return None

    if not raw and not trust_empty:
        return None

    logger.info("Fetched %s shop-level reviews for %s", len(raw), shop_name)
    return [
        _normalize_review(r, shop_name=shop_name, shop_id=shop_id) for r in raw
    ]


def _fetch_listing_reviews(
    client: EtsyClient,
    shop_name: str,
    shop_id: int,
    *,
    min_created: int | None = None,
) -> ShopFetchResult:
    listings = client.get_active_listings(shop_id)
    logger.info("Found %s active listings for %s", len(listings), shop_name)

    all_reviews: list[dict[str, Any]] = []
    complete = True
    for listing in listings:
        listing_id = listing["listing_id"]
        try:
            raw = client.get_listing_reviews(listing_id, min_created=min_created)
        except EtsyClientError as exc:
            logger.warning(
                "Failed to fetch reviews for listing %s: %s", listing_id, exc
            )
            complete = False
            continue

        for review in raw:
            all_reviews.append(
                _normalize_review(
                    review,
                    shop_name=shop_name,
                    shop_id=shop_id,
                    listing_id=listing_id,
                )
            )

    logger.info("Fetched %s total reviews for %s", len(all_reviews), shop_name)
    return ShopFetchResult(all_reviews, complete=complete, source=SOURCE_LISTINGS)
