"""Facade over the ShopifyAPI library for this integration."""

from __future__ import annotations

import json
from typing import Any

import shopify
from pyactiveresource.connection import ResourceNotFound
from shopify import GraphQL, InventoryLevel, Location, Product, Session
from shopify.collection import PaginatedIterator

from get_token import ShopifyClient
from shopify_credentials import ShopifyCredentials
from shopify_metadata_fields import ShopifyMetadataFields
from shopify_store_settings import ShopifyStoreSettings

PAGE_SIZE = 250

GET_PRODUCTS_WITH_VARIANTS = """
query ProductsWithVariants(
  $first: Int!
  $after: String
  $namespace: String!
  $key: String!
) {
  products(first: $first, after: $after) {
    nodes {
      legacyResourceId
      title
      status
      vendor
      productType
      handle
      variants(first: 250) {
        nodes {
          legacyResourceId
          title
          sku
          barcode
          price
          inventoryQuantity
          inventoryItem {
            legacyResourceId
            tracked
          }
          selectedOptions {
            name
            value
          }
          externalVariantId: metafield(namespace: $namespace, key: $key) {
            value
          }
        }
      }
    }
    pageInfo {
      hasNextPage
      endCursor
    }
  }
}
"""

GET_VARIANT_FOR_INVENTORY = """
query VariantForInventory($id: ID!) {
  productVariant(id: $id) {
    legacyResourceId
    title
    inventoryItem {
      legacyResourceId
    }
    product {
      legacyResourceId
      title
    }
  }
}
"""


class ShopifyService:
    """Single entry point for Shopify Admin API operations."""

    def __init__(
        self,
        credentials: ShopifyCredentials,
        metadata_fields: ShopifyMetadataFields,
    ) -> None:
        self._credentials = credentials
        self._metadata_fields = metadata_fields

    def fetch_all_products(self) -> list[dict[str, Any]]:
        """Return every product in the store (paginated)."""
        client = self._activate_session()
        try:
            products: list[dict[str, Any]] = []
            for product in self._iter_products():
                products.append(self._product_to_dict(product))
            return products
        finally:
            self._clear_session(client)

    def fetch_all_products_with_variants(self) -> list[dict[str, Any]]:
        """Return every product with nested variant data."""
        client = self._activate_session()
        try:
            return self._fetch_all_products_with_variants_graphql()
        finally:
            self._clear_session(client)

    def _fetch_all_products_with_variants_graphql(self) -> list[dict[str, Any]]:
        field = self._metadata_fields.variant_external_id
        products: list[dict[str, Any]] = []
        cursor: str | None = None

        while True:
            data = self._graphql_execute(
                GET_PRODUCTS_WITH_VARIANTS,
                variables={
                    "first": PAGE_SIZE,
                    "after": cursor,
                    "namespace": field.namespace,
                    "key": field.key,
                },
            )
            connection = data["data"]["products"]

            for node in connection["nodes"]:
                products.append(self._graphql_product_node_to_dict(node))

            page_info = connection["pageInfo"]
            if not page_info["hasNextPage"]:
                break
            cursor = page_info["endCursor"]

        return products

    def _graphql_execute(self, query: str, variables: dict[str, Any]) -> dict[str, Any]:
        response = GraphQL().execute(query, variables=variables)
        data = json.loads(response)
        if "errors" in data:
            raise RuntimeError(json.dumps(data["errors"], indent=2))
        return data

    @staticmethod
    def _graphql_product_node_to_dict(node: dict[str, Any]) -> dict[str, Any]:
        product_id = int(node["legacyResourceId"])
        variants_nodes = node["variants"]["nodes"]
        return {
            "id": product_id,
            "title": node["title"],
            "status": node["status"].lower(),
            "vendor": node["vendor"],
            "product_type": node["productType"],
            "handle": node["handle"],
            "variants": [
                ShopifyService._graphql_variant_node_to_dict(v, product_id)
                for v in variants_nodes
            ],
        }

    @staticmethod
    def _graphql_variant_node_to_dict(
        node: dict[str, Any],
        product_id: int,
    ) -> dict[str, Any]:
        options = [option["value"] for option in node.get("selectedOptions") or []]
        inventory_item = node.get("inventoryItem") or {}
        tracked = inventory_item.get("tracked")
        external = node.get("externalVariantId")

        return {
            "id": int(node["legacyResourceId"]),
            "product_id": product_id,
            "title": node["title"],
            "sku": node.get("sku"),
            "barcode": node.get("barcode"),
            "price": node["price"],
            "inventory_item_id": int(inventory_item["legacyResourceId"])
            if inventory_item.get("legacyResourceId")
            else None,
            "inventory_management": "shopify" if tracked else None,
            "inventory_quantity": node.get("inventoryQuantity"),
            "option1": options[0] if len(options) > 0 else None,
            "option2": options[1] if len(options) > 1 else None,
            "option3": options[2] if len(options) > 2 else None,
            "external_variant_id": external["value"] if external else None,
        }

    def fetch_product_by_id(
        self,
        product_id: int | str,
        *,
        with_variants: bool = False,
    ) -> dict[str, Any] | None:
        """Return one product by Shopify product ID."""
        if product_id in (None, ""):
            raise ValueError("product_id is required")

        client = self._activate_session()
        try:
            product = Product.find(int(product_id))
            if with_variants:
                return self._product_with_variants_to_dict(product)
            return self._product_to_dict(product)
        except ResourceNotFound:
            return None
        finally:
            self._clear_session(client)

    def update_variant_stock(
        self,
        variant_id: int,
        quantity: int,
        location_id: int
    ) -> dict[str, Any]:
        """Set available inventory for a variant at a location.

        Requires ``write_inventory`` (and ``read_locations`` if location is not
        configured). Pass ``location_id`` or set ``SHOPIFY_LOCATION_ID`` in env
        (via ``load_store_settings()``).
        """
        client = self._activate_session()
        try:
            variant = self._fetch_variant_for_inventory(int(variant_id))
            if variant is None:
                raise ValueError(f"No variant found with id: {variant_id}")

            resolved_location_id = self._resolve_location_id(location_id)
            inventory_item_id = int(variant["inventory_item_id"])

            InventoryLevel.connect(resolved_location_id, inventory_item_id)
            level = InventoryLevel.set(
                resolved_location_id,
                inventory_item_id,
                int(quantity),
            )

            return {
                "product_id": variant["product_id"],
                "product_title": variant["product_title"],
                "variant_id": variant["variant_id"],
                "variant_title": variant["variant_title"],
                "location_id": resolved_location_id,
                "inventory_item_id": inventory_item_id,
                "available": int(level.available),
            }
        finally:
            self._clear_session(client)

    def _fetch_variant_for_inventory(self, variant_id: int) -> dict[str, Any] | None:
        gid = f"gid://shopify/ProductVariant/{variant_id}"
        data = self._graphql_execute(
            GET_VARIANT_FOR_INVENTORY,
            variables={"id": gid},
        )
        node = data["data"]["productVariant"]
        if not node:
            return None

        inventory_item = node.get("inventoryItem") or {}
        product = node.get("product") or {}
        inventory_item_id = inventory_item.get("legacyResourceId")
        if not inventory_item_id:
            raise ValueError(
                f"Variant {variant_id} has no inventory item (inventory may be untracked)"
            )

        return {
            "variant_id": int(node["legacyResourceId"]),
            "variant_title": node["title"],
            "product_id": int(product["legacyResourceId"]),
            "product_title": product["title"],
            "inventory_item_id": int(inventory_item_id),
        }

    def _resolve_location_id(self, location_id: int | str | None) -> int:
        if location_id not in (None, ""):
            return int(location_id)

        if self._store_settings.inventory_location_id is not None:
            return self._store_settings.inventory_location_id

        locations = Location.find()
        if not locations:
            raise ValueError(
                "No inventory location configured. Set SHOPIFY_LOCATION_ID or pass location_id."
            )
        return int(locations[0].id)

    def _iter_products(self):
        collection = Product.find(limit=PAGE_SIZE)
        for page in PaginatedIterator(collection):
            for product in page:
                yield product

    def _activate_session(self) -> ShopifyClient | None:
        credentials = self._credentials

        if credentials.access_token:
            session = Session(
                credentials.shop,
                credentials.api_version,
                credentials.access_token,
            )
            shopify.ShopifyResource.activate_session(session)
            return None

        client = ShopifyClient(
            credentials.shop,
            credentials.client_id,
            credentials.client_secret,
            api_version=credentials.api_version,
        )
        client.activate_session()
        return client

    def _clear_session(self, client: ShopifyClient | None) -> None:
        if client:
            client.clear_session()
        else:
            shopify.ShopifyResource.clear_session()

    def _product_to_dict(self, product: Product) -> dict[str, Any]:
        return {
            "id": product.id,
            "title": product.title,
            "status": product.status,
            "vendor": product.vendor,
            "product_type": product.product_type,
            "variants_count": len(product.variants),
        }

    def _product_with_variants_to_dict(self, product: Product) -> dict[str, Any]:
        product_id = int(product.id)
        return {
            "id": product_id,
            "title": product.title,
            "status": product.status,
            "vendor": product.vendor,
            "product_type": product.product_type,
            "handle": getattr(product, "handle", None),
            "variants": [
                self._variant_to_dict(variant, product_id)
                for variant in product.variants
            ],
        }

    def _variant_to_dict(self, variant: object, product_id: int) -> dict[str, Any]:
        return {
            "id": variant.id,
            "product_id": product_id,
            "title": variant.title,
            "sku": variant.sku,
            "barcode": getattr(variant, "barcode", None),
            "price": variant.price,
            "inventory_item_id": variant.inventory_item_id,
            "inventory_management": getattr(variant, "inventory_management", None),
            "inventory_quantity": getattr(variant, "inventory_quantity", None),
            "option1": getattr(variant, "option1", None),
            "option2": getattr(variant, "option2", None),
            "option3": getattr(variant, "option3", None),
            "external_variant_id": self._metadata_fields.variant_external_id.read_value(
                variant
            ),
        }


if __name__ == "__main__":
    import json

    from shopify_credentials import load_credentials
    from shopify_metadata_fields import load_metadata_fields
    from shopify_store_settings import load_store_settings

    store_settings = load_store_settings()
    service = ShopifyService(
        load_credentials(),
        load_metadata_fields(),
    )
    print(service.update_variant_stock(50517920055519, 4, store_settings.inventory_location_id))
    # product = service.fetch_product_by_id(9436503146719, with_variants=True)
    # print(product)
    # products = service.fetch_all_products_with_variants()
    # with open("products.json", "w", encoding="utf-8") as file:
    #     json.dump(products, file, indent=2)
