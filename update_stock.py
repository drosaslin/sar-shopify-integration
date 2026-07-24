#!/usr/bin/env python3
"""Sync product stock from ERP to Shopify."""

from dotenv import load_dotenv

from db import close_db_connection, get_db_connection
from logger_settings import setup_logger
from product_repository import ProductRepository
from shopify_credentials import load_credentials
from shopify_metadata_fields import load_metadata_fields
from shopify_service import ShopifyService
from shopify_store_settings import load_store_settings

load_dotenv()
logger = setup_logger()


def main() -> None:
    store_settings = load_store_settings()
    if store_settings.inventory_location_id is None:
        logger.error("SHOPIFY_LOCATION_ID is not set in .env")
        raise SystemExit(1)

    logger.info(
        "Starting stock sync | location_id={}",
        store_settings.inventory_location_id,
    )

    shopify_service = ShopifyService(
        load_credentials(),
        load_metadata_fields(),
    )

    connection = get_db_connection()
    try:
        product_repository = ProductRepository(connection.cursor())
        product_list = shopify_service.fetch_all_products_with_variants()
        logger.info("Fetched {} Shopify product(s)", len(product_list))

        matched = 0
        missing = 0
        stock_updated = 0
        stock_failed = 0

        for product in product_list:
            for variant in product["variants"]:
                external_variant_id = variant.get("external_variant_id")
                if not external_variant_id:
                    logger.debug(
                        "Skipping variant {} (no external_variant_id)",
                        variant["id"],
                    )
                    continue

                sar_id = external_variant_id.upper()
                sar_product = product_repository.get_by_id(sar_id)
                if sar_product is None:
                    missing += 1
                    logger.warning(
                        "ERP product not found for variant {} (external_variant_id={})",
                        variant["id"],
                        sar_id,
                    )
                    continue

                matched += 1
                erp_stock = sar_product.available_stock
                shopify_stock = variant.get("inventory_quantity")

                logger.info(
                    "Matched variant {} -> ERP {} | Shopify stock={} ERP stock={}",
                    variant["id"],
                    sar_product.item_number,
                    shopify_stock,
                    erp_stock,
                )

                try:
                    result = shopify_service.update_variant_stock(
                        variant["id"],
                        erp_stock,
                        store_settings.inventory_location_id,
                    )
                    stock_updated += 1
                    logger.info(
                        "Updated stock for variant {} | {} -> {} at location {}",
                        variant["id"],
                        shopify_stock,
                        result["available"],
                        result["location_id"],
                    )
                except Exception:
                    stock_failed += 1
                    logger.exception(
                        "Failed to update stock for variant {} (ERP stock={})",
                        variant["id"],
                        erp_stock,
                    )

        logger.info(
            "Stock sync finished | matched={} missing={} stock_updated={} stock_failed={}",
            matched,
            missing,
            stock_updated,
            stock_failed,
        )
    except Exception:
        logger.exception("Stock sync failed")
    finally:
        close_db_connection(connection)


if __name__ == "__main__":
    main()
