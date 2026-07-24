#!/usr/bin/env python3
"""Get a Shopify Admin API access token and use it via the ShopifyAPI library."""

from __future__ import annotations

import json
import os
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

import shopify
from dotenv import load_dotenv
from shopify import GraphQL, Session

load_dotenv()

API_VERSION = os.environ.get("SHOPIFY_API_VERSION", "2024-10")
REFRESH_BUFFER_SECONDS = 60


def exchange_client_credentials(shop: str, client_id: str, client_secret: str) -> dict:
    """Exchange client ID and secret for a short-lived access token."""
    shop_url = Session(shop, API_VERSION).url
    url = f"https://{shop_url}/admin/oauth/access_token"

    body = urllib.parse.urlencode(
        {
            "grant_type": "client_credentials",
            "client_id": client_id,
            "client_secret": client_secret,
        }
    ).encode("utf-8")

    request = urllib.request.Request(
        url,
        data=body,
        method="POST",
        headers={"Content-Type": "application/x-www-form-urlencoded"},
    )

    try:
        with urllib.request.urlopen(request) as response:
            return json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        error_body = exc.read().decode("utf-8")
        print(f"Token request failed ({exc.code}): {error_body}", file=sys.stderr)
        if exc.code == 404:
            print(
                "Check SHOPIFY_SHOP in .env - use only the part before .myshopify.com\n"
                "and ensure the app is installed on that store.",
                file=sys.stderr,
            )
        raise


class ShopifyClient:
    """Caches a client-credentials token and manages the ShopifyAPI session."""

    def __init__(
        self,
        shop: str,
        client_id: str,
        client_secret: str,
        api_version: str = API_VERSION,
    ) -> None:
        self.shop = shop
        self.client_id = client_id
        self.client_secret = client_secret
        self.api_version = api_version
        self._access_token: str | None = None
        self._expires_at: float = 0

    def _ensure_token(self) -> str:
        if self._access_token and time.time() < self._expires_at - REFRESH_BUFFER_SECONDS:
            return self._access_token

        token_data = exchange_client_credentials(
            self.shop,
            self.client_id,
            self.client_secret,
        )
        self._access_token = token_data["access_token"]
        expires_in = int(token_data.get("expires_in", 86399))
        self._expires_at = time.time() + expires_in
        return self._access_token

    def activate_session(self) -> None:
        session = Session(self.shop, self.api_version, self._ensure_token())
        shopify.ShopifyResource.activate_session(session)

    def clear_session(self) -> None:
        shopify.ShopifyResource.clear_session()


def main() -> None:
    shop = os.environ.get("SHOPIFY_SHOP")
    client_id = os.environ.get("SHOPIFY_CLIENT_ID")
    client_secret = os.environ.get("SHOPIFY_CLIENT_SECRET")

    if not shop or not client_id or not client_secret:
        print(
            "Set SHOPIFY_SHOP, SHOPIFY_CLIENT_ID, and SHOPIFY_CLIENT_SECRET in .env",
            file=sys.stderr,
        )
        raise SystemExit(1)

    client = ShopifyClient(shop, client_id, client_secret)
    client.activate_session()

    try:
        response = GraphQL().execute("{ shop { name } }")
        print(json.dumps(json.loads(response), indent=2))
    finally:
        client.clear_session()


if __name__ == "__main__":
    main()
