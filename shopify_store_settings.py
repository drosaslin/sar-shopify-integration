"""Store-level Shopify settings (injected into ShopifyService)."""

from __future__ import annotations

import os
from dataclasses import dataclass

from dotenv import load_dotenv


@dataclass(frozen=True)
class ShopifyStoreSettings:
    inventory_location_id: int | None = None


def load_store_settings() -> ShopifyStoreSettings:
    """Build store settings from environment variables (use at the app entrypoint)."""
    load_dotenv()
    location_id = os.environ.get("SHOPIFY_LOCATION_ID")
    return ShopifyStoreSettings(
        inventory_location_id=int(location_id) if location_id else None,
    )
