"""Synthetic W2-03 evidence identity policy; no real namespace is approved."""

from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass
from typing import Protocol
from urllib.parse import urlsplit

from egis_soc.governance.integrity import canonical_bytes


SYNTHETIC_IDENTITY_VERSION = "synthetic-evidence-identity-v1"
_SHA = re.compile(r"[0-9a-f]{64}\Z")


@dataclass(frozen=True, slots=True)
class IdentityInputs:
    candidate_id: str
    artifact_reference: str
    artifact_sha256: str
    member_name: str | None
    member_sha256: str | None
    ordinal: int
    byte_offset: int
    byte_length: int
    raw_sha256: str
    tenant_id: str
    incident_id: str

    def __post_init__(self) -> None:
        uri = urlsplit(self.artifact_reference)
        synthetic_uri = ((uri.scheme == "homelab" and uri.netloc == "synthetic")
                         or (uri.scheme == "https" and (uri.hostname or "").endswith(".invalid")))
        if (not self.candidate_id.startswith("SYN-") or not synthetic_uri
                or not all(isinstance(value, str) and value.strip()
                           for value in (self.candidate_id, self.tenant_id, self.incident_id))
                or not all(isinstance(value, str) and _SHA.fullmatch(value)
                           for value in (self.artifact_sha256, self.raw_sha256))
                or (self.member_name is None) != (self.member_sha256 is None)
                or (self.member_sha256 is not None
                    and (not self.member_name or not _SHA.fullmatch(self.member_sha256)))
                or type(self.ordinal) is not int or self.ordinal < 1
                or type(self.byte_offset) is not int or self.byte_offset < 0
                or type(self.byte_length) is not int or self.byte_length < 1):
            raise ValueError("identity needs exact synthetic artifact, locator, bytes and scope")


@dataclass(frozen=True, slots=True)
class EvidenceIdentity:
    evidence_id: str
    source_event_key: str
    policy_version: str


class EvidenceIdentityPolicy(Protocol):
    def allocate(self, inputs: IdentityInputs) -> EvidenceIdentity: ...


class SyntheticIdentityPolicy:
    """Only test namespace accepted by the W2-03 synthetic index."""

    version = SYNTHETIC_IDENTITY_VERSION

    def allocate(self, inputs: IdentityInputs) -> EvidenceIdentity:
        if not isinstance(inputs, IdentityInputs):
            raise TypeError("validated identity inputs are required")
        source_payload = {
            "version": self.version,
            "candidate_id": inputs.candidate_id,
            "artifact_reference": inputs.artifact_reference,
            "artifact_sha256": inputs.artifact_sha256,
            "member_name": inputs.member_name,
            "member_sha256": inputs.member_sha256,
            "ordinal": inputs.ordinal,
            "byte_offset": inputs.byte_offset,
            "byte_length": inputs.byte_length,
            "raw_sha256": inputs.raw_sha256,
        }
        source_digest = hashlib.sha256(canonical_bytes(source_payload)).hexdigest()
        source_key = f"SYN-SRC1-{source_digest}"
        scoped_digest = hashlib.sha256(canonical_bytes({
            "version": self.version, "source_event_key": source_key,
            "tenant_id": inputs.tenant_id, "incident_id": inputs.incident_id,
        })).hexdigest()
        return EvidenceIdentity(f"SYN-EV1-{scoped_digest}", source_key, self.version)
