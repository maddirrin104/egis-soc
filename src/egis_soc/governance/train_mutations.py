"""W2-11 synthetic train-only claim mutations awaiting independent S/C/I review."""

from __future__ import annotations

import hashlib
from dataclasses import dataclass
from typing import Literal

from egis_soc.governance.development_lineage import DevelopmentLineageAudit
from egis_soc.governance.integrity import canonical_bytes
from egis_soc.governance.lineage import LineageRecord
from egis_soc.schemas import ClaimEvidencePair


MutationField = Literal["host", "process", "outcome", "time"]


@dataclass(frozen=True, slots=True)
class MutationCandidate:
    mutation_id: str
    parent_pair_id: str
    claim: str
    evidence_ids: tuple[str, ...]
    field: MutationField
    seed: int
    label: None
    lineage: LineageRecord


def propose_train_mutation(
    audit: DevelopmentLineageAudit, pair: ClaimEvidencePair, *,
    field: MutationField, start: int, expected: str, replacement: str, seed: int,
) -> MutationCandidate:
    """Replace one explicit span; leave the label unset for evidence review.

    This is limited to generated synthetic development fixtures. The caller must
    supply the exact span and a W2-09-audited train pair. No event is fabricated,
    and the fixed evidence set is inherited without changing its contents.
    """
    if type(pair) is not ClaimEvidencePair or pair.annotation_source != "synthetic_train_reviewed":
        raise PermissionError("only non-gold synthetic train pairs may be mutated")
    if field not in ("host", "process", "outcome", "time"):
        raise ValueError("unsupported mutation field")
    if type(seed) is not int or seed < 0 or type(start) is not int:
        raise ValueError("seed and span start must be nonnegative integers")
    if not expected or not replacement or expected == replacement:
        raise ValueError("mutation needs distinct nonempty span values")
    if start < 0 or pair.claim[start:start + len(expected)] != expected:
        raise ValueError("expected span does not match the parent claim")
    audit.require_train_mutation(pair.pair_id)
    parent = audit.graph.records[pair.pair_id]
    if parent.kind != "pair" or not parent.artifact_id.startswith("SYN-"):
        raise PermissionError("mutation parent must be a synthetic train pair")
    pilots = [pilot.validated.bundle for pilot in audit.pilots
              if (pilot.validated.bundle.incident_id, pilot.validated.bundle.tenant_id)
              == (pair.incident_id, pair.tenant_id)]
    if (len(pilots) != 1 or not pair.evidence_ids
            or not set(pair.evidence_ids) <= set(pilots[0].evidence_ids)
            or (parent.incident_id, parent.tenant_id) != (pair.incident_id, pair.tenant_id)
            or parent.environment != "A"):
        raise PermissionError("pair scope or fixed evidence does not match the audited pilot")
    claim = pair.claim[:start] + replacement + pair.claim[start + len(expected):]
    digest = hashlib.sha256(canonical_bytes({
        "version": "synthetic-w2-11-v1", "graph": audit.lineage_graph_sha256,
        "parent": pair.pair_id, "parent_claim": pair.claim,
        "evidence_ids": list(pair.evidence_ids), "field": field,
        "start": start, "expected": expected, "replacement": replacement,
        "seed": seed,
    })).hexdigest()
    mutation_id = f"SYN-MUT-{digest}"
    lineage = LineageRecord(
        artifact_id=mutation_id, kind="mutation",
        incident_id=parent.incident_id, tenant_id=parent.tenant_id,
        environment=parent.environment, parent_ids=(parent.artifact_id,),
        rights_basis="inherited", rights_inherited_from=parent.artifact_id,
        rights_evidence_ref=f"synthetic:mutation:{digest}",
    )
    return MutationCandidate(mutation_id, pair.pair_id, claim, pair.evidence_ids,
                             field, seed, None, lineage)
