"""Focused tests for data loading, pair discovery, and persisted outputs."""

import csv
import json
import tempfile
import unittest
from datetime import date
from decimal import Decimal
from pathlib import Path

from katara.data_loader import DataLoadError, load_datasets, load_transactions
from katara.knowledge_base import save_knowledge_base
from katara.models import Product, TransactionLine
from katara.relationship_engine import discover_relationships
from katara.report_generator import (
    write_relationship_csv,
    write_relationship_markdown,
)


class DataLoaderTests(unittest.TestCase):
    def test_loads_catalog_inventory_and_transaction_lines(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            (root / "products.csv").write_text(
                "product_id,product_name,category,unit\n"
                "P1,Garri,Staples,kg\nP2,Sugar,Sweeteners,kg\n",
                encoding="utf-8",
            )
            (root / "inventory.csv").write_text(
                "snapshot_date,product_id,quantity_on_hand,location_id\n"
                "2026-01-01,P1,12,SHOP-01\n",
                encoding="utf-8",
            )
            (root / "transactions.csv").write_text(
                "transaction_id,transaction_date,customer_id,product_id,"
                "quantity,unit_price,currency\n"
                "T1,2026-01-01,C1,P1,2,8.50,GHS\n"
                "T1,2026-01-01,C1,P2,1,18.00,GHS\n",
                encoding="utf-8",
            )

            bundle = load_datasets(
                root / "products.csv",
                root / "inventory.csv",
                root / "transactions.csv",
            )

            self.assertEqual(len(bundle.products), 2)
            self.assertEqual(len(bundle.inventory_records), 1)
            self.assertEqual(len(bundle.transaction_lines), 2)

    def test_rejects_transaction_product_missing_from_catalog(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            path = Path(temporary_directory) / "transactions.csv"
            path.write_text(
                "transaction_id,transaction_date,customer_id,product_id,"
                "quantity,unit_price,currency\n"
                "T1,2026-01-01,,UNKNOWN,1,2.50,GHS\n",
                encoding="utf-8",
            )

            with self.assertRaisesRegex(DataLoadError, "unknown product_id UNKNOWN"):
                load_transactions(path, {"P1"})


class RelationshipEngineTests(unittest.TestCase):
    def setUp(self) -> None:
        self.products = {
            "P1": Product("P1", "Garri", "Staples", "kg"),
            "P2": Product("P2", "Sugar", "Sweeteners", "kg"),
            "P3": Product("P3", "Milk", "Dairy", "litre"),
        }
        self.lines = (
            self._line("T1", "P1"),
            self._line("T1", "P1"),
            self._line("T1", "P2"),
            self._line("T1", "P3"),
            self._line("T2", "P1"),
            self._line("T2", "P2"),
            self._line("T3", "P1"),
            self._line("T3", "P3"),
            self._line("T4", "P2"),
            self._line("T4", "P3"),
            self._line("T5", "P1"),
            self._line("T5", "P2"),
        )

    @staticmethod
    def _line(transaction_id: str, product_id: str) -> TransactionLine:
        return TransactionLine(
            transaction_id,
            date(2026, 1, 1),
            "",
            product_id,
            1,
            Decimal("1.00"),
            "GHS",
        )

    def test_counts_each_pair_once_per_transaction_and_calculates_metrics(self) -> None:
        relationships = discover_relationships(self.lines, self.products)
        garri_sugar = next(
            item
            for item in relationships
            if {item.product_a_id, item.product_b_id} == {"P1", "P2"}
        )

        self.assertEqual(garri_sugar.occurrences, 3)
        self.assertEqual(garri_sugar.support_percent, 60.0)
        self.assertEqual(garri_sugar.confidence_percent, 75.0)
        self.assertEqual(garri_sugar.strength, "strong")
        self.assertEqual(garri_sugar.confidence_level, "high")

    def test_minimum_occurrences_filters_rare_pairs(self) -> None:
        relationships = discover_relationships(
            self.lines, self.products, min_occurrences=3
        )

        self.assertEqual(len(relationships), 1)
        self.assertEqual(relationships[0].occurrences, 3)

    def test_rejects_zero_minimum_occurrences(self) -> None:
        with self.assertRaisesRegex(ValueError, "at least 1"):
            discover_relationships(self.lines, self.products, min_occurrences=0)


class OutputTests(unittest.TestCase):
    def test_writes_json_knowledge_base_and_both_reports(self) -> None:
        products = {
            "P1": Product("P1", "Garri", "Staples", "kg"),
            "P2": Product("P2", "Sugar", "Sweeteners", "kg"),
        }
        lines = (
            _transaction_line("T1", "P1"),
            _transaction_line("T1", "P2"),
            _transaction_line("T2", "P1"),
            _transaction_line("T2", "P2"),
        )
        relationships = discover_relationships(lines, products)

        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            knowledge_path = root / "knowledge" / "relationships.json"
            csv_path = root / "reports" / "relationships.csv"
            markdown_path = root / "reports" / "relationships.md"
            save_knowledge_base(knowledge_path, relationships, 2, 2)
            write_relationship_csv(csv_path, relationships)
            write_relationship_markdown(markdown_path, relationships, 2, 2)

            saved = json.loads(knowledge_path.read_text(encoding="utf-8"))
            with csv_path.open(encoding="utf-8", newline="") as report_file:
                csv_rows = list(csv.DictReader(report_file))
            markdown = markdown_path.read_text(encoding="utf-8")

            self.assertEqual(saved["transaction_count"], 2)
            self.assertEqual(saved["relationships"][0]["occurrences"], 2)
            self.assertEqual(len(csv_rows), 1)
            self.assertIn("Garri", markdown)
            self.assertIn("Sugar", markdown)


def _transaction_line(transaction_id: str, product_id: str) -> TransactionLine:
    return TransactionLine(
        transaction_id,
        date(2026, 1, 1),
        "",
        product_id,
        1,
        Decimal("1.00"),
        "GHS",
    )


if __name__ == "__main__":
    unittest.main()
