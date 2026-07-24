"""ERP product record (CPV7 items)."""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal
from typing import Any


def _decimal_to_float(value: Any) -> float | None:
    if value is None:
        return None
    if isinstance(value, Decimal):
        return float(value)
    return float(value)


def _int_or_none(value: Any) -> int | None:
    if value is None:
        return None
    return int(value)


@dataclass(frozen=True)
class Product:
    item_number: str
    name: str
    description: str | None
    category: str | None
    subcategory: str | None
    vendor: str | None
    price: float | None
    quantity_on_hand: int | None
    quantity_committed: int | None
    quantity_on_order: int | None
    stock_unit: str | None
    weight: float | None
    active_status: str | None
    ecommerce: str | None
    taxable: str | None

    @classmethod
    def from_row(cls, row: Any) -> Product:
        return cls(
            item_number=str(row.ItemNumber).strip(),
            name=(row.Description1 or "").strip(),
            description=_optional_str(row.Description2),
            category=_optional_str(row.Category),
            subcategory=_optional_str(row.Subcategory),
            vendor=_optional_str(row.Vendor),
            price=_decimal_to_float(row.RegularPrice),
            quantity_on_hand=_int_or_none(row.QtyOnHand),
            quantity_committed=_int_or_none(row.QtyCommitted),
            quantity_on_order=_int_or_none(row.QtyOnOrder),
            stock_unit=_optional_str(row.StockUnit),
            weight=_decimal_to_float(row.Weight),
            active_status=_optional_str(row.ActiveDiscontinued),
            ecommerce=_optional_str(row.Ecommerce),
            taxable=_optional_str(row.Taxable),
        )

    @property
    def available_stock(self) -> int:
        if self.quantity_on_hand is None:
            return 0
        committed = self.quantity_committed or 0
        return self.quantity_on_hand - committed


def _optional_str(value: Any) -> str | None:
    if value is None:
        return None
    text = str(value).strip()
    return text or None
