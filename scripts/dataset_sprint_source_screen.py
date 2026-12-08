"""Acquire bounded publisher metadata, never payloads or protected data."""
import argparse
import base64
from datetime import datetime, timezone
import hashlib
from html.parser import HTMLParser
from io import BytesIO
import json
from pathlib import Path
from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener
from xml.etree import ElementTree

from operational_readiness import file_pins, private_folder, write_new

MAX_METADATA = 2 * 1024 * 1024
SPLUNK = "282ddc739c551822584515f10fc7849d1f736bba"
OTRF = "d9d40ef123d2c87d5d3df28c96bcab4f0faccc87"
SOCBED = "c264060f0e65ea69c2d891525ae835a543f851ca"
IOT = ("https://mcfp.felk.cvut.cz/publicDatasets/IoT-23-Dataset/IndividualScenarios/"
       "CTU-IoT-Malware-Capture-34-1/")
SPLUNK_PATH = "datasets/cisco_network_visibility_module/cisco_nvm_flowdata"
GITHUB_API = "https://api.github.com/repos/"


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


class Links(HTMLParser):
    def __init__(self, page):
        super().__init__()
        self.hrefs = set()
        self.feed(page.decode("utf-8"))

    def handle_starttag(self, tag, attrs):
        if tag == "a":
            self.hrefs.update(value for key, value in attrs if key == "href" and value)


def bytes_sha(payload):
    return hashlib.sha256(payload).hexdigest()


def git_blob(payload):
    return hashlib.sha1(f"blob {len(payload)}\0".encode() + payload).hexdigest()


class Receipt:
    def __init__(self, folder):
        self.folder = folder
        self.opener = build_opener(NoRedirect)
        self.entries = {}

    def request(self, name, url, *, method="GET"):
        if urlsplit(url).scheme != "https":
            raise ValueError("HTTPS_REQUIRED")
        req = Request(url, method=method, headers={"User-Agent": "EGIS-SOC/1 metadata intake",
                                                    "Accept-Encoding": "identity"})
        with self.opener.open(req, timeout=35) as rep:
            if rep.status != 200 or rep.url != url:
                raise ValueError("UNEXPECTED_PUBLISHER_RESPONSE")
            body = rep.read(MAX_METADATA + 1) if method == "GET" else b""
            if len(body) > MAX_METADATA:
                raise ValueError("METADATA_TOO_LARGE")
            self.entries[name] = {
                "method": method, "url": url, "status": rep.status,
                "retrieved_at_utc": datetime.now(timezone.utc).isoformat(),
                "http_content_length": rep.headers.get("Content-Length"),
                "etag": rep.headers.get("ETag"), "last_modified": rep.headers.get("Last-Modified"),
                "metadata_size": len(body), "metadata_sha256": bytes_sha(body) if body else None,
            }
        if body:
            with (self.folder / name).open("xb") as stream:
                stream.write(body)
        return body

    def json(self, name, url):
        return json.loads(self.request(name, url))


def socbed_sheet(payload):
    # Publisher aggregate results only, not event archives or protected project data.
    if b"<!DOCTYPE" in payload or b"<!ENTITY" in payload:
        raise ValueError("UNEXPECTED_PUBLISHER_XML")
    namespace = {"table": "urn:oasis:names:tc:opendocument:xmlns:table:1.0"}
    tag = "{urn:oasis:names:tc:opendocument:xmlns:table:1.0}name"
    root = ElementTree.parse(BytesIO(payload))
    return [{"name": table.attrib.get(tag), "row_elements": len(table.findall("table:table-row", namespace))}
            for table in root.findall(".//table:table", namespace)]


def run(output):
    folder = private_folder(output)
    receipt = Receipt(folder)
    splunk_license = receipt.json("splunk-license.json", f"{GITHUB_API}splunk/attack_data/license?ref={SPLUNK}")
    contents = receipt.json("splunk-nvm-directory.json",
                            f"{GITHUB_API}splunk/attack_data/contents/{SPLUNK_PATH}?ref={SPLUNK}")
    artifacts = {row["name"]: row for row in contents}
    pointer_sha = artifacts["nvm_flowdata.log"]["sha"]
    if artifacts["nvm_flowdata.log"]["size"] > 1024:
        raise ValueError("EXPECTED_LFS_POINTER_METADATA")
    pointer_response = receipt.json("splunk-lfs-pointer.json",
                                    f"{GITHUB_API}splunk/attack_data/git/blobs/{pointer_sha}")
    pointer = base64.b64decode(pointer_response["content"])
    if git_blob(pointer) != pointer_sha or not pointer.startswith(b"version https://git-lfs.github.com/spec/v1\n"):
        raise ValueError("LFS_POINTER_DRIFT")
    pointer_fields = dict(line.split(" ", 1) for line in pointer.decode("ascii").splitlines())
    notice = receipt.request("splunk-nvm-metadata.yml",
                             f"https://raw.githubusercontent.com/splunk/attack_data/{SPLUNK}/{SPLUNK_PATH}/nvm_flowdata.yml")
    if git_blob(notice) != artifacts["nvm_flowdata.yml"]["sha"]:
        raise ValueError("PUBLISHER_METADATA_DRIFT")

    otrf = receipt.json("otrf-license.json", f"{GITHUB_API}OTRF/Security-Datasets/license?ref={OTRF}")
    otrf_tree = receipt.json("otrf-collections.json", f"{GITHUB_API}OTRF/Security-Datasets/contents/datasets?ref={OTRF}")
    ait = receipt.json("ait-lds-v2_0.json", "https://zenodo.org/api/records/5789064")
    ait_smallest = min(ait["files"], key=lambda item: item["size"])
    iot = receipt.json("iot23-zenodo.json", "https://zenodo.org/api/records/4743746")
    iot_index = Links(receipt.request("iot23-capture-index.html", IOT))
    if not {"README.md", "bro/"} <= iot_index.hrefs:
        raise ValueError("CAPTURE_DIRECTORY_DRIFT")
    receipt.request("iot23-capture-metadata.md", IOT + "README.md")
    flow_index = Links(receipt.request("iot23-flow-index.html", IOT + "bro/"))
    if "conn.log.labeled" not in flow_index.hrefs:
        raise ValueError("FLOW_ARTIFACT_MISSING")
    receipt.request("iot23-flow-head", IOT + "bro/conn.log.labeled", method="HEAD")
    sheet = receipt.request("socbed-publisher-aggregate.fods",
                            f"https://raw.githubusercontent.com/fkie-cad/socbed-eval-acsac-2021/{SOCBED}/True%20Positives.fods")
    if git_blob(sheet) != "fcbf4cebbd664b35b309a20e0d333541fde37f5b":
        raise ValueError("SOCBED_PUBLISHER_AGGREGATE_DRIFT")

    status = {
        "BOTSV3": {"status": "HOLD", "raw_rescan": False,
                   "dependency": "Authenticated existing guest route, offline native export and reviewed run/sensor/clock/tenant/membership"},
        "SOCBED": {"status": "HOLD", "raw_rescan": False, "publisher_aggregate_tables": socbed_sheet(sheet),
                   "dependency": "Actual run-to-export/sensor receipt, UTC and triaged membership, privacy and ancestry"},
        "SPLUNK_NVM": {"status": "HOLD", "pinned_revision": SPLUNK, "path": artifacts["nvm_flowdata.log"]["path"],
                       "license": splunk_license["license"]["spdx_id"],
                       "lfs_oid": pointer_fields["oid"], "upstream_size": int(pointer_fields["size"]),
                       "dependency": "Artifact-specific acquisition/custody plus original run, triage and existing Splunk lineage disposition"},
        "OTRF": {"status": "HOLD", "pinned_revision": OTRF,
                 "root_license": otrf["license"]["spdx_id"], "collections": [row["name"] for row in otrf_tree],
                 "dependency": "Existing conflicting artifact rights, access custody and protected-lineage screen"},
        "AIT_LDS_V2_0": {"status": "HOLD_RESERVED_FAMILY_OVERLAP", "doi": ait["doi"],
                         "license": ait["metadata"]["license"]["id"],
                         "smallest_artifact": {k: ait_smallest[k] for k in ("key", "size", "checksum")},
                         "dependency": "Custodian review of 2.0 vs reserved 2.1 testbed/run lineage; no payload or role change"},
        "IOT23_CTU34_1": {"status": "PRIORITY_CANDIDATE_ACQUISITION_ONLY_PENDING",
                          "doi": iot["doi"], "license_published_archive": iot["metadata"]["license"]["id"],
                          "exact_candidate": receipt.entries["iot23-flow-head"]["url"],
                          "http_content_length": receipt.entries["iot23-flow-head"]["http_content_length"],
                          "payload_hash": None, "incident_membership": None, "assigned_role": None,
                          "dependency": "Exact standalone file rights/custody signoff, original capture/export mapping, clock, tenant/triage, privacy and whole-component non-overlap"},
    }
    write_new(folder / "acquisition-receipt.json", {
        "scope": "PUBLISHER_METADATA_ONLY", "raw_telemetry_bytes_acquired": 0,
        "publisher_http_requests": receipt.entries, "candidate_sources": status,
    })
    write_new(folder / "candidate-quarantine.json", {
        "sources": status, "new_admitted_bundles": 0, "normalized_new_events": 0,
        "new_original_runs_verified": 0, "independent_decisions": 0,
        "validation_eligible_incidents": 0, "protected_payload_access": False,
    })
    write_new(folder / "manifest.json", {"files_sha256": file_pins(folder)})
    return status


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    print(json.dumps(run(args.output), ensure_ascii=True, allow_nan=False))
