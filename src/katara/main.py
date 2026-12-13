"""Command-line orchestration for the Batch 1 learning run."""

import argparse
from pathlib import Path

from .data_loader import DataLoadError, load_datasets
from .knowledge_base import save_knowledge_base
from .relationship_engine import discover_relationships
from .report_generator import (
    write_relationship_csv,
    write_relationship_markdown,
)


def _project_root() -> Path:
    return Path(__file__).resolve().parents[2]


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="katara",
        description="Learn product co-purchase relationships from transaction history.",
    )
    parser.add_argument("--data-dir", type=Path, default=_project_root() / "data")
    parser.add_argument(
        "--knowledge-dir", type=Path, default=_project_root() / "knowledge"
    )
    parser.add_argument("--reports-dir", type=Path, default=_project_root() / "reports")
    parser.add_argument(
        "--min-occurrences",
        type=int,
        default=2,
        help="omit pairs appearing in fewer transactions (default: 2)",
    )
    return parser


def main(argv: list[str] | None = None) -> None:
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.min_occurrences < 1:
        parser.error("--min-occurrences must be at least 1")

    try:
        datasets = load_datasets(
            args.data_dir / "products.csv",
            args.data_dir / "inventory.csv",
            args.data_dir / "transactions.csv",
        )
    except DataLoadError as error:
        parser.error(str(error))

    relationships = discover_relationships(
        datasets.transaction_lines,
        datasets.products,
        min_occurrences=args.min_occurrences,
    )
    transaction_count = len(
        {line.transaction_id for line in datasets.transaction_lines}
    )
    save_knowledge_base(
        args.knowledge_dir / "relationships.json",
        relationships,
        transaction_count,
        args.min_occurrences,
    )
    write_relationship_csv(args.reports_dir / "relationships.csv", relationships)
    write_relationship_markdown(
        args.reports_dir / "relationships.md",
        relationships,
        transaction_count,
        args.min_occurrences,
    )

    print(f"Products loaded: {len(datasets.products)}")
    print(f"Inventory records loaded: {len(datasets.inventory_records)}")
    print(f"Transaction baskets analyzed: {transaction_count}")
    print(f"Relationships learned: {len(relationships)}")
    print(f"Knowledge base: {args.knowledge_dir / 'relationships.json'}")
    print(f"Reports: {args.reports_dir}")


if __name__ == "__main__":
    main()
