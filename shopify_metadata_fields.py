"""Custom Shopify metafield definitions used by this integration."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class MetafieldDefinitionConfig:
    namespace: str
    key: str
    name: str
    description: str
    owner_type: str
    field_type: str = "id"
    pin: bool = True
    admin_filterable: bool = True

    def to_create_definition(self) -> dict:
        return {
            "name": self.name,
            "namespace": self.namespace,
            "key": self.key,
            "description": self.description,
            "type": self.field_type,
            "ownerType": self.owner_type,
            "pin": self.pin,
            "capabilities": {
                "adminFilterable": {"enabled": self.admin_filterable},
            },
        }

    def read_value(self, resource: object) -> str | None:
        for metafield in resource.metafields():
            if metafield.namespace == self.namespace and metafield.key == self.key:
                return metafield.value
        return None


@dataclass(frozen=True)
class ShopifyMetadataFields:
    variant_external_id: MetafieldDefinitionConfig

# Namespace/key must match what is stored in Shopify Admin (Metafields).
METADATA_FIELDS = ShopifyMetadataFields(
    variant_external_id=MetafieldDefinitionConfig(
        namespace="custom",
        key="external_variant_id",
        name="External Variant ID",
        description="External system variant ID",
        owner_type="PRODUCT_VARIANT",
    ),
)


def load_metadata_fields() -> ShopifyMetadataFields:
    """Return the integration's Shopify metafield definitions."""
    return METADATA_FIELDS
