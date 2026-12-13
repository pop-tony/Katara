"""Rebuild the deterministic SME sample CSV files used by Katara Batch 1."""

import csv
import random
from datetime import date, timedelta
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = ROOT / "data"

PRODUCTS = [
    ("P001", "Garri", "Staples", "kg", "8.50"),
    ("P002", "Sugar", "Sweeteners", "kg", "18.00"),
    ("P003", "Milk", "Dairy", "litre", "15.00"),
    ("P004", "Rice", "Grains", "kg", "22.00"),
    ("P005", "Cooking Oil", "Cooking", "litre", "28.00"),
    ("P006", "Bread", "Bakery", "loaf", "12.00"),
    ("P007", "Tea", "Beverages", "box", "20.00"),
    ("P008", "Flour", "Baking", "kg", "16.00"),
    ("P009", "Eggs", "Poultry", "tray", "45.00"),
    ("P010", "Tomato Paste", "Canned Goods", "tin", "7.00"),
    ("P011", "Beans", "Legumes", "kg", "25.00"),
    ("P012", "Salt", "Seasoning", "kg", "5.00"),
    ("P013", "Onions", "Produce", "kg", "10.00"),
    ("P014", "Sardines", "Canned Goods", "tin", "9.00"),
    ("P015", "Milo", "Beverages", "tin", "32.00"),
    ("P016", "Butter", "Dairy", "pack", "14.00"),
    ("P017", "Spaghetti", "Pasta", "pack", "11.00"),
    ("P018", "Chicken", "Frozen Foods", "pack", "55.00"),
    ("P019", "Soap", "Household", "bar", "6.00"),
    ("P020", "Bottled Water", "Beverages", "bottle", "3.00"),
]


def write_csv(path: Path, headers: list[str], rows: list[dict[str, object]]) -> None:
    with path.open("w", encoding="utf-8", newline="") as output_file:
        writer = csv.DictWriter(output_file, fieldnames=headers)
        writer.writeheader()
        writer.writerows(rows)


def build_transactions() -> list[dict[str, object]]:
    randomizer = random.Random(17)
    prices = {product[0]: product[4] for product in PRODUCTS}
    product_ids = [product[0] for product in PRODUCTS]
    transactions: list[dict[str, object]] = []
    start_date = date(2026, 1, 1)

    for number in range(1, 201):
        basket: set[str] = set()
        if number % 2 == 0:
            basket.update(("P001", "P002"))
        if number % 3 == 0:
            basket.update(("P004", "P005"))
        if number % 4 == 0:
            basket.update(("P006", "P007"))
        if number % 5 == 0:
            basket.update(("P003", "P002"))
        while len(basket) < 2:
            basket.add(randomizer.choice(product_ids))
        for _ in range(randomizer.randint(0, 2)):
            basket.add(randomizer.choice(product_ids))

        transaction_id = f"T{number:04d}"
        transaction_date = start_date + timedelta(days=(number - 1) % 30)
        customer_id = f"C{randomizer.randint(1, 35):03d}"
        for product_id in sorted(basket):
            transactions.append(
                {
                    "transaction_id": transaction_id,
                    "transaction_date": transaction_date.isoformat(),
                    "customer_id": customer_id,
                    "product_id": product_id,
                    "quantity": randomizer.randint(1, 4),
                    "unit_price": prices[product_id],
                    "currency": "GHS",
                }
            )
    return transactions


def main() -> None:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    product_rows = [
        {
            "product_id": product_id,
            "product_name": name,
            "category": category,
            "unit": unit,
        }
        for product_id, name, category, unit, _ in PRODUCTS
    ]
    write_csv(
        DATA_DIR / "products.csv",
        ["product_id", "product_name", "category", "unit"],
        product_rows,
    )

    inventory_rows: list[dict[str, object]] = []
    first_snapshot = date(2026, 1, 1)
    for day in range(5):
        snapshot_date = first_snapshot + timedelta(days=day)
        for product_id, *_ in PRODUCTS:
            inventory_rows.append(
                {
                    "snapshot_date": snapshot_date.isoformat(),
                    "product_id": product_id,
                    "quantity_on_hand": 20 + ((day * 7 + int(product_id[1:])) % 81),
                    "location_id": "SHOP-01",
                }
            )
    write_csv(
        DATA_DIR / "inventory.csv",
        ["snapshot_date", "product_id", "quantity_on_hand", "location_id"],
        inventory_rows,
    )
    transaction_rows = build_transactions()
    write_csv(
        DATA_DIR / "transactions.csv",
        [
            "transaction_id",
            "transaction_date",
            "customer_id",
            "product_id",
            "quantity",
            "unit_price",
            "currency",
        ],
        transaction_rows,
    )
    print(
        "Generated 20 products, "
        f"{len(inventory_rows)} inventory records, "
        f"200 transaction baskets ({len(transaction_rows)} line items)."
    )


if __name__ == "__main__":
    main()
