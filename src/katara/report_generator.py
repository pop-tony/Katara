"""Write CSV and Markdown views of the learned relationships."""

import csv
from pathlib import Path

from .models import Relationship

REPORT_COLUMNS = [
    "product_a_id",
    "product_a_name",
    "product_b_id",
    "product_b_name",
    "occurrences",
    "support_percent",
    "confidence_a_to_b_percent",
    "confidence_b_to_a_percent",
    "confidence_percent",
    "confidence_level",
    "strength",
    "lift",
]


def write_relationship_csv(path: Path, relationships: list[Relationship]) -> None:
    """Write one row for each discovered pair."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as output_file:
        writer = csv.DictWriter(output_file, fieldnames=REPORT_COLUMNS)
        writer.writeheader()
        for relationship in relationships:
            writer.writerow(relationship.to_dict())


def write_relationship_markdown(
    path: Path,
    relationships: list[Relationship],
    transaction_count: int,
    min_occurrences: int,
) -> None:
    """Write a compact report with metric definitions and ranked pairs."""
    path.parent.mkdir(parents=True, exist_ok=True)
    lines = [
        "# Katara Batch 1 — Product Relationship Report",
        "",
        f"- Transactions analyzed: **{transaction_count}**",
        f"- Minimum pair occurrences included: **{min_occurrences}**",
        f"- Relationships reported: **{len(relationships)}**",
        "",
        "Support is the percentage of all transactions containing both products. "
        "Confidence is the lower of the two directional conditional percentages. "
        "Strength is based on support: strong at 30% or higher, medium from 10% "
        "to below 30%, and weak below 10%. These are descriptive statistics for "
        "the supplied history.",
        "",
        "| Product A | Product B | Occurrences | Support | Confidence | Confidence level | Strength | Lift |",
        "|---|---|---:|---:|---:|---|---|---:|",
    ]
    for relationship in relationships:
        lines.append(
            f"| {relationship.product_a_name} ({relationship.product_a_id}) "
            f"| {relationship.product_b_name} ({relationship.product_b_id}) "
            f"| {relationship.occurrences} "
            f"| {relationship.support_percent:.2f}% "
            f"| {relationship.confidence_percent:.2f}% "
            f"| {relationship.confidence_level} "
            f"| {relationship.strength} "
            f"| {relationship.lift:.3f} |"
        )
    if not relationships:
        lines.append("| No pairs met the minimum occurrence threshold. | | | | | | | |")
    lines.extend(
        [
            "",
            "## Interpretation",
            "",
            "A pair means both distinct products appeared in the same transaction. "
            "Occurrences count transactions, not units. A higher support means a "
            "larger share of this file's baskets contain the pair; it does not "
            "show that one product caused the purchase of the other.",
            "",
        ]
    )
    path.write_text("\n".join(lines), encoding="utf-8")
