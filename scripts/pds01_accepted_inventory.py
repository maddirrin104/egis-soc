"""Validate the pinned accepted PDS-01 snapshot and print aggregate counts only."""

from __future__ import annotations

import argparse
import json
from collections import Counter
from pathlib import Path

from egis_soc.pds01.accepted_development import (
    ACCEPTED_FILE_HASHES, load_accepted_development_bundle,
    load_reviewed_development_rows,
)


def inventory(root: Path) -> dict[str, object]:
    seen: set[str] = set()
    labels: Counter[str] = Counter()
    counts: dict[str, int] = {}
    pairs = facts = 0
    for group in sorted(ACCEPTED_FILE_HASHES):
        case = load_accepted_development_bundle(root, group)
        rows = load_reviewed_development_rows(root, group)
        ids = set(case.bundle.evidence_ids)
        if ids & seen:
            raise ValueError("cross_incident_evidence_overlap")
        seen.update(ids)
        counts[group] = len(ids)
        pairs += len(rows.pairs)
        facts += len(rows.facts)
        labels.update(row["label"] for row in rows.pairs)
    return {
        "scope": "AI_ASSISTED_SOLO_DEVELOPMENT_NOT_GOLD",
        "lineage_group": "PDS01_ALL",
        "original_m1_accepted": 0,
        "incident_counts": counts,
        "evidence_count": len(seen),
        "reviewed_development_pairs": pairs,
        "reviewed_development_facts": facts,
        "development_pair_labels": dict(sorted(labels.items())),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, required=True)
    args = parser.parse_args()
    print(json.dumps(inventory(args.root), sort_keys=True, indent=2))


if __name__ == "__main__":
    main()
