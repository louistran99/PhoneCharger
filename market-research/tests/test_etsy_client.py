from __future__ import annotations

import logging
from typing import Any

import pytest

from src.etsy_client import EtsyClient

API_KEY = "keystring-secret:shared-secret"
ACCESS_TOKEN = "access-token-secret"
REFRESH_TOKEN = "refresh-token-secret"


class _Response:
    def __init__(self, status_code: int, payload: dict[str, Any]) -> None:
        self.status_code = status_code
        self.ok = 200 <= status_code < 300
        self.headers: dict[str, str] = {}
        self._payload = payload

    def json(self) -> dict[str, Any]:
        return self._payload


class _Session:
    """Stands in for requests.Session: serves queued responses, records calls."""

    def __init__(self, responses: list[_Response]) -> None:
        self._responses = list(responses)
        self.calls: list[tuple[str, str, dict[str, Any] | None]] = []

    def post(self, url: str, **_kwargs: Any) -> _Response:
        return _Response(
            200, {"access_token": ACCESS_TOKEN, "refresh_token": REFRESH_TOKEN}
        )

    def request(
        self, method: str, url: str, *, params: dict[str, Any] | None = None, **_: Any
    ) -> _Response:
        self.calls.append((method, url, dict(params or {})))
        return self._responses.pop(0)


def _client(responses: list[_Response]) -> tuple[EtsyClient, _Session]:
    client = EtsyClient(
        api_key=API_KEY, client_id="client-id", refresh_token=REFRESH_TOKEN
    )
    session = _Session(responses)
    client._session = session  # type: ignore[assignment]
    return client, session


def test_each_request_is_logged_with_path_and_min_created(
    caplog: pytest.LogCaptureFixture,
) -> None:
    client, _ = _client(
        [
            _Response(200, {"count": 3, "results": [{"id": 1}, {"id": 2}]}),
            _Response(200, {"count": 3, "results": [{"id": 3}]}),
        ]
    )

    with caplog.at_level(logging.INFO, logger="src.etsy_client"):
        reviews = client.get_shop_reviews(42, min_created=1700000000)

    assert len(reviews) == 3
    api_lines = [m for m in caplog.messages if m.startswith("Etsy API GET")]
    assert api_lines == [
        "Etsy API GET /shops/42/reviews "
        "params={'min_created': 1700000000, 'limit': 100, 'offset': 0} -> 200",
        "Etsy API GET /shops/42/reviews "
        "params={'min_created': 1700000000, 'limit': 100, 'offset': 2} -> 200",
    ]
    assert "Etsy API POST oauth token -> 200" in caplog.messages


def test_request_count_includes_token_refresh_and_every_page() -> None:
    client, _ = _client(
        [
            _Response(200, {"count": 2, "results": [{"id": 1}]}),
            _Response(200, {"count": 2, "results": [{"id": 2}]}),
        ]
    )

    client.get_listing_reviews(7)

    assert client.request_count == 3


def test_logs_never_contain_credentials(caplog: pytest.LogCaptureFixture) -> None:
    client, _ = _client([_Response(200, {"results": [{"shop_id": 1}]})])

    with caplog.at_level(logging.DEBUG):
        client.find_shop_by_name("SomeShop")

    assert caplog.messages
    for secret in (API_KEY, ACCESS_TOKEN, REFRESH_TOKEN, "Bearer"):
        assert secret not in caplog.text
