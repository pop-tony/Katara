"""Persist learned product relationships as a versioned JSON knowledge file."""

import json
from datetime import datetime, timezone
from pathlib import Path

from .models import Relationship


def save_knowledge_base(
    path: Path,
    relationships: list[Relationship],
    transaction_count: int,
    min_occurrences: int,
) -> None:
    """Write the run metadata and relationship records to UTF-8 JSON."""
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "schema_version": 1,
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "transaction_count": transaction_count,
        "min_occurrences": min_occurrences,
        "relationship_count": len(relationships),
        "relationships": [relationship.to_dict() for relationship in relationships],
    }
    with path.open("w", encoding="utf-8", newline="\n") as output_file:
        json.dump(payload, output_file, ensure_ascii=False, indent=2)
        output_file.write("\n")
