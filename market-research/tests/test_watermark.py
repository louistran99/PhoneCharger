from __future__ import annotations

import logging
from pathlib import Path

import pytest

from src.export import commit_results, merge_reviews, read_reviews_csv, review_key
from src.fetch_reviews import SOURCE_LISTINGS, SOURCE_SHOP
from src.state import load_state, merge_bookmarks, min_created_for, save_state
from tests.fakes import FakeEtsyClient

from main import run

SHOP = "FootnoteAccessories"
SHOP_ID = 1
SHOPS = {SHOP: {"shop_id": SHOP_ID, "shop_name": SHOP}}


def _review(transaction_id: int, ts: int, listing_id: int = 100) -> dict:
    return {
        "transaction_id": transaction_id,
        "listing_id": listing_id,
        "rating": 5,
        "review": f"review-{transaction_id}",
        "created_timestamp": ts,
        "buyer_user_id": 9,
    }


def test_no_state_since_last_has_no_min_created(tmp_path: Path) -> None:
    client = FakeEtsyClient(SHOPS, {SHOP_ID: [_review(1, 1000)]})
    run(
        [SHOP],
        client,
        tmp_path / "reviews.csv",
        tmp_path / "state.json",
        since="last",
    )
    assert client.min_created_calls == [None]


def test_existing_bookmark_since_last_is_inclusive(tmp_path: Path) -> None:
    state_path = tmp_path / "state.json"
    save_state(
        {"shops": {SHOP: {"max_created_timestamp": 1000}}},
        state_path,
    )
    client = FakeEtsyClient(
        SHOPS,
        {SHOP_ID: [_review(1, 1000), _review(2, 2000)]},
    )
    run([SHOP], client, tmp_path / "reviews.csv", state_path, since="last")
    assert client.min_created_calls == [1000]


def test_same_timestamp_reviews_fetched_then_deduped(tmp_path: Path) -> None:
    csv_path = tmp_path / "reviews.csv"
    state_path = tmp_path / "state.json"
    existing = {
        "transaction_id": "1",
        "shop_name": SHOP,
        "shop_id": str(SHOP_ID),
        "listing_id": "100",
        "rating": "5",
        "review_text": "review-1",
        "created_timestamp": "1000",
        "reviewer": "9",
    }
    from src.export import write_reviews_csv

    write_reviews_csv([existing], csv_path)
    save_state({"shops": {SHOP: {"max_created_timestamp": 1000}}}, state_path)

    client = FakeEtsyClient(
        SHOPS,
        {SHOP_ID: [_review(1, 1000), _review(2, 1000)]},
    )
    run([SHOP], client, csv_path, state_path, since="last")

    assert client.min_created_calls == [1000]
    rows = read_reviews_csv(csv_path)
    ids = {str(r["transaction_id"]) for r in rows}
    assert ids == {"1", "2"}


def test_since_all_ignores_bookmark(tmp_path: Path) -> None:
    state_path = tmp_path / "state.json"
    save_state({"shops": {SHOP: {"max_created_timestamp": 9999}}}, state_path)
    client = FakeEtsyClient(SHOPS, {SHOP_ID: [_review(1, 1000)]})
    run([SHOP], client, tmp_path / "reviews.csv", state_path, since="all")
    assert client.min_created_calls == [None]


def test_bookmark_saved_after_successful_csv_write(tmp_path: Path) -> None:
    csv_path = tmp_path / "reviews.csv"
    state_path = tmp_path / "state.json"
    client = FakeEtsyClient(SHOPS, {SHOP_ID: [_review(1, 1500)]})
    run([SHOP], client, csv_path, state_path, since="all")
    assert csv_path.exists()
    state = load_state(state_path)
    assert state["shops"][SHOP]["max_created_timestamp"] == 1500


def test_bookmark_not_saved_if_csv_write_fails(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    state_path = tmp_path / "state.json"
    csv_path = tmp_path / "reviews.csv"

    def boom(*_args: object, **_kwargs: object) -> None:
        raise OSError("disk full")

    monkeypatch.setattr("src.export.write_reviews_csv", boom)
    with pytest.raises(OSError, match="disk full"):
        commit_results(
            [{"shop_name": SHOP, "created_timestamp": 1500}],
            csv_path,
            {"shops": {SHOP: {"max_created_timestamp": 1500}}},
            state_path,
        )
    assert not state_path.exists()


def test_zero_new_reviews_leaves_watermark_unchanged(tmp_path: Path) -> None:
    csv_path = tmp_path / "reviews.csv"
    state_path = tmp_path / "state.json"
    from src.export import write_reviews_csv

    write_reviews_csv(
        [
            {
                "transaction_id": 1,
                "shop_name": SHOP,
                "shop_id": SHOP_ID,
                "listing_id": 100,
                "rating": 5,
                "review_text": "old",
                "created_timestamp": 1000,
                "reviewer": 9,
            }
        ],
        csv_path,
    )
    save_state({"shops": {SHOP: {"max_created_timestamp": 1000}}}, state_path)
    client = FakeEtsyClient(SHOPS, {SHOP_ID: [_review(1, 1000)]})
    run([SHOP], client, csv_path, state_path, since="last")
    state = load_state(state_path)
    assert state["shops"][SHOP]["max_created_timestamp"] == 1000


def test_since_last_merges_and_dedupes_by_transaction_id(tmp_path: Path) -> None:
    existing = [
        {
            "transaction_id": 1,
            "shop_name": SHOP,
            "shop_id": 1,
            "listing_id": 100,
            "created_timestamp": 1000,
            "reviewer": 9,
        }
    ]
    incoming = [
        {
            "transaction_id": 1,
            "shop_name": SHOP,
            "shop_id": 1,
            "listing_id": 100,
            "created_timestamp": 1000,
            "reviewer": 9,
        },
        {
            "transaction_id": 2,
            "shop_name": SHOP,
            "shop_id": 1,
            "listing_id": 101,
            "created_timestamp": 2000,
            "reviewer": 8,
        },
    ]
    merged = merge_reviews(existing, incoming)
    assert [review_key(r) for r in merged] == [("tx", "1"), ("tx", "2")]


def test_since_all_overwrites_csv(tmp_path: Path) -> None:
    csv_path = tmp_path / "reviews.csv"
    from src.export import write_reviews_csv

    write_reviews_csv(
        [
            {
                "transaction_id": 99,
                "shop_name": SHOP,
                "shop_id": SHOP_ID,
                "listing_id": 1,
                "rating": 1,
                "review_text": "stale",
                "created_timestamp": 1,
                "reviewer": 1,
            }
        ],
        csv_path,
    )
    client = FakeEtsyClient(SHOPS, {SHOP_ID: [_review(5, 5000)]})
    run([SHOP], client, csv_path, tmp_path / "state.json", since="all")
    rows = read_reviews_csv(csv_path)
    assert len(rows) == 1
    assert rows[0]["transaction_id"] == "5"


def test_min_created_for_helpers() -> None:
    assert min_created_for({"shops": {}}, SHOP, "last") is None
    assert min_created_for({"shops": {SHOP: {"max_created_timestamp": 42}}}, SHOP, "all") is None
    assert min_created_for({"shops": {SHOP: {"max_created_timestamp": 42}}}, SHOP, "last") == 42


def test_merge_bookmarks_skips_shops_with_no_timestamps() -> None:
    old = {"shops": {SHOP: {"max_created_timestamp": 1000}}}
    new = merge_bookmarks(old, [{"shop_name": SHOP}], {SHOP: "shop"})
    assert new["shops"][SHOP]["max_created_timestamp"] == 1000


def _listing_fallback_client(*, listing_errors: set[int] | None = None) -> FakeEtsyClient:
    """Shop-level reviews fail, so fetch walks listings 100 (ts 500) and 200 (ts 2000)."""
    return FakeEtsyClient(
        SHOPS,
        shop_reviews_error=True,
        listings_by_shop_id={
            SHOP_ID: [{"listing_id": 100}, {"listing_id": 200}],
        },
        reviews_by_listing_id={
            100: [_review(1, 500, listing_id=100)],
            200: [_review(2, 2000, listing_id=200)],
        },
        listing_errors=listing_errors,
    )


def test_partial_listing_failure_does_not_hide_older_reviews(tmp_path: Path) -> None:
    csv_path = tmp_path / "reviews.csv"
    state_path = tmp_path / "state.json"
    client = _listing_fallback_client(listing_errors={100})

    code = run([SHOP], client, csv_path, state_path, since="last")

    assert code == 1
    state = load_state(state_path)
    assert "max_created_timestamp" not in state["shops"].get(SHOP, {})
    assert {row["transaction_id"] for row in read_reviews_csv(csv_path)} == {"2"}

    client.listing_errors.clear()
    client.listing_min_created_calls.clear()
    code = run([SHOP], client, csv_path, state_path, since="last")

    assert code == 0
    assert client.listing_min_created_calls == [(100, None), (200, None)]
    assert {row["transaction_id"] for row in read_reviews_csv(csv_path)} == {"1", "2"}
    assert load_state(state_path)["shops"][SHOP]["max_created_timestamp"] == 2000


def test_partial_listing_failure_keeps_previous_bookmark(tmp_path: Path) -> None:
    csv_path = tmp_path / "reviews.csv"
    state_path = tmp_path / "state.json"
    from src.export import write_reviews_csv

    write_reviews_csv(
        [
            {
                "transaction_id": 9,
                "shop_name": SHOP,
                "shop_id": SHOP_ID,
                "listing_id": 200,
                "rating": 5,
                "review_text": "old",
                "created_timestamp": 400,
                "reviewer": 9,
            }
        ],
        csv_path,
    )
    save_state({"shops": {SHOP: {"max_created_timestamp": 400}}}, state_path)
    client = _listing_fallback_client(listing_errors={100})

    code = run([SHOP], client, csv_path, state_path, since="last")

    assert code == 1
    assert load_state(state_path)["shops"][SHOP]["max_created_timestamp"] == 400
    assert client.listing_min_created_calls == [(100, 400), (200, 400)]

    client.listing_errors.clear()
    client.listing_min_created_calls.clear()
    code = run([SHOP], client, csv_path, state_path, since="last")

    assert code == 0
    assert client.listing_min_created_calls == [(100, 400), (200, 400)]
    assert {row["transaction_id"] for row in read_reviews_csv(csv_path)} == {"9", "1", "2"}
    assert load_state(state_path)["shops"][SHOP]["max_created_timestamp"] == 2000


def test_complete_listing_fallback_advances_bookmark(tmp_path: Path) -> None:
    csv_path = tmp_path / "reviews.csv"
    state_path = tmp_path / "state.json"
    client = _listing_fallback_client()

    code = run([SHOP], client, csv_path, state_path, since="last")

    assert code == 0
    assert {row["transaction_id"] for row in read_reviews_csv(csv_path)} == {"1", "2"}
    assert load_state(state_path)["shops"][SHOP]["max_created_timestamp"] == 2000


def test_since_all_partial_listing_failure_keeps_prior_reviews(tmp_path: Path) -> None:
    csv_path = tmp_path / "reviews.csv"
    state_path = tmp_path / "state.json"
    from src.export import write_reviews_csv

    write_reviews_csv(
        [
            {
                "transaction_id": 1,
                "shop_name": SHOP,
                "shop_id": SHOP_ID,
                "listing_id": 100,
                "rating": 5,
                "review_text": "old-skipped-listing",
                "created_timestamp": 500,
                "reviewer": 9,
            },
            {
                "transaction_id": 2,
                "shop_name": SHOP,
                "shop_id": SHOP_ID,
                "listing_id": 200,
                "rating": 5,
                "review_text": "newer",
                "created_timestamp": 2000,
                "reviewer": 8,
            },
        ],
        csv_path,
    )
    save_state({"shops": {SHOP: {"max_created_timestamp": 2000}}}, state_path)
    client = _listing_fallback_client(listing_errors={100})

    code = run([SHOP], client, csv_path, state_path, since="all")

    assert code == 1
    assert {row["transaction_id"] for row in read_reviews_csv(csv_path)} == {"1", "2"}
    assert load_state(state_path)["shops"][SHOP]["max_created_timestamp"] == 2000


def test_since_last_logs_bookmark_and_per_shop_call_summary(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    state_path = tmp_path / "state.json"
    save_state({"shops": {SHOP: {"max_created_timestamp": 1000}}}, state_path)
    client = FakeEtsyClient(SHOPS, {SHOP_ID: [_review(1, 1000), _review(2, 2000)]})

    with caplog.at_level(logging.INFO, logger="main"):
        run([SHOP], client, tmp_path / "reviews.csv", state_path, since="last")

    assert (
        f"Shop {SHOP}: since=last min_created=1000 (1970-01-01T00:16:40Z) source=unknown"
        in caplog.messages
    )
    assert (
        f"Shop {SHOP}: 1 API calls, 2 reviews, "
        "bookmark 1000 (1970-01-01T00:16:40Z) -> 2000 (1970-01-01T00:33:20Z)"
        in caplog.messages
    )


def test_first_run_logs_full_fetch(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    client = FakeEtsyClient(SHOPS, {SHOP_ID: [_review(1, 1000)]})

    with caplog.at_level(logging.INFO, logger="main"):
        run([SHOP], client, tmp_path / "reviews.csv", tmp_path / "state.json", since="last")

    assert f"Shop {SHOP}: since=last, no bookmark, full fetch" in caplog.messages
    assert (
        f"Shop {SHOP}: 1 API calls, 1 reviews, "
        "bookmark none -> 1000 (1970-01-01T00:16:40Z)"
        in caplog.messages
    )


def test_since_all_logs_full_fetch(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    state_path = tmp_path / "state.json"
    save_state({"shops": {SHOP: {"max_created_timestamp": 1000}}}, state_path)
    client = FakeEtsyClient(SHOPS, {SHOP_ID: [_review(1, 1000)]})

    with caplog.at_level(logging.INFO, logger="main"):
        run([SHOP], client, tmp_path / "reviews.csv", state_path, since="all")

    assert f"Shop {SHOP}: since=all, full fetch" in caplog.messages


def test_listing_sourced_bookmark_still_checks_listings_when_shop_level_is_empty(
    tmp_path: Path,
) -> None:
    """Shop-level reviews stay empty for this shop; its reviews only show up per listing."""
    csv_path = tmp_path / "reviews.csv"
    state_path = tmp_path / "state.json"
    client = FakeEtsyClient(
        SHOPS,
        {SHOP_ID: []},
        listings_by_shop_id={SHOP_ID: [{"listing_id": 100}]},
        reviews_by_listing_id={100: [_review(1, 1000, listing_id=100)]},
    )
    assert run([SHOP], client, csv_path, state_path, since="last") == 0
    assert load_state(state_path)["shops"][SHOP]["max_created_timestamp"] == 1000

    client.reviews_by_listing_id[100].append(_review(2, 3000, listing_id=100))
    client.listing_min_created_calls.clear()
    assert run([SHOP], client, csv_path, state_path, since="last") == 0

    assert client.listing_min_created_calls == [(100, 1000)]
    assert {row["transaction_id"] for row in read_reviews_csv(csv_path)} == {"1", "2"}
    assert load_state(state_path)["shops"][SHOP]["max_created_timestamp"] == 3000


def test_bookmark_records_the_source_endpoint(tmp_path: Path) -> None:
    state_path = tmp_path / "state.json"
    client = FakeEtsyClient(SHOPS, {SHOP_ID: [_review(1, 1000)]})

    run([SHOP], client, tmp_path / "reviews.csv", state_path, since="last")

    assert load_state(state_path)["shops"][SHOP] == {
        "max_created_timestamp": 1000,
        "source": SOURCE_SHOP,
    }


def test_shop_sourced_bookmark_with_no_new_reviews_skips_listings(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    state_path = tmp_path / "state.json"
    save_state(
        {"shops": {SHOP: {"max_created_timestamp": 1000, "source": SOURCE_SHOP}}},
        state_path,
    )
    client = FakeEtsyClient(
        SHOPS,
        {SHOP_ID: [_review(1, 900)]},
        listings_by_shop_id={SHOP_ID: [{"listing_id": 100}]},
    )

    with caplog.at_level(logging.INFO, logger="main"):
        code = run([SHOP], client, tmp_path / "reviews.csv", state_path, since="last")

    assert code == 0
    assert client.active_listings_calls == []
    assert load_state(state_path)["shops"][SHOP]["max_created_timestamp"] == 1000
    assert (
        f"Shop {SHOP}: since=last min_created=1000 (1970-01-01T00:16:40Z) source=shop"
        in caplog.messages
    )


def test_bookmark_without_source_still_checks_listings(tmp_path: Path) -> None:
    """Bookmarks written before sources were recorded are not trusted when empty."""
    state_path = tmp_path / "state.json"
    save_state({"shops": {SHOP: {"max_created_timestamp": 1000}}}, state_path)
    client = FakeEtsyClient(
        SHOPS,
        {SHOP_ID: []},
        listings_by_shop_id={SHOP_ID: [{"listing_id": 100}]},
        reviews_by_listing_id={100: [_review(2, 2000, listing_id=100)]},
    )

    run([SHOP], client, tmp_path / "reviews.csv", state_path, since="last")

    assert client.listing_min_created_calls == [(100, 1000)]
    assert load_state(state_path)["shops"][SHOP] == {
        "max_created_timestamp": 2000,
        "source": SOURCE_LISTINGS,
    }
