"""Candidate D-021 v3 byte manifests from audited PDS-01 inventories.

The output is a proposal until the owner reviews it and pins its digest.
This module never reads raw files, approves a scope or allocates REAL IDs.
"""

from __future__ import annotations

import re

from egis_soc.governance.integrity import canonical_bytes
from egis_soc.sources.real_identity_preview import V2_REPOSITORY, V2_REVISION, _PDS01_PATHS


_SHA = re.compile(r"[0-9a-f]{64}\Z")
_ROW = frozenset({"ordinal", "byte_offset", "byte_length", "raw_sha256",
                  "event_record_id", "event_time_utc", "event_code", "channel"})


def build_candidate_v3_boundary_manifest(
    rows: list[dict[str, object]], *, candidate_id: str,
    artifact_key: str, artifact_path: str, artifact_sha256: str,
    artifact_size: int,
) -> bytes:
    """Build the complete v3 manifest from validated exact-byte locators.

    The caller must separately hash-pin this output and later replay it against
    immutable artifact bytes through the protected audited source path.
    """
    if (artifact_path not in _PDS01_PATHS.get(candidate_id, ())
            or not artifact_key.startswith(candidate_id + "-")
            or type(artifact_size) is not int or artifact_size <= 0
            or type(artifact_sha256) is not str or not _SHA.fullmatch(artifact_sha256)
            or not rows):
        raise ValueError("invalid_pds01_boundary_source")
    expected_offset = 0
    records: list[dict[str, object]] = []
    seen_record_keys: set[tuple[str, str, str]] = set()
    for ordinal, row in enumerate(rows, 1):
        if (type(row) is not dict or row.get("artifact_key") != artifact_key
                or row.get("group_key") != candidate_id
                or row.get("proposed_membership") != "UNDECIDED"
                or type(row.get("locator")) is not dict):
            raise ValueError("invalid_pds01_boundary_row")
        locator = row["locator"]
        if (locator.get("artifact_sha256") != artifact_sha256
                or locator.get("artifact_key") != artifact_key
                or locator.get("repository_path") != artifact_path
                or locator.get("ordinal") != ordinal
                or type(locator.get("byte_offset")) is not int
                or locator["byte_offset"] != expected_offset
                or type(locator.get("byte_length")) is not int
                or locator["byte_length"] <= 0
                or type(locator.get("raw_sha256")) is not str
                or not _SHA.fullmatch(locator["raw_sha256"])):
            raise ValueError("noncontiguous_or_changed_boundary")
        record = {name: locator[name] for name in _ROW}
        if (type(record["event_record_id"]) is not str
                or type(record["event_time_utc"]) is not str
                or type(record["event_code"]) is not int
                or type(record["channel"]) is not str
                or type(row.get("host")) is not str):
            raise ValueError("invalid_pds01_boundary_metadata")
        record_key = (row["host"], record["channel"], record["event_record_id"])
        if record_key in seen_record_keys:
            raise ValueError("duplicate_source_record_identity")
        seen_record_keys.add(record_key)
        expected_offset += locator["byte_length"]
        records.append(record)
    if expected_offset != artifact_size:
        raise ValueError("incomplete_pds01_boundary_manifest")
    return canonical_bytes({
        "version": "d021-v3-xml-boundaries-1",
        "candidate_id": candidate_id,
        "repository": V2_REPOSITORY,
        "artifact_path": artifact_path,
        "upstream_revision": V2_REVISION,
        "artifact_sha256": artifact_sha256,
        "member_name": None,
        "member_sha256": None,
        "record_kind": "xml_record",
        "records": records,
    })
