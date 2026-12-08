"""Resolve configured shop names before fetching reviews."""

from __future__ import annotations

from typing import Any

from src.etsy_client import EtsyClient, EtsyClientError


def validate_shops(
    client: EtsyClient, names: list[str]
) -> tuple[list[dict[str, Any]], list[tuple[str, str]]]:
    """Return (valid shops, invalid (name, error) pairs).

    Each valid entry is ``{"name": str, "shop": dict}``.
    """
    valid: list[dict[str, Any]] = []
    invalid: list[tuple[str, str]] = []
    for name in names:
        try:
            shop = client.find_shop_by_name(name)
            valid.append({"name": name, "shop": shop})
        except EtsyClientError as exc:
            invalid.append((name, str(exc)))
    return valid, invalid


def exit_code(*, valid: list[Any], invalid: list[Any], fetch_errors: list[Any] | None = None) -> int:
    """0 only when every shop resolved and no fetch errors; otherwise 1."""
    if not valid or invalid or fetch_errors:
        return 1
    return 0
