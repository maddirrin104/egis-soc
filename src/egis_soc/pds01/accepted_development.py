"""Read-only, hash-pinned PDS-01 development bundles and scoped events.

The bundle loader exposes only incident membership. Reviewed judgments are never
part of its return value and must be requested through the explicit review API.
The owner separately approved development-only model use under D-035.
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from pathlib import Path
from types import MappingProxyType
from typing import Mapping

from egis_soc.development_data import DevelopmentData, load_private_pds01_group
from egis_soc.schemas import IncidentBundle
from egis_soc.sources.real_identity_preview import (
    V3_POLICY_VERSION, V2_REPOSITORY, V2_REVISION,
    preview_scoped_id_v3, preview_source_id_v3,
)


ACCEPTANCE_SHA256 = "496289b2203d9162a93fc2c49ec7f5bd3f74335d38e7b2c5e5a99ee38f453ec9"
ACCEPTANCE_NAME = (
    "acceptance-a92fe6524d2d6ddcd25c8d27089ebaa38908007972f5dec9b414d5ea5a6e7358-"
    "496289b2203d9162a93fc2c49ec7f5bd3f74335d38e7b2c5e5a99ee38f453ec9.json"
)
FILE_NAMES = ("incident-bundle.json", "reviewed-pairs.jsonl", "reviewed-facts.jsonl")
ACCEPTED_FILE_HASHES: Mapping[str, tuple[str, str, str]] = MappingProxyType({
    "S01": ("c24937149d57149a276f0b578611504637bb0e8433b91e58e5e09b79d7af34e2", "4c93430582597a15c4ce9bebc646406ae2f2aeb9c7f093789989aba2f2835c33", "0ed90153db05851da573fa9c151d689917bdf0f014c0bc179e458425b30dba8c"),
    "S02": ("f2cb92f358c6565f52b7ee3ca5b0479d8e84d8fe1c9e31d6e9f0e4c691d96e6f", "ec971b02c0a964671300ca49b4c2406d1c0566a9d369c8991e587ad72340ad0c", "c3f6e1746efccc6b78c1f519133e7fa31c13f15b1dd7c3b4c010c15bae047e0d"),
    "S03": ("fede7d3c47d63563c3aed708c54c737c5f12510b9a6a25172a3e8827abc0da08", "9fd40d2b9ca717b6844da2d4f1f222bea1e79a5e2413df30e0144acfbdde1e98", "4cf7bf98283d1297ecd2c4f19576df37d5b297fb86c88956a5c197668111ee66"),
    "S05": ("f2c88686c5c4569633a08360cf9942c07bad421d7348463b9abb3007a1b5a5e1", "6ff15a8e068df4d7d01752e5bdf133998865d8266fd2e08da942494eaea42f59", "fd3db38b5dc6f6acd437ba095d09d8d6f628af9b24dbb71e52dff5ac6cc87728"),
    "S06": ("1a84f1e3624de973b6dc2ee0219283ded30683c61598032d15f2bec1faadc606", "912cb7ab3ad1051c497728e7995a211adda7cec7468c8352988381e8d38d30c2", "c27df79ec6a65f06f5d492a97a7435ca18609e4b7ed68356900bede5ae7bac4b"),
    "S07": ("d1596b1e78153465375590d913862b57246082441338a3e4369d635985f439a6", "efada2c228f5b64155e35f3e937acd91537c1045f73e88334d9c4cd44aad151b", "1d46794d1099c618e643ad0edf0c0fe923242e4e99b4b248186ead1e9fab4eb3"),
    "S08": ("d6980585b49ba2e6294cfe480efad864f55273098aa1a95d24c610a8bec79009", "3b7a90cbb581b85be6dc9ae74919213edc214c52e9719a2fa2142de41a552eae", "ab0160eadc09615d44dc6f4a11f8e5224e0f41cf605cb315a7facaffb80cc4bc"),
    "S10": ("29a94f51e377e85aa2048a2b9188c8d0478af09bca922b5e19eec4ea049601e2", "2bad63644ac9d0f0a50a7b773a6341f5c110bb0c11484377c80723a74d6e2613", "36be9ba6bfd5487d10bb916e9d3b4fc2100b80b11dcb72e31023018c3b8314b2"),
    "S11": ("7b6e59734614c952e6f087d964b9e0d8a88a331afab7d76a33bcaddacff7faa0", "5cb7ccf04e10a21bbaac7628e62987b10cda5537cf688d2851758c18487cae63", "a0b30ed374fb7f796e6a4c275ef719bc6eaff99e5d4197e2e33e5f83a48af624"),
    "S12": ("1790fe3b30a4605fc57c73549b86fda50c00a188d137f1f77e96525e7ea87e31", "3eff2577270b2fea3e06c539e01b59d960c48750bd3e50ce7a422c43fc61b6b8", "cda6bd749496d7f1da7d421c86cb2922ef5d0338102f5733992b2f0ede3691f9"),
})


@dataclass(frozen=True, slots=True)
class AcceptedDevelopmentBundle:
    bundle: IncidentBundle
    acceptance_sha256: str
    lineage_group: str = "PDS01_ALL"
    partition: str = "train_designated_grouped"
    evaluation_gold: bool = False


@dataclass(frozen=True, slots=True)
class ReviewedDevelopmentRows:
    """Development judgments for explicit diagnostic/review use only."""

    pairs: tuple[Mapping[str, object], ...]
    facts: tuple[Mapping[str, object], ...]
    evaluation_gold: bool = False


def _checked_bytes(path: Path, digest: str) -> bytes:
    if path.is_symlink() or not path.is_file():
        raise ValueError("linked_or_missing_accepted_file")
    data = path.read_bytes()
    if hashlib.sha256(data).hexdigest() != digest:
        raise ValueError("accepted_file_hash_mismatch")
    return data


def _freeze(value: object) -> object:
    if isinstance(value, dict):
        return MappingProxyType({key: _freeze(item) for key, item in value.items()})
    if isinstance(value, list):
        return tuple(_freeze(item) for item in value)
    return value


def _load(root: Path, group: str) -> tuple[IncidentBundle, Path]:
    if group not in ACCEPTED_FILE_HASHES:
        raise ValueError("unapproved_pds01_group")
    root = Path(root)
    folder = root / group
    if root.is_symlink() or folder.is_symlink():
        raise ValueError("linked_accepted_path")
    report = json.loads(_checked_bytes(root / ACCEPTANCE_NAME, ACCEPTANCE_SHA256))
    if (report.get("version") != "pds01-reviewed-development-acceptance-1"
            or report.get("accepted_dev_pilot_count") != 10
            or report.get("original_m1_accepted_count") != 0
            or report.get("fixed_population_version") != "v2"
            or len(report.get("scenario_results", [])) != 10
            or {row["scenario"] for row in report["scenario_results"]}
            != set(ACCEPTED_FILE_HASHES)):
        raise ValueError("invalid_accepted_report")
    bundle = IncidentBundle.model_validate_json(
        _checked_bytes(folder / FILE_NAMES[0], ACCEPTED_FILE_HASHES[group][0]))
    result = next(row for row in report["scenario_results"] if row["scenario"] == group)
    if (not result.get("accepted_dev_pilot")
            or result.get("incident_id") != bundle.incident_id
            or result.get("evidence_count") != len(bundle.evidence_ids)
            or len(set(bundle.evidence_ids)) != len(bundle.evidence_ids)
            or bundle.incident_id != f"PDS01-DEV-{group}-v1"
            or bundle.tenant_id != "PDS01-AR-eac2f8f675ec"
            or bundle.environment_id != "A-DEV-PDS01"
            or bundle.source_dataset != "splunk-attack-data-pds01"
            or bundle.scenario_family != group):
        raise ValueError("invalid_accepted_bundle_scope")
    return bundle, folder


def load_accepted_development_bundle(root: Path, group: str) -> AcceptedDevelopmentBundle:
    """Load pinned incident membership without annotation labels or source text."""
    bundle, _ = _load(root, group)
    return AcceptedDevelopmentBundle(bundle, ACCEPTANCE_SHA256)


def load_accepted_development_events(
    accepted_root: Path, provisional_root: Path, group: str,
) -> DevelopmentData:
    """Bind pinned normalized events to all accepted v3 IDs in one incident.

    Provisional event fields are the source-derived, redacted projection. The
    provisional ID, annotation rows and proposal metadata are never returned.
    Exact v3 source/scoped IDs are recomputed and must equal the accepted bundle.
    Load one group once per run, then reuse it for retrieval and pair subsets.
    """
    accepted = load_accepted_development_bundle(accepted_root, group).bundle
    provisional = load_private_pds01_group(provisional_root, group)
    expected = set(accepted.evidence_ids)
    mapped: list[Mapping[str, object]] = []
    seen: set[str] = set()
    for event in provisional.events:
        source_payload = {
            "policy_version": V3_POLICY_VERSION,
            "repository": V2_REPOSITORY,
            "upstream_revision": V2_REVISION,
            "candidate_id": group,
            "artifact_path": event["repository_path"],
            "artifact_sha256": event["artifact_sha256"],
            "member_name": None, "member_sha256": None,
            "record_kind": "xml_record",
            "ordinal": event["ordinal"],
            "byte_offset": event["byte_offset"],
            "byte_length": event["byte_length"],
            "raw_sha256": event["raw_sha256"],
        }
        source_id = preview_source_id_v3(source_payload)
        evidence_id = preview_scoped_id_v3({
            "policy_version": V3_POLICY_VERSION,
            "source_event_key": source_id,
            "tenant_id": accepted.tenant_id,
            "incident_id": accepted.incident_id,
        })
        if evidence_id not in expected or evidence_id in seen:
            raise ValueError("provisional_to_accepted_identity_mismatch")
        seen.add(evidence_id)
        mapped.append(_freeze({
            "evidence_id": evidence_id,
            "incident_id": accepted.incident_id,
            "tenant_id": accepted.tenant_id,
            "source_ref": event["source_ref"],
            "source_key": event["source_key"],
            "repository_path": event["repository_path"],
            "artifact_sha256": event["artifact_sha256"],
            "raw_sha256": event["raw_sha256"],
            "ordinal": event["ordinal"],
            "byte_offset": event["byte_offset"],
            "byte_length": event["byte_length"],
            "raw_message_ref": "real-occurrence:" + source_id,
            "timestamp_utc": event["timestamp_utc"],
            "timestamp_original": event["timestamp_original"],
            "provider": event["provider"],
            "channel": event["channel"],
            "host": event["host"],
            "event_id": event["event_id"],
            "event_record_id": event["event_record_id"],
            "event_data": event["event_data"],
        }))
    if seen != expected or len(mapped) != len(accepted.evidence_ids):
        raise ValueError("accepted_evidence_membership_incomplete")
    return DevelopmentData(
        accepted.incident_id, accepted.tenant_id,
        "train_designated_grouped", "PDS01_ALL", "PDS-01",
        ACCEPTANCE_SHA256, tuple(mapped),
    )


def select_accepted_evidence(data: DevelopmentData, evidence_ids: tuple[str, ...]
                             ) -> DevelopmentData:
    """Build a small fixed evidence set for one reviewed development pair."""
    if (data.manifest_sha256 != ACCEPTANCE_SHA256
            or data.source_dataset != "PDS-01"
            or not evidence_ids or len(set(evidence_ids)) != len(evidence_ids)):
        raise ValueError("invalid_accepted_pair_input")
    selected = tuple(data.resolve(item, incident_id=data.incident_id,
                                  tenant_id=data.tenant_id) for item in evidence_ids)
    return DevelopmentData(data.incident_id, data.tenant_id, data.partition,
                           data.lineage_group, data.source_dataset,
                           data.manifest_sha256, selected)


def load_reviewed_development_rows(root: Path, group: str) -> ReviewedDevelopmentRows:
    """Explicitly load development-only judgments; never use as evaluation gold."""
    bundle, folder = _load(root, group)
    pair_bytes = _checked_bytes(folder / FILE_NAMES[1], ACCEPTED_FILE_HASHES[group][1])
    fact_bytes = _checked_bytes(folder / FILE_NAMES[2], ACCEPTED_FILE_HASHES[group][2])
    evidence_ids = set(bundle.evidence_ids)
    def parse_rows(raw: bytes, id_key: str, expected: int) -> tuple[Mapping[str, object], ...]:
        rows = tuple(json.loads(line) for line in raw.splitlines())
        ids = [row.get(id_key) for row in rows]
        if len(rows) != expected or len(set(ids)) != expected:
            raise ValueError("reviewed_row_count_or_identity_mismatch")
        for row in rows:
            refs = row.get("evidence_ids")
            if (row.get("incident_id") != bundle.incident_id
                    or row.get("tenant_id") != bundle.tenant_id
                    or row.get("evaluation_gold") is not False
                    or row.get("annotation_source") != "human_reviewed_development_only"
                    or not isinstance(refs, list) or not refs
                    or not set(refs) <= evidence_ids):
                raise ValueError("reviewed_row_scope_or_gold_mismatch")
        return tuple(_freeze(row) for row in rows)
    return ReviewedDevelopmentRows(parse_rows(pair_bytes, "pair_id", 5),
                                   parse_rows(fact_bytes, "fact_id", 2))
