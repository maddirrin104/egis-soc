"""D-028 PDS-01 acquisition-only intake, separate from D-026 custody.

The approved manifest permits only private acquisition after verified custody.
This module never grants Environment A use, allocates REAL IDs, reads D-026,
or treats LOCAL_SAME_HOST_DEV_BACKUP as independent offline preservation.
"""

from __future__ import annotations

import base64
import hashlib
import json
import os
import re
import subprocess
import urllib.parse
import urllib.request
from collections import Counter
from datetime import datetime, timedelta
from pathlib import Path
from typing import BinaryIO, Callable

from egis_soc.sources.public_pilot_intake import (
    Artifact, PublicPilotIntake, PublicPilotIntakeError, REVISION,
    _GitHubRedirectHandler, _approved_host, _assert_no_links, _canonical, _file_sha,
)
from egis_soc.sources.public_xml_boundary_preview import (
    XmlBoundaryPreviewError, parse_xml_event, preview_direct_xml_lines,
)
from egis_soc.sources.real_identity_preview import _D026_PATHS
from egis_soc.pds01.scenario_review_packet import build_artifact_review_packet
from egis_soc.pds01.pds01_owner_review import build_artifact_inventory
from egis_soc.pds01.pds01_v3_ledger import V3OwnerGrant, grant_is_verified


MANIFEST_SHA256 = "882ee7a221303ba36d9414932ebdba017a46686194a3411953679542023d4786"
PACKAGE_SHA256 = "80e06bcc33301a59be0ffe733d67afc11deda68f21d91840c4a997737ee25293"
LOCAL_BACKUP_CLASSIFICATION = "LOCAL_SAME_HOST_DEV_BACKUP"
LOCAL_BACKUP_PATH = Path("D:/ml-for-cs/egis-w2-backup/pds01")
_ROW = re.compile(
    r"^\| (S\d{2}) \| `(datasets/malware/[^`]+\.log)` \| `([0-9a-f]{64})` \| ([0-9,]+) \|$"
)
_SHA = re.compile(r"[0-9a-f]{64}\Z")
_POINTER = re.compile(
    r"version https://git-lfs.github.com/spec/v1\n"
    r"oid sha256:([0-9a-f]{64})\nsize ([1-9][0-9]*)\n\Z"
)


def load_pds01_manifest(path: Path, *, expected_sha256: str = MANIFEST_SHA256,
                        expected_count: int = 16,
                        expected_groups: frozenset[str] = frozenset(
                            f"S{n:02d}" for n in range(1, 13)),
                        ) -> tuple[dict[str, Artifact], dict[str, str]]:
    """Parse the hash-pinned exact LFS table; file fragments get unique keys."""
    _assert_no_links(path)
    content = path.read_bytes()
    if hashlib.sha256(content).hexdigest() != expected_sha256:
        raise PublicPilotIntakeError("approved_pds01_manifest_sha256_mismatch")
    artifacts: dict[str, Artifact] = {}
    groups: dict[str, str] = {}
    counts: dict[str, int] = {}
    paths: set[str] = set()
    forbidden = set(_D026_PATHS.values())
    for line in content.decode("utf-8").splitlines():
        match = _ROW.fullmatch(line)
        if match is None:
            continue
        group, source_path, digest, size_text = match.groups()
        parts = source_path.split("/")
        if (group not in expected_groups or source_path in paths
                or source_path in forbidden or any(part in {"", ".", ".."} for part in parts)
                or "\\" in source_path or ":" in source_path):
            raise PublicPilotIntakeError("invalid_or_duplicate_pds01_row")
        count = counts.get(group, 0) + 1
        counts[group] = count
        key = f"{group}-{count:02d}"
        artifacts[key] = Artifact(key, source_path, digest,
                                  int(size_text.replace(",", "")))
        groups[key] = group
        paths.add(source_path)
    if (len(artifacts) != expected_count or set(counts) != expected_groups
            or any(item.size <= 0 for item in artifacts.values())):
        raise PublicPilotIntakeError("incomplete_pds01_allowlist")
    return artifacts, groups


def verify_windows_custody(workspace: Path) -> None:
    script = workspace / "scripts" / "w2_public_dev_custody.ps1"
    result = subprocess.run(
        ["powershell.exe", "-NoProfile", "-NonInteractive", "-File", str(script),
         "-Phase", "Verify"], capture_output=True, text=True, check=False,
    )
    if result.returncode or "PUBLIC_DEV_CUSTODY=PASS" not in result.stdout:
        raise PublicPilotIntakeError("public_dev_custody_not_verified")


def _utc(value: object) -> None:
    if type(value) is not str:
        raise PublicPilotIntakeError("external_pin_time_invalid")
    try:
        parsed = datetime.fromisoformat(value)
    except ValueError as exc:
        raise PublicPilotIntakeError("external_pin_time_invalid") from exc
    if parsed.tzinfo is None or parsed.utcoffset() != timedelta(0):
        raise PublicPilotIntakeError("external_pin_time_invalid")


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        raise PublicPilotIntakeError("pointer_api_redirect")


def _api_json(url: str, *, max_bytes: int) -> dict[str, object]:
    opener = urllib.request.build_opener(_NoRedirect())
    request = urllib.request.Request(url, headers={"User-Agent": "EGIS-SOC-PDS01"})
    with opener.open(request, timeout=45) as response:
        if urllib.parse.urlparse(response.url).hostname != "api.github.com":
            raise PublicPilotIntakeError("unapproved_pointer_api_host")
        raw = response.read(max_bytes + 1)
    if len(raw) > max_bytes:
        raise PublicPilotIntakeError("pointer_api_response_oversized")
    try:
        value = json.loads(raw)
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise PublicPilotIntakeError("pointer_api_invalid_json") from exc
    if type(value) is not dict:
        raise PublicPilotIntakeError("pointer_api_invalid_json")
    return value


def verify_pinned_lfs_pointer(spec: Artifact) -> None:
    """Recheck only Git tree and small pointer metadata; never fetch payload."""
    tree = _api_json(
        f"https://api.github.com/repos/splunk/attack_data/git/trees/{REVISION}?recursive=1",
        max_bytes=8 * 1024 * 1024,
    )
    if tree.get("sha") != REVISION or tree.get("truncated") is not False:
        raise PublicPilotIntakeError("pinned_git_tree_unavailable")
    entries = tree.get("tree")
    if type(entries) is not list:
        raise PublicPilotIntakeError("pinned_git_tree_invalid")
    matches = [entry for entry in entries if type(entry) is dict
               and entry.get("path") == spec.path]
    if len(matches) != 1 or matches[0].get("type") != "blob":
        raise PublicPilotIntakeError("pinned_pointer_missing_or_ambiguous")
    entry = matches[0]
    blob_sha = entry.get("sha")
    if (type(blob_sha) is not str or not re.fullmatch(r"[0-9a-f]{40}", blob_sha)
            or type(entry.get("size")) is not int or not 1 <= entry["size"] <= 256):
        raise PublicPilotIntakeError("pinned_git_blob_is_not_pointer")
    blob = _api_json(
        f"https://api.github.com/repos/splunk/attack_data/git/blobs/{blob_sha}",
        max_bytes=4096,
    )
    if (blob.get("sha") != blob_sha or blob.get("size") != entry["size"]
            or blob.get("encoding") != "base64" or type(blob.get("content")) is not str):
        raise PublicPilotIntakeError("pinned_pointer_blob_mismatch")
    try:
        content = base64.b64decode(blob["content"].replace("\n", ""), validate=True)
        pointer = _POINTER.fullmatch(content.decode("ascii"))
    except (ValueError, UnicodeDecodeError) as exc:
        raise PublicPilotIntakeError("pinned_pointer_invalid") from exc
    if (len(content) != entry["size"] or pointer is None
            or pointer[1] != spec.sha256 or int(pointer[2]) != spec.size):
        raise PublicPilotIntakeError("pinned_pointer_oid_or_size_mismatch")


class PublicDevIntake(PublicPilotIntake):
    """Separate-root PDS-01 intake using the tested append-only D-026 engine."""

    def __init__(self, workspace: Path, *, manifest: Path | None = None,
                 expected_manifest_sha256: str = MANIFEST_SHA256,
                 expected_count: int = 16,
                 expected_groups: frozenset[str] = frozenset(
                     f"S{n:02d}" for n in range(1, 13)),
                 custody_check: Callable[[Path], None] = verify_windows_custody,
                 local_backup_root: Path = LOCAL_BACKUP_PATH):
        self.workspace = workspace.absolute()
        self.proposal = manifest or (self.workspace / "docs" / "datasets" /
                                     "w2-d028-public-dev-source-manifest.md")
        self._expected_proposal_sha256 = expected_manifest_sha256
        self.manifest, self.groups = load_pds01_manifest(
            self.proposal, expected_sha256=expected_manifest_sha256,
            expected_count=expected_count, expected_groups=expected_groups)
        self.raw = self.workspace / "data" / "public-dev-raw"
        self.audit = self.workspace / "data" / "public-dev-audit"
        self.heads = self.workspace / "data" / "public-dev-heads"
        self.pins = self.workspace / "data" / "public-dev-pins"
        self.custody_check = custody_check
        self.local_backup_root = local_backup_root.absolute()
        self.audit_version = "public-dev-intake-1"
        self.pin_version = "public-dev-pin-1"

    def verify_external_pin(self, path: Path) -> str | None:
        """Check a PDS-01 pin and its truthful local/offline classification."""
        status = self.metadata_status()
        _assert_no_links(path)
        if (not path.is_file() or path.resolve().is_relative_to(self.workspace.resolve())
                or path.stat().st_size > 4096):
            raise PublicPilotIntakeError("external_pin_location_or_size_invalid")
        try:
            raw = path.read_bytes()
            pin = json.loads(raw)
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise PublicPilotIntakeError("external_pin_invalid_json") from exc
        sequence, head = status["sequence"], status["head_sha256"]
        if type(pin) is not dict or _canonical(pin) != raw:
            raise PublicPilotIntakeError("external_pin_does_not_match_current_head")
        shared = {"version", "sequence", "head_sha256", "manifest_sha256",
                  "observed_at_utc", "owner_id", "purpose"}
        if pin.get("version") == "public-dev-local-pin-2":
            if (path.parent.resolve() != self.local_backup_root.resolve()
                    or set(pin) != shared | {"backup_root", "classification",
                                               "raw_payload_backup"}
                    or pin.get("backup_root") != self.local_backup_root.as_posix()
                    or pin.get("classification") != LOCAL_BACKUP_CLASSIFICATION
                    or pin.get("raw_payload_backup") is not False):
                raise PublicPilotIntakeError("local_backup_classification_or_path_invalid")
            self._verify_local_backup_metadata()
        elif pin.get("version") == "public-dev-owner-pin-1":
            if set(pin) != shared:
                raise PublicPilotIntakeError("external_pin_does_not_match_current_head")
        else:
            raise PublicPilotIntakeError("unknown_pds01_custody_pin_version")
        if (type(pin["sequence"]) is not int or pin["sequence"] != sequence
                or pin["head_sha256"] != head
                or pin["manifest_sha256"] != self._proposal_digest
                or pin["owner_id"] != "Minh An"
                or pin["purpose"] != ("genesis" if sequence == 0 else "current_head")):
            raise PublicPilotIntakeError("external_pin_does_not_match_current_head")
        _utc(pin["observed_at_utc"])
        return head

    def _verify_local_backup_metadata(self) -> None:
        """Compare append-only metadata copies; this is not off-host custody."""
        _assert_no_links(self.local_backup_root)
        if (not self.local_backup_root.is_dir()
                or self.local_backup_root.resolve().is_relative_to(self.workspace.resolve())):
            raise PublicPilotIntakeError("local_backup_root_invalid")
        for name, source in (("audit", self.audit), ("heads", self.heads),
                             ("pins", self.pins)):
            target = self.local_backup_root / name
            _assert_no_links(target)
            if not target.is_dir():
                raise PublicPilotIntakeError("local_backup_metadata_missing")
            originals = {item.name: item for item in source.iterdir()}
            copies = {item.name: item for item in target.iterdir()}
            if set(originals) != set(copies):
                raise PublicPilotIntakeError("local_backup_metadata_set_mismatch")
            for filename, original in originals.items():
                copy = copies[filename]
                if (not original.is_file() or not copy.is_file()
                        or original.is_symlink() or copy.is_symlink()
                        or hashlib.sha256(original.read_bytes()).digest()
                        != hashlib.sha256(copy.read_bytes()).digest()):
                    raise PublicPilotIntakeError("local_backup_metadata_hash_mismatch")

    def acquire_stream(self, key: str, source: BinaryIO, *,
                       external_pin_path: Path) -> dict[str, object]:
        trusted_head = self.verify_external_pin(external_pin_path)
        return super().acquire_stream(key, source,
                                      trusted_head_sha256=trusted_head)

    def acquire_https(self, key: str, *, external_pin_path: Path) -> dict[str, object]:
        self.verify_external_pin(external_pin_path)
        if key not in self.manifest:
            raise PublicPilotIntakeError("artifact_not_approved")
        spec = self.manifest[key]
        verify_pinned_lfs_pointer(spec)
        url = ("https://media.githubusercontent.com/media/splunk/attack_data/"
               + REVISION + "/" + urllib.parse.quote(spec.path, safe="/"))
        request = urllib.request.Request(url, headers={"User-Agent": "EGIS-SOC-PDS01"})
        opener = urllib.request.build_opener(_GitHubRedirectHandler())
        with opener.open(request, timeout=90) as response:
            if not _approved_host(urllib.parse.urlparse(response.url)):
                raise PublicPilotIntakeError("unapproved_download_host")
            length = response.headers.get("Content-Length")
            if length is not None and int(length) != spec.size:
                raise PublicPilotIntakeError("remote_content_length_mismatch")
            return self.acquire_stream(key, response,
                                       external_pin_path=external_pin_path)

    def verify_one(self, key: str, *, external_pin_path: Path) -> dict[str, object]:
        trusted_head = self.verify_external_pin(external_pin_path)
        if trusted_head is None:
            raise PublicPilotIntakeError("no_acquired_head")
        return super().verify_one(key, trusted_head_sha256=trusted_head)

    def probe_format(self, key: str, *, external_pin_path: Path,
                     prefix_limit: int = 256 * 1024) -> dict[str, object]:
        """Audit a bounded structural prefix read without returning payload."""
        trusted_head = self.verify_external_pin(external_pin_path)
        if trusted_head is None:
            raise PublicPilotIntakeError("no_acquired_head")
        return super().probe_format(key, trusted_head_sha256=trusted_head,
                                    prefix_limit=prefix_limit)

    def diagnose_xml_prefix(self, key: str, *,
                            external_pin_path: Path) -> dict[str, object]:
        """Audit a 64 KiB read and return only parser reason codes for three lines."""
        trusted_head = self.verify_external_pin(external_pin_path)
        if trusted_head is None or key not in self.manifest:
            raise PublicPilotIntakeError("xml_diagnostic_requires_acquired_artifact")
        with self._lock():
            sequence, head, states = self._replay(allow_lock=True)
            self._require_external_head(sequence, head, trusted_head)
            self._require_local_pin(sequence, head)
            if states.get(key) != "acquired":
                raise PublicPilotIntakeError("xml_diagnostic_requires_acquired_artifact")
            new_head = self._append("format_read", key, {"max_bytes": 65536})
            path = self.raw / f"{key}.log"
            _assert_no_links(path)
            spec = self.manifest[key]
            if (not path.is_file() or path.stat().st_size != spec.size
                    or _file_sha(path) != spec.sha256):
                raise PublicPilotIntakeError("persisted_payload_hash_mismatch")
            with path.open("rb") as stream:
                prefix = stream.read(65536)
            lines = prefix.splitlines(keepends=True)[:3]
            reasons: list[dict[str, object]] = []
            for ordinal, line in enumerate(lines, 1):
                time_match = re.search(rb'SystemTime=["\']([^"\']+)["\']', line)
                raw_time = time_match[1].decode("ascii", errors="ignore") if time_match else ""
                fraction = re.search(r"\.(\d+)(?:Z|[+-]\d{2}:\d{2})$", raw_time)
                try:
                    parse_xml_event(line)
                except XmlBoundaryPreviewError as exc:
                    reason = str(exc)
                else:
                    reason = "valid_xml_event"
                reasons.append({"physical_line": ordinal, "byte_length": len(line),
                                "reason_code": reason,
                                "timestamp_fraction_digits": len(fraction[1]) if fraction else 0,
                                "timestamp_utc_marker": raw_time.endswith("Z")})
            self.custody_check(self.workspace)
            return {"artifact_key": key, "audit_head_sha256": new_head,
                    "sampled_prefix_bytes": len(prefix), "first_three_line_results": reasons}

    def inspect_xml_structure(self, key: str, *,
                              external_pin_path: Path) -> dict[str, object]:
        """Audit strict XML parsing; return only safe locators and aggregate shape."""
        trusted_head = self.verify_external_pin(external_pin_path)
        if trusted_head is None or key not in self.manifest:
            raise PublicPilotIntakeError("xml_review_requires_acquired_artifact")
        with self._lock():
            sequence, head, states = self._replay(allow_lock=True)
            self._require_external_head(sequence, head, trusted_head)
            self._require_local_pin(sequence, head)
            if states.get(key) != "acquired":
                raise PublicPilotIntakeError("xml_review_requires_acquired_artifact")
            new_head = self._append("xml_inventory_read", key, {
                "parser_revision": "public-xml-structure-4",
                "max_records": 250000, "max_line_bytes": 1048576,
            })
            path = self.raw / f"{key}.log"
            _assert_no_links(path)
            spec = self.manifest[key]
            if (not path.is_file() or path.stat().st_size != spec.size
                    or _file_sha(path) != spec.sha256):
                raise PublicPilotIntakeError("persisted_payload_hash_mismatch")
            raw = path.read_bytes()
            try:
                rows = preview_direct_xml_lines(raw)
            except XmlBoundaryPreviewError as exc:
                raise PublicPilotIntakeError("xml_profile_quarantined:" + str(exc)) from exc
            codes: Counter[int] = Counter()
            channels: Counter[str] = Counter()
            hosts: set[str] = set()
            sample: list[dict[str, object]] = []
            for row in rows:
                record = raw[row.byte_offset:row.byte_offset + row.byte_length]
                parsed = parse_xml_event(record)
                codes[row.event_code] += 1
                channels[row.channel] += 1
                hosts.add(parsed.computer)
                if len(sample) < 12:
                    sample.append({
                        "ordinal": row.ordinal,
                        "byte_offset": row.byte_offset,
                        "byte_length": row.byte_length,
                        "raw_sha256": row.raw_sha256,
                        "event_record_id": row.event_record_id,
                        "event_time_utc": row.event_time_utc,
                        "event_code": row.event_code,
                        "channel": row.channel,
                    })
            times = [row.event_time_utc for row in rows]
            self.custody_check(self.workspace)
            return {
                "artifact_key": key, "audit_head_sha256": new_head,
                "parser_revision": "synthetic-windows-xml-v1",
                "record_count": len(rows), "source_bytes": len(raw),
                "observed_first_utc": min(times), "observed_last_utc": max(times),
                "observed_span_is_incident_boundary": False,
                "event_code_counts": dict(sorted(codes.items())),
                "channel_counts": dict(sorted(channels.items())),
                "unique_host_count": len(hosts),
                "first_12_source_locators": sample,
            }

    def create_review_worklist(self, key: str, *,
                               external_pin_path: Path) -> dict[str, object]:
        """Audit one full read and publish a private AI-proposed worklist."""
        trusted_head = self.verify_external_pin(external_pin_path)
        if trusted_head is None or key not in self.manifest:
            raise PublicPilotIntakeError("review_requires_acquired_artifact")
        with self._lock():
            sequence, head, states = self._replay(allow_lock=True)
            self._require_external_head(sequence, head, trusted_head)
            self._require_local_pin(sequence, head)
            if states.get(key) != "acquired":
                raise PublicPilotIntakeError("review_requires_acquired_artifact")
            new_head = self._append("review_read", key, {
                "purpose": "scenario_review_worklist_v1",
                "max_records": 250000, "max_line_bytes": 1048576,
            })
            path = self.raw / f"{key}.log"
            _assert_no_links(path)
            spec = self.manifest[key]
            if (not path.is_file() or path.stat().st_size != spec.size
                    or _file_sha(path) != spec.sha256):
                raise PublicPilotIntakeError("persisted_payload_hash_mismatch")
            raw = path.read_bytes()
            try:
                packet = build_artifact_review_packet(
                    raw, artifact_key=key, group_key=self.groups[key],
                    repository_path=spec.path, artifact_sha256=spec.sha256,
                    audit_head_sha256=new_head)
            except (ValueError, XmlBoundaryPreviewError) as exc:
                raise PublicPilotIntakeError("review_packet_quarantined") from exc
            review_dir = self.local_backup_root / "review"
            _assert_no_links(review_dir)
            review_dir.mkdir(exist_ok=True)
            output = review_dir / f"{key}-{new_head}.review.json"
            content = _canonical(packet)
            with output.open("xb") as stream:
                stream.write(content)
                stream.flush()
                os.fsync(stream.fileno())
            digest = hashlib.sha256(content).hexdigest()
            self.custody_check(self.workspace)
            return {
                "artifact_key": key, "group_key": self.groups[key],
                "audit_head_sha256": new_head,
                "worklist_path": str(output), "worklist_sha256": digest,
                "parsed_event_count": packet["parsed_event_count"],
                "candidate_proposal_count": packet["candidate_proposal_count"],
                "owner_review_status": "PENDING_OWNER_REVIEW",
            }

    def screen_source_for_owner(self, key: str, *,
                                external_pin_path: Path) -> dict[str, object]:
        """Audit one protected read and create an exhaustive private inventory.

        This intentionally uses the existing xml_inventory_read audit action.
        The caller must pin the new head before another protected read.
        """
        trusted_head = self.verify_external_pin(external_pin_path)
        if trusted_head is None or key not in self.manifest:
            raise PublicPilotIntakeError("owner_screen_requires_acquired_artifact")
        with self._lock():
            sequence, head, states = self._replay(allow_lock=True)
            self._require_external_head(sequence, head, trusted_head)
            self._require_local_pin(sequence, head)
            if states.get(key) != "acquired":
                raise PublicPilotIntakeError("owner_screen_requires_acquired_artifact")
            output_root = self.local_backup_root / "review" / "source-grounded-v1"
            _assert_no_links(output_root)
            if output_root.exists() and not output_root.is_dir():
                raise PublicPilotIntakeError("owner_screen_output_unsafe")
            new_head = self._append("xml_inventory_read", key, {
                "parser_revision": "public-xml-structure-4",
                "max_records": 250000, "max_line_bytes": 1048576,
            })
            path = self.raw / f"{key}.log"
            _assert_no_links(path)
            spec = self.manifest[key]
            if (not path.is_file() or path.stat().st_size != spec.size
                    or _file_sha(path) != spec.sha256):
                raise PublicPilotIntakeError("persisted_payload_hash_mismatch")
            raw = path.read_bytes()
            try:
                summary, inventory = build_artifact_inventory(
                    raw, artifact_key=key, group_key=self.groups[key],
                    repository_path=spec.path, artifact_sha256=spec.sha256,
                    audit_head_sha256=new_head)
            except (ValueError, XmlBoundaryPreviewError) as exc:
                raise PublicPilotIntakeError("owner_screen_quarantined") from exc
            output_root.mkdir(parents=True, exist_ok=True)
            _assert_no_links(output_root)
            stem = f"{key}-{new_head}"
            inventory_path = output_root / f"{stem}.events.jsonl"
            summary_path = output_root / f"{stem}.summary.json"
            for destination, content in ((inventory_path, inventory),
                                         (summary_path, _canonical(summary))):
                _assert_no_links(destination)
                with destination.open("xb") as stream:
                    stream.write(content)
                    stream.flush()
                    os.fsync(stream.fileno())
            self.custody_check(self.workspace)
            return {
                "artifact_key": key, "group_key": self.groups[key],
                "audit_head_sha256": new_head,
                "inventory_path": str(inventory_path),
                "inventory_sha256": hashlib.sha256(inventory).hexdigest(),
                "summary_path": str(summary_path),
                "summary_sha256": hashlib.sha256(_canonical(summary)).hexdigest(),
                "record_count": summary["record_count"],
                "incident_boundary_status": "PENDING_OWNER_REVIEW",
            }

    def read_authorized_v3_artifact(self, key: str, *,
                                    external_pin_path: Path,
                                    grant: V3OwnerGrant
                                    ) -> tuple[bytes, str]:
        """Audit a full PDS-01 read after a verified source-specific D-020 grant.

        The returned new PDS audit head needs a fresh internal/local pin before
        any allocation or another protected read. No REAL ID is issued here.
        """
        trusted_head = self.verify_external_pin(external_pin_path)
        if (not grant_is_verified(grant) or trusted_head is None
                or key not in self.manifest
                or grant.artifact_key != key
                or grant.candidate_id != self.groups[key]
                or grant.artifact_path != self.manifest[key].path
                or grant.artifact_sha256 != self.manifest[key].sha256):
            raise PermissionError("pds01_v3_source_not_authorized")
        with self._lock():
            sequence, head, states = self._replay(allow_lock=True)
            self._require_external_head(sequence, head, trusted_head)
            self._require_local_pin(sequence, head)
            # One owner batch may authorize several already acquired sources.
            # Later heads remain eligible only through a continuous run of
            # audited v3 replay reads, never through a new acquisition or
            # unrelated source inspection.
            heads = sorted(self.heads.iterdir())
            grant_positions = [number for number, item in enumerate(heads)
                               if item.name.endswith(
                                   f"-{grant.custody_head_sha256}.head")]
            if len(grant_positions) != 1:
                raise PermissionError("d020_custody_head_not_in_current_chain")
            for audit_file in sorted(self.audit.iterdir()):
                if audit_file.name == "active.lock":
                    continue
                audit_sequence = int(audit_file.name[:6])
                if audit_sequence > grant_positions[0] + 1:
                    event = json.loads(audit_file.read_bytes())
                    if event["action"] != "v3_replay_read":
                        raise PermissionError("d020_custody_chain_changed_since_review")
            if states.get(key) != "acquired":
                raise PublicPilotIntakeError("v3_replay_requires_acquired_artifact")
            new_head = self._append("v3_replay_read", key, {
                "purpose": "owner_authorized_v3_replay",
                "owner_grant_sha256": grant.sha256,
                "boundary_manifest_sha256": grant.boundary_manifest_sha256,
                "membership_manifest_sha256": grant.membership_manifest_sha256,
            })
            path = self.raw / f"{key}.log"
            _assert_no_links(path)
            spec = self.manifest[key]
            if (not path.is_file() or path.stat().st_size != spec.size
                    or _file_sha(path) != spec.sha256):
                raise PublicPilotIntakeError("persisted_payload_hash_mismatch")
            raw = path.read_bytes()
            self.custody_check(self.workspace)
            return raw, new_head

    def read_provisional_development_artifact(self, key: str, *,
                                              external_pin_path: Path
                                              ) -> tuple[bytes, str]:
        """Audited PDS-01 replay for unreviewed, private development data.

        This uses the existing inventory-read action. It does not activate A,
        accept a pilot, or issue a REAL identity. The caller must pin the new
        audit head before any subsequent protected read.
        """
        trusted_head = self.verify_external_pin(external_pin_path)
        if trusted_head is None or key not in self.manifest:
            raise PublicPilotIntakeError("provisional_read_requires_acquired_artifact")
        with self._lock():
            sequence, head, states = self._replay(allow_lock=True)
            self._require_external_head(sequence, head, trusted_head)
            self._require_local_pin(sequence, head)
            if states.get(key) != "acquired":
                raise PublicPilotIntakeError("provisional_read_requires_acquired_artifact")
            new_head = self._append("xml_inventory_read", key, {
                "parser_revision": "public-xml-structure-4",
                "max_records": 250000, "max_line_bytes": 1048576,
            })
            path = self.raw / f"{key}.log"
            _assert_no_links(path)
            spec = self.manifest[key]
            if (not path.is_file() or path.stat().st_size != spec.size
                    or _file_sha(path) != spec.sha256):
                raise PublicPilotIntakeError("persisted_payload_hash_mismatch")
            raw = path.read_bytes()
            self.custody_check(self.workspace)
            return raw, new_head

    def metadata_status(self) -> dict[str, object]:
        """Replay metadata only; no raw read or audit append."""
        self._preflight()
        sequence, head, states = self._replay()
        self._require_local_pin(sequence, head)
        expected_files = {f"{key}.log" for key in states}
        if {path.name for path in self.raw.iterdir()} != expected_files:
            raise PublicPilotIntakeError("unexpected_or_missing_payload_path")
        return {"sequence": sequence, "head_sha256": head,
                "states": dict(sorted(states.items()))}
