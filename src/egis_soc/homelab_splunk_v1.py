"""Read-only Splunk pilot boundary. Results remain quarantined, not evidence."""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import timedelta
import re
import ssl
from threading import Lock
from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, HTTPSHandler, ProxyHandler, build_opener

from egis_soc.prospective_lab_v2 import read, sha256, utc
from egis_soc.sources.public_xml_boundary_preview import parse_xml_event
from egis_soc.w8_splunk import SplunkReadOnlyConfig, SplunkReadOnlySearch

HOST = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,127}\Z")
SCOPE_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,99}\Z")
SOURCETYPE = "XmlWinEventLog"
WINDOW = timedelta(minutes=15)
TIMEOUT = 15
PROVIDERS = {
    "Security": ("Microsoft-Windows-Security-Auditing", {4624, 4625}),
    "Microsoft-Windows-Sysmon/Operational": ("Microsoft-Windows-Sysmon", {1}),
}


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


@dataclass(frozen=True)
class SearchScope:
    tenant_id: str
    incident_id: str
    index: str
    host: str
    earliest_utc: str
    latest_utc: str
    sourcetype: str = SOURCETYPE

    def times(self):
        earliest, latest = utc(self.earliest_utc), utc(self.latest_utc)
        if (not timedelta(0) < latest - earliest <= WINDOW
                or earliest.microsecond or latest.microsecond):
            raise ValueError("splunk_window_outside_policy")
        return earliest, latest


@dataclass(frozen=True)
class SearchPolicy:
    endpoint: str
    ca_path: str
    ca_sha256: str
    scopes: tuple[SearchScope, ...]
    token: str = field(repr=False)
    enabled: bool = False

    def __post_init__(self):
        url = urlsplit(self.endpoint)
        if (url.scheme != "https" or not url.hostname or not HOST.fullmatch(url.hostname)
                or url.path or url.netloc != f"{url.hostname}:{url.port}" or not url.port
                or not 1 <= url.port <= 65535 or url.query or url.fragment
                or self.endpoint != f"https://{url.hostname}:{url.port}"
                or not re.fullmatch(r"[0-9a-f]{64}", self.ca_sha256)
                or type(self.scopes) is not tuple or not self.scopes
                or type(self.enabled) is not bool):
            raise ValueError("invalid_pilot_transport_policy")
        seen = set()
        for scope in self.scopes:
            key = (scope.tenant_id, scope.incident_id)
            physical = (scope.index, scope.host.casefold(), scope.sourcetype)
            earliest, latest = scope.times()
            if (not all(SCOPE_ID.fullmatch(part) for part in key)
                    or not HOST.fullmatch(scope.host) or scope.sourcetype != SOURCETYPE
                    or key in seen):
                raise ValueError("invalid_or_ambiguous_pilot_scope")
            seen.add(key)
            for prior in self.scopes:
                if prior is scope:
                    break
                if physical == (prior.index, prior.host.casefold(), prior.sourcetype):
                    start, end = prior.times()
                    if start < latest and earliest < end:
                        raise ValueError("overlapping_pilot_scopes")
        # Reuse W8 endpoint, token and index validation; no legacy code changes.
        self.transport_config()

    def transport_config(self):
        return SplunkReadOnlyConfig(self.endpoint, self.token,
            tuple(sorted({scope.index for scope in self.scopes})),
            timeout_seconds=TIMEOUT, max_events=50, enabled=self.enabled)


def tls_opener(policy):
    raw = read(policy.ca_path, 1_000_000)
    if sha256(raw) != policy.ca_sha256:
        raise ValueError("approved_ca_hash_mismatch")
    context = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
    context.minimum_version = ssl.TLSVersion.TLSv1_2
    context.load_verify_locations(cadata=raw.decode("ascii"))
    return build_opener(ProxyHandler({}), NoRedirect(), HTTPSHandler(context=context)).open


class PilotSearch:
    def __init__(self, policy, *, opener=None):
        self.policy = policy
        self._opener = opener
        self._busy = Lock()

    def search(self, *, tenant_id, incident_id):
        if not self.policy.enabled:
            raise PermissionError("pilot_splunk_disabled")
        scope = next((s for s in self.policy.scopes
                      if (s.tenant_id, s.incident_id) == (tenant_id, incident_id)), None)
        if scope is None:
            raise PermissionError("pilot_splunk_scope_not_authorized")
        if not self._busy.acquire(blocking=False):
            raise RuntimeError("pilot_splunk_busy")
        try:
            earliest, latest = scope.times()
            opener = self._opener if self._opener is not None else tls_opener(self.policy)
            # Bind the only permitted URL/method and reject any out-of-scope
            # server result, even when the server ignores the SPL filters.
            endpoint = self.policy.endpoint + "/services/search/jobs/export"

            def exact_request(request, *, timeout):
                if request.full_url != endpoint or request.get_method() != "POST" or timeout != TIMEOUT:
                    raise PermissionError("pilot_splunk_request_drift")
                return opener(request, timeout=timeout)

            search = SplunkReadOnlySearch(self.policy.transport_config(), opener=exact_request)
            rows = search.search(index=scope.index, host=scope.host, earliest=earliest, latest=latest)
            # "head 50" cannot distinguish exactly 50 from a truncated search.
            if len(rows) == search.config.max_events:
                raise ValueError("pilot_splunk_saturated_scope")
            checked = []
            seen = set()
            for item in rows:
                row = item["result"]
                xml = row["_raw"].encode("utf-8")
                event = parse_xml_event(xml)
                provider, codes = PROVIDERS.get(event.channel, ("", set()))
                # Physical source is mapped through a disjoint, operator-owned
                # table. Never trust tenant/incident tags supplied by the server.
                if (row.get("index") != scope.index or row.get("host") != scope.host
                        or row.get("sourcetype") != scope.sourcetype
                        or event.provider != provider or event.event_id not in codes
                        or event.computer.casefold() != scope.host.casefold()
                        or not earliest <= event.timestamp_utc < latest
                        or (event.channel, event.event_record_id) in seen):
                    raise ValueError("pilot_splunk_response_outside_scope")
                seen.add((event.channel, event.event_record_id))
                checked.append({"tenant_id": tenant_id, "incident_id": incident_id,
                    "index": scope.index, "host": scope.host, "sourcetype": scope.sourcetype,
                    "status": "QUARANTINE_NOT_ADMITTED", "source_payload_sha256": sha256(xml),
                    "record_id": event.event_record_id, "channel": event.channel,
                    "timestamp_original": event.timestamp_original, "exported_xml": row["_raw"]})
            return checked
        finally:
            self._busy.release()
