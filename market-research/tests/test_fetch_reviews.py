from __future__ import annotations

from src.fetch_reviews import SOURCE_LISTINGS, SOURCE_SHOP, fetch_reviews_for_shop
from tests.fakes import FakeEtsyClient

SHOP = "FootnoteAccessories"
SHOP_ID = 1
SHOP_ENTRY = {"shop_id": SHOP_ID, "shop_name": SHOP}
SHOPS = {SHOP: SHOP_ENTRY}


def _review(transaction_id: int, ts: int, listing_id: int = 100) -> dict:
    return {
        "transaction_id": transaction_id,
        "listing_id": listing_id,
        "rating": 5,
        "review": f"review-{transaction_id}",
        "created_timestamp": ts,
        "buyer_user_id": 9,
    }


def _client(**kwargs: object) -> FakeEtsyClient:
    return FakeEtsyClient(
        SHOPS,
        {SHOP_ID: [_review(1, 1000)]},
        listings_by_shop_id={SHOP_ID: [{"listing_id": 100}, {"listing_id": 200}]},
        reviews_by_listing_id={100: [_review(1, 1000, listing_id=100)]},
        **kwargs,
    )


def test_trusted_empty_shop_reviews_skip_listing_fan_out() -> None:
    client = _client()

    result = fetch_reviews_for_shop(
        client,
        SHOP,
        shop=SHOP_ENTRY,
        min_created=5000,
        trust_empty_shop_reviews=True,
    )

    assert result.reviews == []
    assert result.complete is True
    assert result.source == SOURCE_SHOP
    assert client.min_created_calls == [5000]
    assert client.active_listings_calls == []
    assert client.listing_min_created_calls == []
    assert client.request_count == 1


def test_untrusted_empty_shop_reviews_fall_back_to_listings_with_bookmark() -> None:
    client = _client()

    result = fetch_reviews_for_shop(client, SHOP, shop=SHOP_ENTRY, min_created=5000)

    assert client.active_listings_calls == [SHOP_ID]
    assert client.listing_min_created_calls == [(100, 5000), (200, 5000)]
    assert result.reviews == []
    assert result.source == SOURCE_LISTINGS


def test_non_empty_shop_reviews_report_shop_source() -> None:
    client = _client()

    result = fetch_reviews_for_shop(client, SHOP, shop=SHOP_ENTRY, min_created=None)

    assert [r["transaction_id"] for r in result.reviews] == [1]
    assert result.source == SOURCE_SHOP
    assert client.active_listings_calls == []


def test_full_fetch_with_empty_shop_reviews_falls_back_to_listings() -> None:
    client = FakeEtsyClient(
        SHOPS,
        {SHOP_ID: []},
        listings_by_shop_id={SHOP_ID: [{"listing_id": 100}]},
        reviews_by_listing_id={100: [_review(1, 1000, listing_id=100)]},
    )

    result = fetch_reviews_for_shop(client, SHOP, shop=SHOP_ENTRY, min_created=None)

    assert client.active_listings_calls == [SHOP_ID]
    assert client.listing_min_created_calls == [(100, None)]
    assert [r["transaction_id"] for r in result.reviews] == [1]
    assert result.complete is True
    assert result.source == SOURCE_LISTINGS


def test_shop_reviews_error_falls_back_even_when_empty_is_trusted() -> None:
    client = _client(shop_reviews_error=True)

    result = fetch_reviews_for_shop(
        client,
        SHOP,
        shop=SHOP_ENTRY,
        min_created=1000,
        trust_empty_shop_reviews=True,
    )

    assert client.active_listings_calls == [SHOP_ID]
    assert client.listing_min_created_calls == [(100, 1000), (200, 1000)]
    assert [r["transaction_id"] for r in result.reviews] == [1]
    assert result.complete is True
