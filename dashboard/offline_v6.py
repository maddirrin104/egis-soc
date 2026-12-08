"""Streamlit V6 development client. Literal text only; no rendered model HTML."""
import json
import os
import urllib.request
from urllib.parse import urlsplit
import streamlit as st


def main():
    st.set_page_config(page_title="EGIS-SOC V6 offline", layout="wide")
    st.title("EGIS-SOC · Offline analyst review")
    base = os.environ.get("EGIS_V6_API_URL", "http://127.0.0.1:8772")
    origin = urlsplit(base)
    if (origin.scheme != "http" or origin.hostname != "127.0.0.1" or not origin.port
            or origin.path or origin.query or origin.fragment or origin.username or origin.password):
        st.error("API must use a loopback HTTP origin")
        return

    def api(path, payload=None):
        request = urllib.request.Request(base + "/api/runtime/" + path,
            data=None if payload is None else json.dumps(payload, allow_nan=False).encode(),
            headers={"Content-Type": "application/json"})
        with urllib.request.urlopen(request, timeout=600) as response:
            return json.load(response)

    try:
        health = api("health")
        st.caption(f"Verifier: {health['verifier']} · Mandatory review · No automatic admission")
        st.info("Development candidate, not a selected final model. Offline only; no live Splunk.")
        source = st.selectbox("Already-triaged incident", ["synthetic", "S01", "S02", "S03", "S05",
            "S06", "S07", "S08", "S10", "S11", "S12"])
        if st.button("Generate and verify"):
            with st.spinner("Generating, verifying and rechecking bounded repairs"):
                st.session_state["v6_run"] = api("runs", {"source": source})
        result = st.session_state.get("v6_run")
        if result is None:
            return
        # Retrieve authoritative archive/review version before any review write.
        result = api("runs/" + result["run_id"])
        report = result["report"]
        st.text(report["incident_id"] + " · " + report["review_status"])
        claims, evidence, omissions, review = st.tabs(["Claims", "Evidence", "Omissions / repairs", "Review"])
        with claims:
            st.subheader("Generated draft claims")
            for claim in report["claims"]:
                st.text(claim["text"])
                st.text(claim["prediction"] + " · " + ", ".join(claim["citation_ids"]))
                with st.expander("Verification trace " + claim["claim_id"]):
                    st.json(claim)
            st.subheader("Retained draft, including reverified repairs")
            for claim in report["s3_claims"]:
                st.text(claim["text"])
                st.text(claim["prediction"] + " · " + ", ".join(claim["citation_ids"]))
            st.download_button("Export immutable draft", json.dumps(result, ensure_ascii=False, indent=2),
                               file_name="offline-v6-report.json", mime="application/json")
        with evidence:
            st.caption("Citation validity alone does not establish factual support.")
            for event in report["evidence"]:
                with st.expander(event["evidence_id"]):
                    st.json(event)
        with omissions:
            st.caption("Source-field candidates, not human-annotated critical facts.")
            st.write("Unresolved operational candidates:", len(report["omissions_after"]))
            st.json(report["repair_history"])
            with st.expander("Remaining candidates"):
                st.json(report["omissions_after"])
        with review:
            st.caption("Operational assessment does not create research gold or admission.")
            if health["review_mutations"] == "DISABLED":
                st.info("An existing authenticated reviewer configuration is required.")
            else:
                with st.form("v6_assessment", clear_on_submit=True):
                    password = st.text_input("Reviewer password", type="password")
                    reason = st.text_area("Item-specific assessment and evidence rationale")
                    disposition = st.selectbox("Assessment", ["needs_changes", "reviewed_with_warnings", "rejected"])
                    submitted = st.form_submit_button("Record authenticated assessment")
                if submitted:
                    token = api("login", {"password": password})["token"]
                    try:
                        record = api("runs/" + result["run_id"] + "/review", {
                            "token": token, "expected_version": result["review_version"],
                            "report_sha256": result["manifest"]["report_sha256"],
                            "reason": reason, "disposition": disposition})
                        st.json(record)
                    finally:
                        api("logout", {"token": token})
    except (OSError, ValueError, KeyError):
        st.error("Request failed. No mock result was substituted. Inspect the local service.")


if __name__ == "__main__":
    main()
