"""Etsy Open API v3 client with OAuth token refresh and rate-limit handling."""

from __future__ import annotations

import logging
import os
import time
from typing import Any

import requests

logger = logging.getLogger(__name__)

BASE_URL = "https://openapi.etsy.com/v3/application"
TOKEN_URL = "https://api.etsy.com/v3/public/oauth/token"
DEFAULT_PAGE_SIZE = 100
MAX_RETRIES = 5


class EtsyClientError(Exception):
    """Raised when an Etsy API request fails after retries."""


class EtsyClient:
    def __init__(
        self,
        api_key: str | None = None,
        client_id: str | None = None,
        refresh_token: str | None = None,
    ) -> None:
        self.api_key = api_key or os.environ["ETSY_API_KEY"]
        self.client_id = client_id or os.environ["ETSY_CLIENT_ID"]
        self.refresh_token = refresh_token or os.environ["ETSY_REFRESH_TOKEN"]
        self._access_token: str | None = None
        self._session = requests.Session()
        self.request_count = 0

    def refresh_access_token(self) -> str:
        response = self._session.post(
            TOKEN_URL,
            data={
                "grant_type": "refresh_token",
                "client_id": self.client_id,
                "refresh_token": self.refresh_token,
            },
            headers={"Content-Type": "application/x-www-form-urlencoded"},
            timeout=30,
        )
        self.request_count += 1
        logger.info("Etsy API POST oauth token -> %s", response.status_code)
        if not response.ok:
            raise EtsyClientError(
                f"Token refresh failed with status {response.status_code}"
            )
        data = response.json()
        self._access_token = data["access_token"]
        if "refresh_token" in data:
            self.refresh_token = data["refresh_token"]
        return self._access_token

    def _headers(self) -> dict[str, str]:
        if not self._access_token:
            self.refresh_access_token()
        return {
            "x-api-key": self.api_key,
            "Authorization": f"Bearer {self._access_token}",
        }

    def _request(
        self,
        method: str,
        path: str,
        *,
        params: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        url = f"{BASE_URL}{path}"
        for attempt in range(MAX_RETRIES):
            response = self._session.request(
                method,
                url,
                headers=self._headers(),
                params=params,
                timeout=60,
            )
            self.request_count += 1
            logger.info(
                "Etsy API %s %s params=%s -> %s",
                method,
                path,
                dict(params or {}),
                response.status_code,
            )

            if response.status_code == 401 and attempt == 0:
                logger.info("Access token expired, refreshing")
                self.refresh_access_token()
                continue

            if response.status_code == 429:
                retry_after = int(response.headers.get("retry-after", 2 ** attempt))
                logger.warning(
                    "Rate limited (429), waiting %s seconds (attempt %s)",
                    retry_after,
                    attempt + 1,
                )
                time.sleep(retry_after)
                continue

            if not response.ok:
                raise EtsyClientError(
                    f"Etsy API {method} {path} returned {response.status_code}"
                )

            remaining = response.headers.get("x-remaining-this-second")
            if remaining is not None and int(remaining) < 5:
                time.sleep(0.5)

            return response.json()

        raise EtsyClientError(
            f"Etsy API {method} {path} failed after {MAX_RETRIES} retries"
        )

    def get(self, path: str, *, params: dict[str, Any] | None = None) -> dict[str, Any]:
        return self._request("GET", path, params=params)

    def get_paginated(
        self,
        path: str,
        *,
        params: dict[str, Any] | None = None,
        page_size: int = DEFAULT_PAGE_SIZE,
    ) -> list[dict[str, Any]]:
        params = dict(params or {})
        params.setdefault("limit", page_size)
        params.setdefault("offset", 0)

        results: list[dict[str, Any]] = []
        while True:
            data = self.get(path, params=params)
            batch = data.get("results", [])
            results.extend(batch)
            count = data.get("count", len(batch))
            offset = params["offset"] + len(batch)
            if offset >= count or not batch:
                break
            params["offset"] = offset
        return results

    def find_shop_by_name(self, shop_name: str) -> dict[str, Any]:
        data = self.get("/shops", params={"shop_name": shop_name})
        results = data.get("results", [])
        if not results:
            raise EtsyClientError(f"No shop found for name: {shop_name}")
        return results[0]

    def get_active_listings(self, shop_id: int) -> list[dict[str, Any]]:
        return self.get_paginated(f"/shops/{shop_id}/listings/active")

    def get_shop_reviews(
        self, shop_id: int, *, min_created: int | None = None
    ) -> list[dict[str, Any]]:
        params: dict[str, Any] = {}
        if min_created is not None:
            params["min_created"] = min_created
        return self.get_paginated(f"/shops/{shop_id}/reviews", params=params or None)

    def get_listing_reviews(
        self, listing_id: int, *, min_created: int | None = None
    ) -> list[dict[str, Any]]:
        params: dict[str, Any] = {}
        if min_created is not None:
            params["min_created"] = min_created
        return self.get_paginated(
            f"/listings/{listing_id}/reviews", params=params or None
        )
