"""Per-shop incremental bookmarks (Singer-style state.json)."""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any


def load_state(path: Path) -> dict[str, Any]:
    if not path.exists():
        return {"shops": {}}
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        return {"shops": {}}
    data.setdefault("shops", {})
    return data


def save_state(state: dict[str, Any], path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    payload = json.dumps(state, indent=2) + "\n"
    tmp.write_text(payload, encoding="utf-8")
    os.replace(tmp, path)


def min_created_for(state: dict[str, Any], shop_name: str, since: str) -> int | None:
    """Inclusive bookmark for --since last, or None for a full fetch."""
    if since != "last":
        return None
    value = (state.get("shops") or {}).get(shop_name, {}).get("max_created_timestamp")
    if value is None or value == "":
        return None
    return int(value)


def _as_int(value: Any) -> int | None:
    if value is None or value == "":
        return None
    return int(value)


def merge_bookmarks(
    state: dict[str, Any],
    reviews: list[dict[str, Any]],
    fetched_shop_names: list[str],
) -> dict[str, Any]:
    """Advance bookmarks from persisted reviews after a successful CSV write.

    ``fetched_shop_names`` lists shops whose review fetch completed. Only those
    shops move forward. A shop with a skipped listing keeps its previous
    bookmark, so the next ``--since last`` run still requests reviews older
    than the timestamps that came back from the listings that succeeded.

    Shops with zero timestamps in the persisted set keep their previous bookmark.
    """
    shops = dict(state.get("shops") or {})
    max_by_shop: dict[str, int] = {}
    for review in reviews:
        name = review.get("shop_name")
        ts = _as_int(review.get("created_timestamp"))
        if not name or ts is None:
            continue
        prev = max_by_shop.get(name)
        if prev is None or ts > prev:
            max_by_shop[name] = ts

    for name in fetched_shop_names:
        if name in max_by_shop:
            shops[name] = {"max_created_timestamp": max_by_shop[name]}

    return {"shops": shops}
