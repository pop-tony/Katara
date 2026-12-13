"""Small typed records shared by the Batch 1 components."""

from dataclasses import dataclass
from datetime import date
from decimal import Decimal


@dataclass(frozen=True)
class Product:
    product_id: str
    product_name: str
    category: str
    unit: str


@dataclass(frozen=True)
class InventoryRecord:
    snapshot_date: date
    product_id: str
    quantity_on_hand: int
    location_id: str


@dataclass(frozen=True)
class TransactionLine:
    transaction_id: str
    transaction_date: date
    customer_id: str
    product_id: str
    quantity: int
    unit_price: Decimal
    currency: str


@dataclass(frozen=True)
class DatasetBundle:
    products: dict[str, Product]
    inventory_records: tuple[InventoryRecord, ...]
    transaction_lines: tuple[TransactionLine, ...]


@dataclass(frozen=True)
class Relationship:
    product_a_id: str
    product_a_name: str
    product_b_id: str
    product_b_name: str
    occurrences: int
    support_percent: float
    confidence_a_to_b_percent: float
    confidence_b_to_a_percent: float
    confidence_percent: float
    confidence_level: str
    strength: str
    lift: float

    def to_dict(self) -> dict[str, object]:
        """Return the stable JSON/report representation of this relationship."""
        return {
            "product_a_id": self.product_a_id,
            "product_a_name": self.product_a_name,
            "product_b_id": self.product_b_id,
            "product_b_name": self.product_b_name,
            "occurrences": self.occurrences,
            "support_percent": self.support_percent,
            "confidence_a_to_b_percent": self.confidence_a_to_b_percent,
            "confidence_b_to_a_percent": self.confidence_b_to_a_percent,
            "confidence_percent": self.confidence_percent,
            "confidence_level": self.confidence_level,
            "strength": self.strength,
            "lift": self.lift,
        }
