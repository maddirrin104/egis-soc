"""Exact operational admission for one already-triaged Splunk scope.

The independent, out-of-band approval digest binds both the private policy and
the quarantine receipt. It is not a research split, PDS acceptance or gold.
"""
from dataclasses import dataclass
import argparse
import json
from pathlib import Path
import re
from urllib.parse import urlsplit

from egis_soc.development.contract import OrderedEvidence, VerifierInput
from egis_soc.development_data import DevelopmentData, _freeze
from egis_soc.development_retrieval import DevelopmentRetriever, _passage
from egis_soc.development_v2 import NLIPair
from egis_soc.homelab_splunk_v1 import PROVIDERS, SCOPE_ID, SearchPolicy, SearchScope
from egis_soc.prospective_lab_v2 import ROOT, decode, local_path, read, sha256
from egis_soc.sources.public_xml_boundary_preview import parse_xml_event

VERSION = "egis-splunk-operational-admission-v1"
ROLE = "OPERATIONAL_REVIEW_ONLY_NOT_RESEARCH"
QUARANTINE = "QUARANTINE_NOT_ADMITTED"
HASH = re.compile(r"[0-9a-f]{64}")
RECEIPT_NAME = re.compile(r"[a-f0-9]{32}\.json")
FIELDS = frozenset({
    "Image", "CommandLine", "ParentImage", "ParentCommandLine", "ProcessId",
    "ParentProcessId", "ProcessGuid", "ParentProcessGuid", "User", "UtcTime",
    "TargetUserName", "TargetDomainName", "LogonType", "IpAddress", "WorkstationName",
    "Status", "SubStatus", "LogonProcessName", "AuthenticationPackageName",
})


def fingerprint(parts):
    return sha256(json.dumps(parts, ensure_ascii=False, separators=(",", ":")).encode("utf-8"))


@dataclass(frozen=True)
class Admission:
    approval_path: str
    approval_sha256: str
    policy_path: str
    quarantine_root: str

    def load(self):
        root = local_path(self.quarantine_root)
        paths = [local_path(p) for p in (self.approval_path, self.policy_path, self.quarantine_root)]
        if (any(not Path(p).is_absolute() for p in (
                self.approval_path, self.policy_path, self.quarantine_root))
                or any(p == ROOT or p.is_relative_to(ROOT) for p in paths) or root.parent == root):
            raise ValueError("private_admission_paths_required")
        if (root / "STOP").exists() or (root / "STOP").is_symlink():
            raise PermissionError("quarantine_stopped")
        approval = decode(pinned(paths[0], self.approval_sha256, 65_536))
        if (set(approval) != {"version", "role", "authorization_id", "tenant_id", "incident_id",
                             "policy_sha256", "quarantine_file", "quarantine_sha256", "members"}
                or approval["version"] != VERSION or approval["role"] != ROLE
                or not SCOPE_ID.fullmatch(approval["authorization_id"])
                or not RECEIPT_NAME.fullmatch(approval["quarantine_file"])):
            raise ValueError("invalid_operational_approval")
        policy_doc = decode(pinned(paths[1], approval["policy_sha256"], 65_536))
        if set(policy_doc) != {"endpoint", "ca_path", "ca_sha256", "scopes"}:
            raise ValueError("unexpected_operational_policy_fields")
        scopes = tuple(SearchScope(**scope) for scope in policy_doc.pop("scopes"))
        policy = SearchPolicy(**policy_doc, scopes=scopes, token="offline-admission-check")
        identity = approval["tenant_id"], approval["incident_id"]
        scope = next((s for s in policy.scopes if (s.tenant_id, s.incident_id) == identity), None)
        if scope is None or scope.incident_id.startswith("PDS01-DEV-"):
            raise PermissionError("operational_scope_not_authorized")
        receipt = decode(pinned(root / approval["quarantine_file"], approval["quarantine_sha256"], 2_000_000))
        if (set(receipt) != {"status", "policy_sha256", "tenant_id", "incident_id", "rows"}
                or receipt["status"] != QUARANTINE or receipt["policy_sha256"] != approval["policy_sha256"]
                or (receipt["tenant_id"], receipt["incident_id"]) != identity
                or type(receipt["rows"]) is not list or not 0 < len(receipt["rows"]) < 50
                or type(approval["members"]) is not list or not approval["members"]):
            raise ValueError("invalid_or_saturated_quarantine")
        expected = {}
        for member in approval["members"]:
            if (set(member) != {"channel", "record_id", "sha256"} or member["channel"] not in PROVIDERS
                    or not re.fullmatch(r"[1-9][0-9]{0,19}", member["record_id"])
                    or not HASH.fullmatch(member["sha256"])):
                raise ValueError("invalid_operational_membership")
            key = member["channel"], member["record_id"]
            if key in expected:
                raise ValueError("duplicate_approved_member")
            expected[key] = member["sha256"]
        actual = {}
        for index, row in enumerate(receipt["rows"]):
            event, key = normalize(row, index, scope, policy, approval)
            if key in actual:
                # Exact retransmission is harmless; never choose between
                # different bytes for the same host/channel/record identity.
                if actual[key]["raw_sha256"] != event["raw_sha256"]:
                    raise ValueError("conflicting_operational_record")
                continue
            actual[key] = event
        if any(k not in actual or actual[k]["raw_sha256"] != pin for k, pin in expected.items()):
            raise PermissionError("approved_membership_or_hash_mismatch")
        events = tuple(_freeze(actual[k]) for k in sorted(expected))
        if len({event["evidence_id"] for event in events}) != len(events):
            raise ValueError("duplicate_canonical_evidence")
        data = DevelopmentData(scope.incident_id, scope.tenant_id, ROLE, ROLE, VERSION,
                               self.approval_sha256, events)
        return data


def pinned(path, expected, bound):
    raw = read(path, bound)
    if not HASH.fullmatch(expected) or sha256(raw) != expected:
        raise PermissionError("operational_artifact_digest_mismatch")
    return raw


def normalize(row, ordinal, scope, policy, approval):
    if (set(row) != {"tenant_id", "incident_id", "index", "host", "sourcetype", "status",
                    "source_payload_sha256", "record_id", "channel", "timestamp_original", "exported_xml"}
            or (row["tenant_id"], row["incident_id"], row["index"], row["host"], row["sourcetype"],
                row["status"]) != (scope.tenant_id, scope.incident_id, scope.index, scope.host,
                                   scope.sourcetype, QUARANTINE)):
        raise PermissionError("quarantine_row_scope_failed")
    xml = row["exported_xml"].encode("utf-8")
    payload_sha = sha256(xml)
    event = parse_xml_event(xml)
    start, end = scope.times()
    provider, codes = PROVIDERS[event.channel]
    if (payload_sha != row["source_payload_sha256"] or event.computer.casefold() != scope.host.casefold()
            or event.provider != provider or event.event_id not in codes
            or not start <= event.timestamp_utc < end
            or not event.timestamp_original.endswith(("Z", "+00:00"))
            or (event.channel, event.event_record_id, event.timestamp_original) != (
                row["channel"], row["record_id"], row["timestamp_original"])):
        raise PermissionError("quarantine_xml_binding_failed")
    key = event.channel, event.event_record_id
    source_key = fingerprint([policy.endpoint, scope.tenant_id, scope.index, scope.host.casefold(),
                              scope.sourcetype, event.provider, event.channel])
    evidence_id = "OPS-EV1-" + fingerprint([source_key, scope.incident_id, event.event_record_id, payload_sha])
    locator = f"quarantine://{approval['quarantine_sha256']}/rows/{ordinal}/exported_xml"
    # Original timestamp and UTF-8 XML remain in the pinned private receipt.
    # No measured cross-source clock relationship is assumed.
    return {"evidence_id": evidence_id, "tenant_id": scope.tenant_id, "incident_id": scope.incident_id,
            "source_dataset": VERSION, "source_key": source_key, "source_ref": locator,
            "raw_message_ref": locator, "source_endpoint_host": urlsplit(policy.endpoint).hostname,
            "artifact_sha256": approval["quarantine_sha256"], "raw_sha256": payload_sha,
            "event_record_id": event.event_record_id, "timestamp_original": event.timestamp_original,
            "timestamp_utc": event.timestamp_original.replace("Z", "+00:00"),
            "timestamp_resolution_ns": 10 ** (9 - event.timestamp_precision_digits),
            "host": event.computer, "provider": event.provider, "channel": event.channel,
            "event_id": event.event_id, "event_data": {k: v for k, v in event.event_data.items() if k in FIELDS}}, key


class OperationalRetriever(DevelopmentRetriever):
    """Use the existing BM25 search without claiming a train or PDS role."""

    def __init__(self, data):
        ids = {e["evidence_id"] for e in data.events}
        if (data.source_dataset != VERSION or data.partition != ROLE or not data.manifest_sha256
                or not ids or len(ids) != len(data.events)
                or any((e["incident_id"], e["tenant_id"]) != (data.incident_id, data.tenant_id)
                       or not e["source_ref"] or not HASH.fullmatch(e["raw_sha256"]) for e in data.events)):
            raise PermissionError("operational_admitted_evidence_required")
        self._data = data

    def request(self, claim_id, claim, ids):
        return OperationalInput(self._data, NLIPair(claim_id, self._data.incident_id,
            self._data.tenant_id, claim, tuple(ids)), (), tuple(ids))


@dataclass(frozen=True)
class OperationalInput(VerifierInput):
    def __post_init__(self):
        OperationalRetriever(self.data)
        ids = self.pair.evidence_ids
        if (not ids or ids != self.citation_ids or len(set(ids)) != len(ids)
                or not self.pair.claim.strip() or self.pair.gold_status != "NOT_GOLD"
                or (self.pair.incident_id, self.pair.tenant_id) != (self.data.incident_id, self.data.tenant_id)):
            raise PermissionError("invalid_operational_claim_scope")
        ordered = tuple(OrderedEvidence(eid, _passage(self.data.resolve(
            eid, incident_id=self.pair.incident_id, tenant_id=self.pair.tenant_id)),
            self.pair.incident_id, self.pair.tenant_id) for eid in ids)
        if self.evidence and self.evidence != ordered:
            raise PermissionError("forged_operational_ordered_evidence")
        object.__setattr__(self, "evidence", ordered)


def main():
    parser = argparse.ArgumentParser(description="Validate one private operational approval offline.")
    parser.add_argument("--approval", required=True)
    parser.add_argument("--sha256", required=True)
    parser.add_argument("--policy", required=True)
    parser.add_argument("--quarantine-root", required=True)
    args = parser.parse_args()
    try:
        data = Admission(args.approval, args.sha256, args.policy, args.quarantine_root).load()
    except (ValueError, KeyError, TypeError, AttributeError, OSError):
        parser.exit(1, "operational approval or quarantine verification failed; no model or connector called\n")
    print(json.dumps({"role": ROLE, "members_verified": len(data.events), "models_called": False,
                      "live_siem_contacted": False, "approval_sha256": data.manifest_sha256}))


if __name__ == "__main__":
    main()
