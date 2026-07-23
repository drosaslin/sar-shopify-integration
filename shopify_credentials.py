"""Shopify API credentials (injected into ShopifyService)."""

from __future__ import annotations

import os
from dataclasses import dataclass

from dotenv import load_dotenv


@dataclass(frozen=True)
class ShopifyCredentials:
    shop: str
    api_version: str
    access_token: str | None = None
    client_id: str | None = None
    client_secret: str | None = None

    def __post_init__(self) -> None:
        if not self.shop:
            raise ValueError("shop is required")
        if not self.api_version:
            raise ValueError("api_version is required")

        if not self.access_token and not (self.client_id and self.client_secret):
            raise ValueError(
                "Provide access_token or both client_id and client_secret"
            )


def load_credentials() -> ShopifyCredentials:
    """Build credentials from environment variables (use at the app entrypoint)."""
    load_dotenv()
    return ShopifyCredentials(
        shop=os.environ.get("SHOPIFY_SHOP", ""),
        api_version=os.environ.get("SHOPIFY_API_VERSION", "2024-10"),
        access_token=os.environ.get("SHOPIFY_ACCESS_TOKEN"),
        client_id=os.environ.get("SHOPIFY_CLIENT_ID"),
        client_secret=os.environ.get("SHOPIFY_CLIENT_SECRET"),
    )
