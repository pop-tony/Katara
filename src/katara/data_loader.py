"""Read and validate the three Batch 1 CSV inputs."""

import csv
from datetime import date
from decimal import Decimal, InvalidOperation
from pathlib import Path

from .models import (
    DatasetBundle,
    InventoryRecord,
    Product,
    TransactionLine,
)


class DataLoadError(ValueError):
    """Raised when an input file cannot be read or fails schema validation."""


def _read_rows(path: Path, required_columns: set[str]) -> list[dict[str, str]]:
    try:
        with path.open("r", encoding="utf-8-sig", newline="") as csv_file:
            reader = csv.DictReader(csv_file)
            headers = set(reader.fieldnames or [])
            missing = required_columns - headers
            if missing:
                raise DataLoadError(
                    f"{path}: missing required column(s): {', '.join(sorted(missing))}"
                )
            return [dict(row) for row in reader]
    except OSError as error:
        raise DataLoadError(f"Cannot read {path}: {error}") from error
    except csv.Error as error:
        raise DataLoadError(f"Invalid CSV in {path}: {error}") from error


def _required_text(row: dict[str, str], column: str, path: Path, row_number: int) -> str:
    value = (row.get(column) or "").strip()
    if not value:
        raise DataLoadError(f"{path}, row {row_number}: {column} must not be blank")
    return value


def _parse_date(value: str, path: Path, row_number: int, column: str) -> date:
    try:
        return date.fromisoformat(value)
    except ValueError as error:
        raise DataLoadError(
            f"{path}, row {row_number}: {column} must use YYYY-MM-DD format"
        ) from error


def load_products(path: Path) -> dict[str, Product]:
    """Load the product catalog, rejecting blank fields and duplicate IDs."""
    required = {"product_id", "product_name", "category", "unit"}
    rows = _read_rows(path, required)
    products: dict[str, Product] = {}

    for row_number, row in enumerate(rows, start=2):
        product_id = _required_text(row, "product_id", path, row_number)
        if product_id in products:
            raise DataLoadError(f"{path}, row {row_number}: duplicate product_id {product_id}")
        products[product_id] = Product(
            product_id=product_id,
            product_name=_required_text(row, "product_name", path, row_number),
            category=_required_text(row, "category", path, row_number),
            unit=_required_text(row, "unit", path, row_number),
        )

    if not products:
        raise DataLoadError(f"{path}: product catalog must contain at least one product")
    return products


def load_inventory(
    path: Path, known_product_ids: set[str]
) -> tuple[InventoryRecord, ...]:
    """Load inventory snapshots and ensure every product reference is known."""
    required = {"snapshot_date", "product_id", "quantity_on_hand", "location_id"}
    rows = _read_rows(path, required)
    records: list[InventoryRecord] = []
    seen_keys: set[tuple[date, str, str]] = set()

    for row_number, row in enumerate(rows, start=2):
        product_id = _required_text(row, "product_id", path, row_number)
        if product_id not in known_product_ids:
            raise DataLoadError(
                f"{path}, row {row_number}: unknown product_id {product_id}"
            )
        snapshot_date = _parse_date(
            _required_text(row, "snapshot_date", path, row_number),
            path,
            row_number,
            "snapshot_date",
        )
        location_id = _required_text(row, "location_id", path, row_number)
        try:
            quantity = int(_required_text(row, "quantity_on_hand", path, row_number))
        except ValueError as error:
            raise DataLoadError(
                f"{path}, row {row_number}: quantity_on_hand must be a whole number"
            ) from error
        if quantity < 0:
            raise DataLoadError(
                f"{path}, row {row_number}: quantity_on_hand cannot be negative"
            )
        key = (snapshot_date, product_id, location_id)
        if key in seen_keys:
            raise DataLoadError(
                f"{path}, row {row_number}: duplicate snapshot for "
                f"{snapshot_date}, {product_id}, {location_id}"
            )
        seen_keys.add(key)
        records.append(
            InventoryRecord(snapshot_date, product_id, quantity, location_id)
        )
    return tuple(records)


def load_transactions(
    path: Path, known_product_ids: set[str]
) -> tuple[TransactionLine, ...]:
    """Load transaction line items with valid dates, quantities, and products."""
    required = {
        "transaction_id",
        "transaction_date",
        "customer_id",
        "product_id",
        "quantity",
        "unit_price",
        "currency",
    }
    rows = _read_rows(path, required)
    lines: list[TransactionLine] = []

    for row_number, row in enumerate(rows, start=2):
        transaction_id = _required_text(row, "transaction_id", path, row_number)
        product_id = _required_text(row, "product_id", path, row_number)
        if product_id not in known_product_ids:
            raise DataLoadError(
                f"{path}, row {row_number}: unknown product_id {product_id}"
            )
        transaction_date = _parse_date(
            _required_text(row, "transaction_date", path, row_number),
            path,
            row_number,
            "transaction_date",
        )
        customer_id = (row.get("customer_id") or "").strip()
        try:
            quantity = int(_required_text(row, "quantity", path, row_number))
        except ValueError as error:
            raise DataLoadError(
                f"{path}, row {row_number}: quantity must be a whole number"
            ) from error
        if quantity <= 0:
            raise DataLoadError(f"{path}, row {row_number}: quantity must be positive")
        try:
            unit_price = Decimal(_required_text(row, "unit_price", path, row_number))
        except InvalidOperation as error:
            raise DataLoadError(
                f"{path}, row {row_number}: unit_price must be a decimal number"
            ) from error
        if not unit_price.is_finite() or unit_price < 0:
            raise DataLoadError(
                f"{path}, row {row_number}: unit_price must be finite and non-negative"
            )
        currency = _required_text(row, "currency", path, row_number)
        lines.append(
            TransactionLine(
                transaction_id,
                transaction_date,
                customer_id,
                product_id,
                quantity,
                unit_price,
                currency,
            )
        )
    if not lines:
        raise DataLoadError(f"{path}: transaction data must contain at least one line")
    return tuple(lines)


def load_datasets(
    products_path: Path, inventory_path: Path, transactions_path: Path
) -> DatasetBundle:
    """Load the catalog first, then validate inventory and transaction references."""
    products = load_products(products_path)
    known_product_ids = set(products)
    inventory_records = load_inventory(inventory_path, known_product_ids)
    transaction_lines = load_transactions(transactions_path, known_product_ids)
    return DatasetBundle(products, inventory_records, transaction_lines)
