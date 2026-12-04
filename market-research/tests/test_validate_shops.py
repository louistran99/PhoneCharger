from __future__ import annotations

from pathlib import Path

from src.etsy_client import EtsyClientError
from src.validate import exit_code, validate_shops
from tests.fakes import FakeEtsyClient

from main import run

SHOPS = {
    "FootnoteAccessories": {"shop_id": 1, "shop_name": "FootnoteAccessories"},
    "CraftKittiesFr": {"shop_id": 2, "shop_name": "CraftKittiesFr"},
}

REVIEWS = {
    1: [
        {
            "transaction_id": 11,
            "listing_id": 100,
            "rating": 5,
            "review": "great",
            "created_timestamp": 1000,
            "buyer_user_id": 9,
        }
    ],
    2: [
        {
            "transaction_id": 22,
            "listing_id": 200,
            "rating": 4,
            "review": "nice",
            "created_timestamp": 2000,
            "buyer_user_id": 8,
        }
    ],
}


def test_all_names_resolve() -> None:
    client = FakeEtsyClient(SHOPS)
    valid, invalid = validate_shops(client, list(SHOPS))
    assert [v["name"] for v in valid] == list(SHOPS)
    assert invalid == []


def test_mixed_valid_and_invalid() -> None:
    client = FakeEtsyClient(SHOPS)
    valid, invalid = validate_shops(
        client, ["FootnoteAccessories", "Discarver", "CraftKittiesFr"]
    )
    assert [v["name"] for v in valid] == ["FootnoteAccessories", "CraftKittiesFr"]
    assert len(invalid) == 1
    assert invalid[0][0] == "Discarver"
    assert "No shop found for name: Discarver" in invalid[0][1]


def test_all_names_invalid() -> None:
    client = FakeEtsyClient(SHOPS)
    valid, invalid = validate_shops(client, ["Discarver"])
    assert valid == []
    assert invalid[0][0] == "Discarver"
    assert exit_code(valid=valid, invalid=invalid) == 1


def test_find_shop_error_message() -> None:
    client = FakeEtsyClient({})
    try:
        client.find_shop_by_name("Discarver")
    except EtsyClientError as exc:
        assert str(exc) == "No shop found for name: Discarver"
    else:
        raise AssertionError("expected EtsyClientError")


def test_partial_invalid_writes_csv_and_exits_nonzero(tmp_path: Path) -> None:
    client = FakeEtsyClient(SHOPS, REVIEWS)
    csv_path = tmp_path / "reviews.csv"
    state_path = tmp_path / "state.json"
    code = run(
        ["FootnoteAccessories", "Discarver"],
        client,
        csv_path,
        state_path,
        since="all",
        config_hint="shops.local.yaml",
    )
    assert code == 1
    assert csv_path.exists()
    text = csv_path.read_text(encoding="utf-8")
    assert "FootnoteAccessories" in text
    assert "Discarver" not in text
