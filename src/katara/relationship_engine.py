"""Count historical co-purchases and calculate transparent association metrics."""

from collections import Counter, defaultdict
from itertools import combinations

from .models import Product, Relationship, TransactionLine


def _strength_for_support(support_percent: float) -> str:
    if support_percent >= 30:
        return "strong"
    if support_percent >= 10:
        return "medium"
    return "weak"


def _confidence_label(confidence_percent: float) -> str:
    if confidence_percent >= 60:
        return "high"
    if confidence_percent >= 30:
        return "medium"
    return "low"


def discover_relationships(
    transaction_lines: tuple[TransactionLine, ...],
    products: dict[str, Product],
    min_occurrences: int = 2,
) -> list[Relationship]:
    """Return pairs meeting the count threshold, ordered by count then ID.

    A basket is the set of distinct products in one transaction. Repeated lines
    and quantities therefore do not cause the same pair to count twice.
    """
    if min_occurrences < 1:
        raise ValueError("min_occurrences must be at least 1")
    if not transaction_lines:
        raise ValueError("At least one transaction line is required")

    basket_products: dict[str, set[str]] = defaultdict(set)
    for line in transaction_lines:
        basket_products[line.transaction_id].add(line.product_id)

    transaction_count = len(basket_products)
    product_basket_counts: Counter[str] = Counter()
    pair_counts: Counter[tuple[str, str]] = Counter()

    for product_ids in basket_products.values():
        sorted_ids = sorted(product_ids)
        product_basket_counts.update(sorted_ids)
        pair_counts.update(combinations(sorted_ids, 2))

    relationships: list[Relationship] = []
    for (product_a_id, product_b_id), occurrences in pair_counts.items():
        if occurrences < min_occurrences:
            continue

        product_a = products[product_a_id]
        product_b = products[product_b_id]
        confidence_a_to_b = occurrences / product_basket_counts[product_a_id] * 100
        confidence_b_to_a = occurrences / product_basket_counts[product_b_id] * 100
        confidence = min(confidence_a_to_b, confidence_b_to_a)
        support = occurrences / transaction_count * 100
        lift = (occurrences * transaction_count) / (
            product_basket_counts[product_a_id] * product_basket_counts[product_b_id]
        )

        relationships.append(
            Relationship(
                product_a_id=product_a_id,
                product_a_name=product_a.product_name,
                product_b_id=product_b_id,
                product_b_name=product_b.product_name,
                occurrences=occurrences,
                support_percent=round(support, 2),
                confidence_a_to_b_percent=round(confidence_a_to_b, 2),
                confidence_b_to_a_percent=round(confidence_b_to_a, 2),
                confidence_percent=round(confidence, 2),
                confidence_level=_confidence_label(confidence),
                strength=_strength_for_support(support),
                lift=round(lift, 3),
            )
        )

    return sorted(
        relationships,
        key=lambda relationship: (
            -relationship.occurrences,
            relationship.product_a_id,
            relationship.product_b_id,
        ),
    )
