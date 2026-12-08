"""Loopback-only analyst client for approved operational jobs."""
import json
from urllib.error import HTTPError, URLError
from urllib.request import ProxyHandler, Request, build_opener

import streamlit as st

from egis_soc.homelab_splunk_v1 import NoRedirect

BASE = "http://127.0.0.1:8773"


def api(path, payload=None, *, timeout=5):
    headers = {}
    if st.session_state.get("token"):
        headers["Authorization"] = "Bearer " + st.session_state.token
    body = None
    if payload is not None:
        headers["Content-Type"] = "application/json"
        body = json.dumps(payload).encode("utf-8")
    try:
        opener = build_opener(ProxyHandler({}), NoRedirect())
        with opener.open(Request(BASE + path, data=body, headers=headers), timeout=timeout) as response:
            raw = response.read(4_100_001)
            if len(raw) > 4_100_000:
                raise ValueError("oversized_api_reply")
            return json.loads(raw)
    except HTTPError as exc:
        if exc.code == 401:
            st.session_state.pop("token", None)
        st.error(f"Request refused (HTTP {exc.code}).")
    except (URLError, OSError, ValueError):
        st.error("The local pilot API did not return a usable response.")
    return None


def show_report(report):
    st.subheader("Incident evidence")
    st.text(f"{report['incident_id']} · tenant {report['tenant_id']}")
    st.text(f"Model: {report['mode']} ({report['calibration']})"
            f" · {report['total_seconds']:.1f} s · config {report['config_sha256'][:12]}")
    st.info("Exact approved subset. No incident outcome or closure is automatically confirmed.")
    st.text(f"{len(report['evidence'])} retrieved / {report['admitted_evidence_count']} admitted")
    timeline = sorted(report["evidence"], key=lambda e: e["timestamp_utc"])
    st.dataframe([{"Time (UTC)": e["timestamp_utc"], "Host": e["host"],
                   "Event": e["event_id"], "Evidence": e["evidence_id"]} for e in timeline],
                 hide_index=True)
    for event in timeline:
        with st.expander(f"Event {event['event_id']} · record {event['event_record_id']}"):
            st.json(event, expanded=False)
    st.subheader("Claims for analyst review")
    for row in report["claims_for_review"]:
        with st.expander(f"{row['claim_id']} · {row['state']}"):
            st.text(row["text"])
            st.json({"citations": row["citation_ids"], "rule_trace": row["trace"],
                     "semantic": row["semantic"]}, expanded=False)
    with st.expander("Missing observations, repairs and uncertainty"):
        st.json({"remaining_omissions": report["omissions_after"], "repairs": report["repairs"],
                 "uncertainties": report["uncertainties"], "stage_seconds": report["timings"]},
                expanded=False)


def main():
    st.set_page_config(page_title="EGIS-SOC analyst pilot", layout="wide")
    st.title("EGIS-SOC analyst pilot")
    if not st.session_state.get("token"):
        with st.form("login", clear_on_submit=True):
            password = st.text_input("Analyst password", type="password")
            if st.form_submit_button("Sign in") and password:
                result = api("/login", {"password": password})
                if result:
                    st.session_state.token = result["token"]
                    st.rerun()
        return
    if st.button("Sign out"):
        api("/logout", {})
        st.session_state.pop("token", None)
        st.session_state.pop("job_id", None)
        st.rerun()
    scope = api("/operational/scope")
    if not scope:
        return
    st.text(f"Approved scope: {scope['incident_id']} · {scope['tenant_id']}")
    if st.button("Review approved evidence"):
        result = api("/operational/jobs", {key: scope[key] for key in ("tenant_id", "incident_id")})
        if result:
            st.session_state.job_id = result["job_id"]
    if not st.session_state.get("job_id"):
        return
    path = "/operational/jobs/" + st.session_state.job_id
    st.button("Refresh job")
    job = api(path)
    if not job:
        return
    status = job["status"]
    st.text(f"Job: {status}")
    if status in {"RUNNING", "CANCELLING"}:
        if st.button("Cancel analysis", disabled=status == "CANCELLING"):
            api(path + "/cancel", {})
            st.rerun()
        return
    if status == "TECHNICAL_FAILURE_NO_REPORT":
        st.error("Analysis failed; no report was committed.")
        return
    if not job["report_sha256"]:
        return
    payload = api(path + "/report")
    if not payload:
        return
    show_report(payload["report"])
    if status == "REPORT_READY":
        with st.form("review"):
            disposition = st.selectbox("Review disposition", ["REVIEWED", "FOLLOW_UP_REQUIRED"])
            note = st.text_area("Analyst note", max_chars=1000)
            if st.form_submit_button("Record review") and note.strip():
                if api(path + "/review", {"disposition": disposition, "note": note}):
                    st.rerun()


if __name__ == "__main__":
    main()
