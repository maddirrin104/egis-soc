"""Create-only PDS-01 boundary manifest proposals from existing inventories.

No raw payload read, audit append, owner approval or REAL allocation occurs.
Every candidate still needs owner review, external hash pin and full raw replay.
"""

from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path

from egis_soc.pds01_boundary_manifest import build_candidate_v3_boundary_manifest
from egis_soc.pds01_owner_review import load_inventory
from egis_soc.public_dev_intake import PublicDevIntake
from egis_soc.public_pilot_intake import _assert_no_links, _canonical


PACKAGE_SHA256 = "51aeb24b560367cda8ac768e94fa543a686ece717d4b774e663c793604e5c367"


def main() -> int:
    workspace = Path(__file__).resolve().parents[1]
    store = PublicDevIntake(workspace)
    status = store.metadata_status()
    backup = store.local_backup_root
    pin = sorted(backup.glob("pds01-local-seq*.json"))[-1]
    store.verify_external_pin(pin)
    source = backup / "review/source-grounded-v1/owner-batch-seq000075-v1"
    package_raw = (source / "manifest.json").read_bytes()
    if (hashlib.sha256(package_raw).hexdigest() != PACKAGE_SHA256
            or status["sequence"] != 75):
        raise ValueError("untrusted_review_package_or_audit_head")
    package = json.loads(package_raw)
    if package["audit_head_sha256"] != status["head_sha256"]:
        raise ValueError("review_package_head_changed")
    output = backup / "review/source-grounded-v1/technical-preflight-seq000075-v1"
    _assert_no_links(output)
    output.mkdir()
    digests: dict[str, str] = {}
    for key in package["source_inventory_sha256"]:
        spec = store.manifest[key]
        inventories = list((backup / "review/source-grounded-v1").glob(
            f"{key}-*.events.jsonl"))
        if len(inventories) != 1 or status["states"].get(key) != "acquired":
            raise ValueError("source_inventory_missing_or_unacquired")
        _assert_no_links(inventories[0])
        inventory = inventories[0].read_bytes()
        expected = package["source_inventory_sha256"][key]
        rows = load_inventory(inventory, expected_sha256=expected, artifact_key=key)
        content = build_candidate_v3_boundary_manifest(
            rows, candidate_id=store.groups[key], artifact_key=key,
            artifact_path=spec.path, artifact_sha256=spec.sha256,
            artifact_size=spec.size)
        target = output / f"{key}.boundary.json"
        with target.open("xb") as stream:
            stream.write(content)
            stream.flush()
            os.fsync(stream.fileno())
        digests[key] = hashlib.sha256(content).hexdigest()
    if len(digests) != 12:
        raise ValueError("incomplete_candidate_boundary_set")
    receipt = {
        "version": "pds01-candidate-v3-boundaries-1",
        "status": "AI_PROPOSED_NOT_OWNER_REVIEWED",
        "source_review_package_sha256": PACKAGE_SHA256,
        "source_audit_sequence": status["sequence"],
        "source_audit_head_sha256": status["head_sha256"],
        "custody_classification": "LOCAL_SAME_HOST_DEV_BACKUP",
        "candidate_manifest_sha256": digests,
        "owner_reviewed_manifest_count": 0,
        "production_real_id_count": 0,
    }
    receipt_raw = _canonical(receipt)
    with (output / "manifest.json").open("xb") as stream:
        stream.write(receipt_raw)
        stream.flush()
        os.fsync(stream.fileno())
    store.custody_check(workspace)
    print(json.dumps({"output": str(output), "manifests": len(digests),
                      "manifest_sha256": hashlib.sha256(receipt_raw).hexdigest(),
                      "owner_reviewed": 0}, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
