"""Authored local fixtures only: no SIEM, model inference, or guest collection."""
import io
import json
import os
from pathlib import Path
import ssl
from tempfile import TemporaryDirectory
from threading import Thread
from time import monotonic, sleep
from types import SimpleNamespace
from urllib.parse import parse_qs
from urllib.request import Request
from xml.sax.saxutils import escape

from fastapi.testclient import TestClient
import unittest
from unittest.mock import patch

from api.homelab_pilot_v1 import build_app
from egis_soc.homelab_runtime_v1 import loopback_pid, review_claims
from egis_soc.homelab_splunk_v1 import NoRedirect, PilotSearch, SearchPolicy, SearchScope, tls_opener
from egis_soc.homelab_worker_v1 import Limits, WorkerFailure, supervised
from egis_soc.pds01.accepted_development import ACCEPTANCE_SHA256
from egis_soc.prospective_lab_v2 import CATALOG, sha256, verify_run, verify_fields
from egis_soc.sources.public_xml_boundary_preview import parse_xml_event
from egis_soc.w8_auth import ReviewIdentity, make_password_hash

TENANT = "PDS01-AR-eac2f8f675ec"
INCIDENT = "PDS01-DEV-S12-v1"
PASSWORD = "fixture-password-not-a-secret"
PROVIDER = "Microsoft-Windows-Security-Auditing"
NOW = "2026-12-06T08:00:00.1234567Z"

def xml(number, code, fields, *, host="isolated-guest", stamp=NOW):
    nodes = "".join(f'<Data Name="{k}">{escape(v)}</Data>' for k, v in fields.items())
    return (f'<Event xmlns="http://schemas.microsoft.com/win/2004/08/events/event">'
            f'<System><Provider Name="{PROVIDER}"/><EventID>{code}</EventID>'
            f'<TimeCreated SystemTime="{stamp}"/><EventRecordID>{number}</EventRecordID>'
            f'<Channel>Security</Channel><Computer>{host}</Computer></System>'
            f'<EventData>{nodes}</EventData></Event>').encode()

def save(path, value):
    raw = json.dumps(value).encode()
    path.write_bytes(raw)
    return sha256(raw)

def receipt(tmp_path):
    run = "b" * 32
    folder = tmp_path / f"egis-lab-v2-{run}"
    folder.mkdir()
    scope = dict(authorized_offline_disposable_guest=True, environment_id="LAB-SYN-1",
                 authorization_id="SYNTHETIC-RIGHTS-FIXTURE", guest_uuid="fake-uuid",
                 guest_host="isolated-guest", development_host="not-this-guest")
    scope_path = tmp_path / "scope.json"
    save(scope_path, scope)
    roles = ["parent", "child", "unrelated"]
    actor = "S-1-5-21-201"
    catalog = json.loads(CATALOG.read_bytes())
    plan = dict(version=catalog["version"], scenario="process", run_id=run, channel="Security",
                provider=PROVIDER, host_original=scope["guest_host"], driver_pid=10,
                scenario_manifest_sha256=sha256(CATALOG.read_bytes()), template="egis-v2-cmd-pair",
                expected_observations=roles, clock=catalog["clock"], role="UNASSIGNED",
                gold="NOT_GOLD", privacy="PENDING_REVIEW", custody="PRIVATE_CONTROLLED_LAB",
                actor_sid=actor, cmd=r"C:\Windows\System32\cmd.exe", after_record_id=80,
                started_utc="2026-12-06T08:00:00Z",
                **{k: scope[k] for k in ("environment_id", "authorization_id", "guest_uuid")})
    rows = []
    for i, (role, pid, parent, args) in enumerate(
        zip(roles, (20, 21, 22), (10, 20, 10), ('cmd.exe /d /s /c ""cmd.exe" /d /c ', 'cmd.exe /d /c ', 'cmd.exe /d /c ')), 81):
        member = role + ".xml"
        token = "UNRELATED" if role == "unrelated" else "CHILD"
        ending = '"' if role == "parent" else ""
        raw = xml(i, 4688, {"NewProcessId": hex(pid), "ProcessId": hex(parent),
            "SubjectUserSid": actor, "NewProcessName": plan["cmd"], "CommandLine": f"{args}echo EGIS-{run}-{token}{ending}"})
        (folder / member).write_bytes(raw)
        rows.append(dict(member=member, role=role, sha256=sha256(raw), event_record_id=i, timestamp_original=NOW))
    plan_hash = save(folder / "plan.json", plan)
    note = dict(run_id=run, version=catalog["version"], status="COMPLETE_PENDING_INTAKE",
                plan_sha256=plan_hash, ended_utc="2026-12-06T08:00:03Z", records=rows,
                execution=dict(parent_pid=20, unrelated_pid=22, parent_exit=0, unrelated_exit=0))
    return folder, scope_path, note

def policy(**changes):
    scope = SearchScope("tenant", "incident", "egis", "isolated-guest",
                        "2026-12-06T08:00:00Z", "2026-12-06T08:15:00Z")
    return SearchPolicy(**(dict(endpoint="https://logs.example.test:8089", ca_path="test.pem",
              ca_sha256="a" * 64, scopes=(scope,), token="fixture-not-a-secret", enabled=True) | changes))

def result(**changes):
    return dict(result=dict(index="egis", host="isolated-guest", sourcetype="XmlWinEventLog",
                            _raw=xml(11, 4624, {"TargetUserName": "fixture"}).decode()) | changes)

REJECT_SPLUNK = [
    b"X" * 1_000_001,
    (json.dumps(result()) + "\n").encode() * 51,
    json.dumps(result(index="other")).encode(),
    json.dumps(result(host="other")).encode(),
    json.dumps(result(sourcetype="other")).encode(),
    json.dumps(result(_raw=xml(11, 4624, {}, stamp="2026-12-06T08:15:00Z").decode())).encode(),
    json.dumps(result(_raw=xml(11, 4688, {}).decode())).encode(),
    json.dumps(result(_raw='<!DOCTYPE Event><Event/>')).encode(),
]

def worker(action, phase):
    if action == "bad":
        raise ValueError("fixture private failure")
    if action == "hash":
        raise PermissionError("fixture model digest mismatch")
    if action == "memory":
        raise MemoryError
    if action == "crash":
        os._exit(9)
    if action == "partial":
        os._exit(0)
    if action == "stage":
        phase("verification")
    if action in ("hang", "stage", "cancel"):
        sleep(20)
    return {"complete": True}

WORKER_FAILURES = [
    ("bad", "worker_execution_failed"), ("hash", "worker_execution_failed"),
    ("memory", "worker_memory_pressure"), ("crash", "worker_crashed"),
    ("partial", "worker_no_complete_result"), ("hang", "worker_deadline"),
    ("stage", "worker_stage_deadline"), ("cancel", "worker_cancelled"),
    ("rss", "worker_memory_limit"),
]

def fake_report(argument, phase):
    group, incident, tenant, _ = argument
    return {"incident_id": incident, "tenant_id": tenant, "group": group,
            "acceptance_sha256": ACCEPTANCE_SHA256,
            "review_status": "PENDING_ANALYST_REVIEW", "automatic_admission": False}


def waiting_report(argument, phase):
    phase("verification")
    sleep(20)
    return fake_report(argument, phase)


class HomelabPilotTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(TemporaryDirectory()))

    def test_intake_rejects_untrusted_wrong_scope_or_partial_receipt(self):
        for kind in ("raw_mutation", "membership", "partial", "foreign_host", "wrong_creator", "transfer"):
            with self.subTest(kind=kind), TemporaryDirectory() as directory:
                self.check_intake_rejection(receipt(Path(directory)), kind)

    def test_login_and_object_fields_bind_to_actual_actor_and_operations(self):
        tag = "EGIS-" + "b" * 32
        plan = dict(actor_sid="S-1-5-21-201", driver_pid=42, run_id="b" * 32,
                    test_account="egislabtest", test_sid="S-1-5-21-205",
                    registry_target=r"HKU\S-1-5-21-201\Software" + f"\\{tag}\\Probe",
                    file=r"C:\Private\probe.txt")
        login = {"SubjectUserSid": plan["actor_sid"], "ProcessId": "0x2a", "LogonType": "2",
                 "TargetUserName": plan["test_account"], "TargetUserSid": plan["test_sid"]}
        good = parse_xml_event(xml(91, 4624, login))
        self.assertTrue(verify_fields("success", good, plan, {}))
        bad = parse_xml_event(xml(91, 4624, login | {"IpAddress": "192.0.2.5"}))
        self.assertFalse(verify_fields("success", bad, plan, {}))
        failure = parse_xml_event(xml(92, 4625, login | {"SubStatus": "0xc000006a"}))
        self.assertTrue(verify_fields("failure", failure, plan, {}))
        obj = {"Image": r"C:\Windows\System32\WindowsPowerShell\v1.0\powershell.exe", "ProcessId": "42",
               "TargetObject": plan["registry_target"], "Details": tag, "EventType": "SetValue"}
        self.assertTrue(verify_fields("registry_set", SimpleNamespace(event_data=obj), plan, {}))
        self.assertFalse(verify_fields("registry_set", SimpleNamespace(event_data=obj | {"Details": "other"}), plan, {}))
        self.assertTrue(verify_fields("file_delete", SimpleNamespace(event_data=obj | {"TargetFilename": plan["file"]}), plan, {}))
        self.assertFalse(verify_fields("file_create", SimpleNamespace(event_data=obj | {"TargetFilename": r"C:\Foreign\probe.txt"}), plan, {}))

    def test_worker_terminates_and_discards_on_failure(self):
        for action, code in WORKER_FAILURES:
            with self.subTest(action=action):
                self.check_worker_failure(action, code)

    def test_intake_separates_observation_from_admission(self):
        folder, scope, note = receipt(self.root)
        result = verify_run(folder, scope, save(folder / "receipt.json", note))
        assert result["status"] == "VERIFIED_OBSERVATION_SCOPE_NOT_ADMITTED"
        assert result["independence"] == "NOT_ESTABLISHED"
        assert result["gold"] == "NOT_GOLD"
        assert [row["event_record_id"] for row in result["observations"]] == [81, 82, 83]
        assert result["observations"][1]["timestamp_precision_digits"] == 7
        assert result["observations"][1]["raw_message_ref"].endswith("child.xml#0:" + str((folder / "child.xml").stat().st_size))

    def check_intake_rejection(self, receipt, kind):
        folder, scope, note = receipt
        child = folder / "child.xml"
        if kind == "raw_mutation":
            child.write_bytes(child.read_bytes() + b"\n")
        if kind == "membership":
            (folder / "other.xml").write_bytes(b"<Event/>")
        if kind == "partial":
            note["status"] = "FAILED_NOT_ELIGIBLE"
        if kind in ("foreign_host", "wrong_creator"):
            old, new = (b"isolated-guest", b"foreign-host") if kind == "foreign_host" else (b">0x14<", b">0x29<")
            raw = child.read_bytes().replace(old, new)
            child.write_bytes(raw)
            note["records"][1]["sha256"] = sha256(raw)
        digest = save(folder / "receipt.json", note)
        with self.assertRaises(ValueError):
            verify_run(folder, scope, "0" * 64 if kind == "transfer" else digest)

    def test_splunk_exact_request_and_quarantine(self):
        def opener(req, *, timeout):
            assert timeout == 15
            assert req.full_url == "https://logs.example.test:8089/services/search/jobs/export"
            assert req.method == "POST"
            assert req.headers["Authorization"] == "Bearer fixture-not-a-secret"
            body = parse_qs(req.data.decode("ascii"))
            assert body["count"] == ["50"]
            assert 'index="egis" host="isolated-guest" sourcetype="XmlWinEventLog"' in body["search"][0]
            return io.BytesIO(json.dumps(result()).encode())

        rows = PilotSearch(policy(), opener=opener).search(tenant_id="tenant", incident_id="incident")
        assert rows[0]["status"] == "QUARANTINE_NOT_ADMITTED"
        assert rows[0]["record_id"] == "11"
        assert rows[0]["source_payload_sha256"] == sha256(rows[0]["exported_xml"].encode())

    def test_splunk_rejects_server_scope_violation(self):
        for payload in REJECT_SPLUNK:
            with self.subTest(size=len(payload)), self.assertRaises(ValueError):
                service = PilotSearch(policy(), opener=lambda *_args, **_kwargs: io.BytesIO(payload))
                service.search(tenant_id="tenant", incident_id="incident")

    def test_splunk_policy_refuses_unapproved_scope_and_endpoint(self):
        tmp_path = self.root
        def unexpected(*args, **kwargs):
            self.fail("transport should not be reached")

        with self.assertRaises(PermissionError):
            PilotSearch(policy(), opener=unexpected).search(tenant_id="other", incident_id="incident")
        with self.assertRaises(PermissionError):
            PilotSearch(policy(enabled=False), opener=unexpected).search(tenant_id="tenant", incident_id="incident")
        with self.assertRaises(ValueError):
            policy(endpoint="http://logs.example.test:8089")
        with self.assertRaises(ValueError):
            policy(endpoint="https://logs.example.test:8089/other")
        original, = policy().scopes
        with self.assertRaisesRegex(ValueError, "overlapping"):
            policy(scopes=(original, SearchScope("other", "incident", "egis", "isolated-guest",
                                                "2026-12-06T08:10:00Z", "2026-12-06T08:20:00Z")))
        with self.assertRaisesRegex(ValueError, "window"):
            policy(scopes=(SearchScope("tenant", "incident", "egis", "isolated-guest",
                                      "2026-12-06T08:00:00Z", "2026-12-06T08:15:01Z"),))
        pem = tmp_path / "ca.pem"
        pem.write_text("unauthorized bytes")
        with self.assertRaisesRegex(ValueError, "approved_ca_hash"):
            tls_opener(policy(ca_path=str(pem)))
        assert NoRedirect().redirect_request(Request("https://example.test"), None, 307, "", {},
                                             "https://other.test") is None

    def test_tls_opener_uses_hostname_verification_and_only_pinned_ca(self):
        raw = b"synthetic CA fixture"
        pem = self.root / "ca.pem"
        pem.write_bytes(raw)
        original = ssl.SSLContext

        class ContextSpy(original):
            def load_verify_locations(self, *, cadata):
                self.asserted_ca = cadata

        ssl_fixture = SimpleNamespace(SSLContext=ContextSpy, PROTOCOL_TLS_CLIENT=ssl.PROTOCOL_TLS_CLIENT,
                                      TLSVersion=ssl.TLSVersion)
        with patch("egis_soc.homelab_splunk_v1.ssl", new=ssl_fixture), \
                patch("egis_soc.homelab_splunk_v1.build_opener") as builder:
            tls_opener(policy(ca_path=str(pem), ca_sha256=sha256(raw)))
        proxy, redirect, transport = builder.call_args.args
        self.assertEqual(proxy.proxies, {})
        self.assertIsInstance(redirect, NoRedirect)
        self.assertTrue(transport._context.check_hostname)
        self.assertEqual(transport._context.verify_mode, ssl.CERT_REQUIRED)
        self.assertEqual(transport._context.minimum_version, ssl.TLSVersion.TLSv1_2)
        self.assertEqual(transport._context.asserted_ca, raw.decode())

    def check_worker_failure(self, action, code):
        tmp_path = self.root
        limits = Limits(seconds=1.5 if action == "hang" else 10,
            rss_bytes=1 if action == "rss" else 8 * 1024**3,
            phases={"startup": 10, "verification": 0.1})
        t = monotonic()
        with self.assertRaisesRegex(WorkerFailure, code):
            supervised(worker, action, private_root=tmp_path, limits=limits,
                       cancelled=lambda: action == "cancel" and monotonic() - t > 0.3)
        assert monotonic() - t < 12
        assert not tuple(tmp_path.iterdir())

    def test_worker_returns_only_complete_payload(self):
        tmp_path = self.root
        assert supervised(worker, "ok", private_root=tmp_path, cancelled=lambda: False) == {"complete": True}
        assert not tuple(tmp_path.iterdir())

    def test_authentication_review_only_and_kill_switch(self):
        data = {"incident_id": INCIDENT, "tenant_id": TENANT}
        with TestClient(build_app(), base_url="http://127.0.0.1", client=("127.0.0.1", 1)) as client:
            assert not client.get("/health").json()["enabled"]
            assert client.post("/incidents/review", json=data).status_code == 503

        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            identity = ReviewIdentity("fixture-analyst", make_password_hash(PASSWORD))
            app = build_app(enabled=True, archive_root=root, identity=identity, approved=True,
                            groups=("S12",), runner=fake_report)
            with TestClient(app, base_url="http://127.0.0.1", client=("127.0.0.1", 1)) as client:
                assert client.post("/incidents/review", json=data).status_code == 401
                assert client.post("/login", json={"password": PASSWORD}, headers={"Origin": "https://not-local.test"}).status_code == 403
                token = client.post("/login", json={"password": PASSWORD}).json()["token"]
                headers = {"Authorization": f"Bearer {token}"}
                assert client.post("/incidents/review", json=data | {"tenant_id": "PDS01-AR-aabbccddeeff"}, headers=headers).status_code == 403
                assert client.post("/incidents/review", json=data | {"incident_id": "PDS01-DEV-S03-v1"}, headers=headers).status_code == 403
                assert client.post("/incidents/review", json=data | {"path": "untrusted"}, headers=headers).json() == {"detail": "invalid_request"}
                response = client.post("/incidents/review", json=data, headers=headers)
                assert response.status_code == 200, response.text
                report = response.json()["report"]
                assert report["review_status"] == "PENDING_ANALYST_REVIEW"
                assert report["automatic_admission"] is False
                assert len(list(root.glob("*.json"))) == 1
                (root / "STOP").touch()
                assert client.post("/incidents/review", json=data, headers=headers).status_code == 503
                assert len(list(root.glob("*.json"))) == 1

    def test_kill_switch_cancels_inflight_review(self):
        data = {"incident_id": INCIDENT, "tenant_id": TENANT}
        identity = ReviewIdentity("fixture-analyst", make_password_hash(PASSWORD))
        app = build_app(enabled=True, archive_root=self.root, identity=identity, approved=True,
                        groups=("S12",), runner=waiting_report)
        with TestClient(app, base_url="http://127.0.0.1", client=("127.0.0.1", 1)) as client:
            token = client.post("/login", json={"password": PASSWORD}).json()["token"]
            response = []
            pending = Thread(target=lambda: response.append(client.post(
                "/incidents/review", json=data, headers={"Authorization": f"Bearer {token}"})),
                daemon=True)
            pending.start()
            deadline = monotonic() + 8
            while not list(self.root.glob(".worker-*")) and monotonic() < deadline:
                sleep(0.025)
            observed_worker = bool(list(self.root.glob(".worker-*")))
            (self.root / "STOP").touch()
            pending.join(8)
            self.assertTrue(observed_worker)
            self.assertFalse(pending.is_alive())
            self.assertEqual(response[0].status_code, 503)
            self.assertFalse(list(self.root.glob("*.json")))
            self.assertFalse(list(self.root.glob(".worker-*")))

    def test_review_claims_never_confirms_semantic_parent_command_line_as_child(self):
        text = 'Child CommandLine is the same as the parent command line'
        trace = {"prediction": "supported", "origin": "semantic_hypothesis", "disposition": "DECISIVE",
                 "evidence_ids": [], "review_required": True, "automatic_admissible": False}
        row = {"claim_id": "claim-1", "text": text, "prediction": "supported", "citation_ids": ["e1"],
               "review_required": True, "decision_trace": trace}
        report = {"claims": [row], "repair_history": [], "evidence": [{"evidence_id": "e1"}]}
        assert review_claims(report)[0]["state"] == "SEMANTIC_HYPOTHESIS_NOT_CONFIRMED"
        with self.assertRaises(PermissionError):
            review_claims(report | {"claims": [row | {"citation_ids": ["foreign"]}]})

    def test_ollama_listener_requires_loopback_and_exact_identity(self):
        def listeners(addresses):
            return [SimpleNamespace(status="LISTEN", laddr=SimpleNamespace(ip=address, port=11434), pid=pid)
                    for address, pid in addresses]

        with patch("psutil.net_connections", return_value=listeners([("127.0.0.1", 42)])):
            self.assertEqual(loopback_pid(), 42)
        with patch("psutil.net_connections", return_value=listeners([("0.0.0.0", 42)])):
            with self.assertRaisesRegex(PermissionError, "loopback"):
                loopback_pid()
        with patch("psutil.net_connections", return_value=listeners([("127.0.0.1", 42), ("::1", 12)])):
            with self.assertRaisesRegex(PermissionError, "identity"):
                loopback_pid()
