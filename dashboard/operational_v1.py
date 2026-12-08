"""Analyst-facing client for the explicitly selected operational v1 host."""
import json
import os
import urllib.request
from urllib.parse import urlsplit
import streamlit as st


def main():
    st.set_page_config(page_title="EGIS-SOC supervised pilot", layout="wide")
    st.title("EGIS-SOC · Analyst-supervised runtime")
    base = os.environ.get("EGIS_OPERATIONAL_API_URL", "http://127.0.0.1:8771")
    origin = urlsplit(base)
    if (origin.scheme != "http" or origin.hostname != "127.0.0.1" or not origin.port
            or origin.path or origin.query or origin.fragment or origin.username or origin.password):
        st.error("Operational API must be a loopback HTTP origin")
        return
    def api(path, payload=None):
        body = None if payload is None else json.dumps(payload).encode()
        request = urllib.request.Request(base + "/api/runtime/" + path, data=body,
            headers={"Content-Type": "application/json"})
        with urllib.request.urlopen(request, timeout=240) as response:
            return json.load(response)
    try:
        health = api("health")
        st.caption(f"Verifier: {health['verifier']} · Mandatory analyst review · No automatic admission")
        st.info("Local actual-model smoke / admitted PDS-01 development. Live Splunk is not connected.")
        source = st.selectbox("Incident source", ["synthetic", "S01", "S02", "S03", "S05",
            "S06", "S07", "S08", "S10", "S11", "S12"])
        if st.button("Generate and verify incident draft"):
            with st.spinner("Generating, verifying and checking omissions"):
                st.session_state["operational_run"] = api("runs", {"source": source})
        result = st.session_state.get("operational_run")
        if result:
            report = result["report"]
            st.write("Incident", report["incident_id"], "·", report["review_status"])
            draft, evidence, repairs, review = st.tabs(["Claims", "Source evidence", "Omissions and repair", "Review"])
            with draft:
                st.write("Original generated claims")
                for claim in report["claims"]:
                    st.write(claim["text"])
                    st.caption(claim["prediction"] + " · Citations: " + ", ".join(claim["citation_ids"]))
                    with st.expander("Verification audit · " + claim["claim_id"]):
                        st.json(claim)
                st.write("Final S3-v1 draft (still requires review)")
                for claim in report["s3_claims"]:
                    st.write(claim["text"])
                    st.caption(claim["prediction"] + " · Citations: " + ", ".join(claim["citation_ids"]))
                st.download_button("Export report", json.dumps(report, ensure_ascii=False, indent=2),
                    file_name="incident-report.json", mime="application/json")
            with evidence:
                for event in report["evidence"]:
                    with st.expander(event["evidence_id"] + " · " + event["source_ref"]):
                        st.json(event)
            with repairs:
                st.caption("Operational candidates are not independently annotated critical facts.")
                st.write("Unresolved coverage candidates:", len(report["omissions_after"]))
                for repair in report["repair_history"]:
                    st.write("Round", repair["iteration"], "·", repair["reverification"]["prediction"],
                        "· included in draft:", repair["included_in_draft"])
                with st.expander("Omission and reverification audit"):
                    st.json(report["omissions_after"])
                    st.json(report["repair_history"])
            with review:
                if health["review_mutations"] == "DISABLED":
                    st.info("Authenticated reviewer configuration is required to record an assessment.")
                else:
                    password = st.text_input("Reviewer password", type="password")
                    reason = st.text_area("Assessment rationale")
                    decision = st.selectbox("Disposition", ["needs_changes", "reviewed_with_warnings", "rejected"])
                    version = st.number_input("Current review version", min_value=0, step=1)
                    if st.button("Record authenticated assessment"):
                        token = api("login", {"password": password})["token"]
                        st.json(api("runs/" + result["run_id"] + "/review", {
                            "token": token, "reason": reason, "disposition": decision,
                            "expected_version": int(version)}))
    except (OSError, ValueError, KeyError):
        st.error("Runtime request failed. No mock result has been substituted; inspect the local service.")


if __name__ == "__main__":
    main()
