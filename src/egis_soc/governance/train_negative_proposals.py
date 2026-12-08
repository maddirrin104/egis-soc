"""Deterministic train-only claim mutations requiring fresh S/C/I review."""

from __future__ import annotations

import hashlib
import random

from egis_soc.governance.integrity import canonical_bytes


def propose_train_mutation(bundle: dict[str, object], pair: dict[str, object],
                           *, seed: int, replacement: str) -> dict[str, object]:
    """Mutate one fixed-evidence claim without assigning a support label.

    The caller supplies an explicit replacement token. This utility never
    accesses test/OOD material and cannot create gold or a decided label.
    """
    if (bundle.get("status") != "UNREVIEWED_DEVELOPMENT"
            or bundle.get("partition") != "train_designated_grouped"
            or bundle.get("lineage_group") != "PDS01_ALL"
            or pair.get("incident_id") != bundle.get("incident_id")
            or pair.get("tenant_id") != bundle.get("tenant_id")
            or pair.get("annotation_source") != "AI_PROPOSED"
            or pair.get("human_label") != "UNREVIEWED"
            or pair.get("gold_status") != "NOT_GOLD"
            or not set(pair.get("evidence_ids", ())) <= set(bundle.get("evidence_ids", ()))
            or type(seed) is not int or type(replacement) is not str
            or not replacement or any(character in replacement for character in "\r\n\t")):
        raise ValueError("mutation_requires_train_only_unreviewed_scope")
    claim = pair.get("claim")
    if type(claim) is not str or not claim:
        raise ValueError("mutation_claim_invalid")
    words = claim.split()
    start = words.index("as") + 1 if "as" in words else 0
    candidates = [index for index in range(start, len(words))
                  for word in (words[index],)
                  if len(word) >= 4 and word.strip(".,:;\"'") != replacement]
    if not candidates:
        raise ValueError("mutation_has_no_target")
    index = candidates[random.Random(seed).randrange(len(candidates))]
    parent_token = words[index]
    words[index] = replacement
    mutated = " ".join(words)
    if mutated == claim:
        raise ValueError("mutation_is_identical")
    digest = hashlib.sha256(canonical_bytes({
        "parent_pair_id": pair["pair_id"], "seed": seed,
        "replacement": replacement, "mutated_claim": mutated,
    })).hexdigest()
    return {
        "proposal_id": "PDS01-TRAIN-MUT1-" + digest,
        "parent_pair_id": pair["pair_id"],
        "parent_evidence_ids": list(pair["evidence_ids"]),
        "incident_id": bundle["incident_id"], "tenant_id": bundle["tenant_id"],
        "partition": "train_designated_grouped", "lineage_group": "PDS01_ALL",
        "claim": mutated, "seed": seed, "replaced_token": parent_token,
        "replacement": replacement, "proposed_label": "UNJUDGED",
        "human_label": "UNREVIEWED", "gold_status": "NOT_GOLD",
        "requires_fixed_evidence_sci_review": True,
    }
