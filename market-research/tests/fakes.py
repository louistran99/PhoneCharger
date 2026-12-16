from __future__ import annotations

from typing import Any

from src.etsy_client import EtsyClientError


def _at_or_after(
    reviews: list[dict[str, Any]], min_created: int | None
) -> list[dict[str, Any]]:
    if min_created is None:
        return list(reviews)
    return [
        review
        for review in reviews
        if int(review.get("created_timestamp") or review.get("create_timestamp") or 0)
        >= min_created
    ]


class FakeEtsyClient:
    """In-memory Etsy client for unit tests. Does not call the network."""

    def __init__(
        self,
        shops: dict[str, dict[str, Any]],
        reviews_by_shop_id: dict[int, list[dict[str, Any]]] | None = None,
        *,
        listings_by_shop_id: dict[int, list[dict[str, Any]]] | None = None,
        reviews_by_listing_id: dict[int, list[dict[str, Any]]] | None = None,
        listing_errors: set[int] | None = None,
        shop_reviews_error: bool = False,
    ) -> None:
        self.shops = shops
        self.reviews_by_shop_id = reviews_by_shop_id or {}
        self.listings_by_shop_id = listings_by_shop_id or {}
        self.reviews_by_listing_id = reviews_by_listing_id or {}
        self.listing_errors = set(listing_errors or ())
        self.shop_reviews_error = shop_reviews_error
        self.min_created_calls: list[int | None] = []
        self.listing_min_created_calls: list[tuple[int, int | None]] = []
        self.active_listings_calls: list[int] = []
        self.request_count = 0

    def find_shop_by_name(self, shop_name: str) -> dict[str, Any]:
        self.request_count += 1
        if shop_name not in self.shops:
            raise EtsyClientError(f"No shop found for name: {shop_name}")
        return self.shops[shop_name]

    def get_shop_reviews(
        self, shop_id: int, *, min_created: int | None = None
    ) -> list[dict[str, Any]]:
        self.request_count += 1
        self.min_created_calls.append(min_created)
        if self.shop_reviews_error:
            raise EtsyClientError(f"shop reviews unavailable for {shop_id}")
        return _at_or_after(self.reviews_by_shop_id.get(shop_id, []), min_created)

    def get_active_listings(self, shop_id: int) -> list[dict[str, Any]]:
        self.request_count += 1
        self.active_listings_calls.append(shop_id)
        return list(self.listings_by_shop_id.get(shop_id, []))

    def get_listing_reviews(
        self, listing_id: int, *, min_created: int | None = None
    ) -> list[dict[str, Any]]:
        self.request_count += 1
        self.listing_min_created_calls.append((listing_id, min_created))
        if listing_id in self.listing_errors:
            raise EtsyClientError(f"Failed to fetch reviews for listing {listing_id}")
        return _at_or_after(self.reviews_by_listing_id.get(listing_id, []), min_created)
