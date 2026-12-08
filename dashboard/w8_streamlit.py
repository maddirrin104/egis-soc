"""Streamlit view for the local, synthetic-only W8 FastAPI adapter."""

from __future__ import annotations

import json
import os
from urllib.error import HTTPError, URLError
from urllib.parse import quote, urlsplit
from urllib.request import Request, urlopen

import streamlit as st


def local_api_url() -> str:
    value = os.environ.get("EGIS_API_URL", "http://127.0.0.1:8769").rstrip("/")
    parsed = urlsplit(value)
    try:
        port = parsed.port
    except ValueError:
        raise ValueError("EGIS_API_URL must be a loopback HTTP origin") from None
    if (parsed.scheme != "http" or parsed.hostname != "127.0.0.1"
            or port is None or parsed.path or parsed.query or parsed.fragment
            or parsed.username or parsed.password):
        raise ValueError("EGIS_API_URL must be a loopback HTTP origin")
    return value


def api_request(base: str, method: str, path: str, *, payload: dict | None = None,
                token: str | None = None):
    if method not in {"GET", "POST"} or not path.startswith("/api/"):
        raise ValueError("invalid_api_request")
    body = None if payload is None else json.dumps(payload).encode("utf-8")
    headers = {"Accept": "application/json"}
    if body is not None:
        headers["Content-Type"] = "application/json"
    if token:
        headers["Authorization"] = "Bearer " + token
    request = Request(base + path, data=body, headers=headers, method=method)
    try:
        with urlopen(request, timeout=15) as response:
            return json.load(response)
    except HTTPError as exc:
        raise ValueError(f"API {exc.code}: {path}") from exc
    except URLError as exc:
        raise ValueError("local API unavailable") from exc


def main() -> None:
    st.set_page_config(page_title="EGIS-SOC analyst demo", layout="wide")
    st.title("EGIS-SOC analyst demo")
    st.caption("Synthetic development cases · independent research evaluation not run")
    try:
        base = local_api_url()
        health = api_request(base, "GET", "/api/health")
        incidents = api_request(base, "GET", "/api/incidents")
        if not isinstance(incidents, list) or not incidents:
            raise ValueError("no demo incidents")
    except ValueError as exc:
        st.error(str(exc))
        return

    st.info(f"API: {health['status']} · analyst writes: {health['review_mutations']}")
    selected = st.selectbox("Incident", incidents,
                            format_func=lambda row: row["incident_id"])
    incident_id = selected["incident_id"]
    if incident_id not in {"SYN-W8-POSITIVE", "SYN-W8-NEGATIVE"}:
        st.error("Unknown synthetic incident")
        return
    encoded = quote(incident_id, safe="")
    try:
        report = api_request(base, "GET", "/api/reports/" + encoded)
    except ValueError as exc:
        st.error(str(exc))
        return

    overview, evidence_tab, repair_tab, review_tab = st.tabs(
        ["Report and claims", "Evidence", "Omissions and repair", "Analyst review"])
    with overview:
        st.subheader("Original draft")
        st.text(report["original_draft_text"])
        st.subheader("Draft candidates")
        for claim in report["draft_candidates"]:
            st.text(claim["text"])
            st.caption(f"{claim['prediction']} · S2: {claim['s2_action']}")
            st.write("Citations:", ", ".join(
                item["evidence_id"] for item in claim["citations"]) or "none")
            if claim["review_reasons"]:
                st.write("Review warnings:", ", ".join(claim["review_reasons"]))
        st.subheader("Final claims")
        for claim in report["final_claims"]:
            st.text(claim["text"])
            st.caption(f"{claim['prediction']} · review required: {claim['review_required']}")
            st.write("Citations:", ", ".join(claim["citation_ids"]))
        st.download_button("Export report JSON", json.dumps(report, indent=2),
                           file_name=incident_id + "-synthetic-report.json",
                           mime="application/json")
    with evidence_tab:
        for item in report["evidence"]:
            if item["incident_id"] != incident_id:
                st.error("Evidence scope mismatch")
                return
            with st.expander(item["evidence_id"]):
                st.code(item["raw_message"], language="text")
                st.json(item)
    with repair_tab:
        st.subheader("Operational omission candidates")
        st.json(report["omission_findings"])
        st.subheader("Controlled repair and reverification")
        st.json(report["repair_history"])
        st.json(report["repair_verifications"])
        st.caption("Operational omission candidates are not independent gold facts.")
    with review_tab:
        if health["review_mutations"] != "AUTHENTICATED_LOCAL":
            st.info("Review writes are disabled. Configure a local reviewer and private directory.")
            return
        token = st.session_state.get("egis_review_token")
        if not token:
            with st.form("review_login"):
                password = st.text_input("Review password", type="password")
                login = st.form_submit_button("Sign in")
            if login:
                try:
                    session = api_request(base, "POST", "/api/login",
                                          payload={"password": password})
                    st.session_state["egis_review_token"] = session["token"]
                    st.rerun()
                except ValueError as exc:
                    st.error(str(exc))
            return
        try:
            snapshot = api_request(base, "GET", "/api/reviews/" + encoded,
                                   token=token)
            audit = api_request(base, "GET", "/api/reviews/" + encoded + "/audit",
                                token=token)
        except ValueError as exc:
            st.session_state.pop("egis_review_token", None)
            st.error(str(exc))
            return
        st.write("Review status:", snapshot["review"]["status"])
        st.json(snapshot["review"])
        st.write("Audit records:", len(audit))
        st.json(audit)
        if st.button("Sign out"):
            try:
                api_request(base, "POST", "/api/logout", token=token)
            finally:
                st.session_state.pop("egis_review_token", None)
                st.rerun()
        actions = ["start_review", "accept_claim", "reject_claim",
                   "request_claim_changes", "request_report_changes",
                   "approve_report", "reject_report", "start_revision", "note"]
        with st.form("review_action"):
            action = st.selectbox("Decision", actions)
            claim_id = None
            if action in {"accept_claim", "reject_claim", "request_claim_changes"}:
                claim_ids = [item["claim_id"] for item in report["final_claims"]]
                claim_id = st.selectbox("Final claim", claim_ids)
            reason = st.text_area("Rationale", max_chars=4000)
            submit = st.form_submit_button("Record decision")
        if submit:
            try:
                if not reason.strip():
                    raise ValueError("Enter a rationale before recording a decision")
                api_request(base, "POST", "/api/reviews/" + encoded + "/actions",
                            payload={"action": action, "claim_id": claim_id,
                                     "reason": reason.strip(),
                                     "expected_version": snapshot["report_version"]},
                            token=token)
                st.rerun()
            except ValueError as exc:
                st.error(str(exc))


if __name__ == "__main__":
    main()
