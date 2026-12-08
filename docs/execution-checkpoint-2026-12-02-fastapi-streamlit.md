# Execution checkpoint: local UI and synthetic memory probe

Date: 2026-12-02. This is an additive engineering task under the latest owner's execution request. The previous NCA stop boundary remains applicable to a new NCA/model cycle; no such cycle was started. Git HEAD at start: `0228669`; the mixed dirty tree was preserved. No files were staged, committed, reset, pushed, or published.

## Completed in this session

- Mounted the existing W8 synthetic WSGI API in a thin FastAPI host with `a2wsgi`; the host has no actual-archive or live-source parameter. It reuses existing incident/evidence scope, report and authenticated review behavior.
- Added a loopback-only server entry point with the existing reviewer environment and external-directory ACL check. Added a Streamlit view for incident selection, original draft, candidate/final claims, citations, warnings, scoped evidence, omissions, repair traces, JSON export and optional analyst decisions/audit records.
- Added pinned optional UI requirements, focused HTTP/auth/scope tests and setup instructions. Corrected the UI's draft-citation lookup after browser inspection.
- Added a separate Windows worker high-water probe for the permitted synthetic W8 archive creator. The final five-run archive passed create/check; maximum worker peak working set was 42,360,832 bytes. [Measurement detail and limits](w8-peak-memory-probe-2026-12-02.md).

Changed or created: `api/w8_fastapi.py`, `api/w8_fastapi_server.py`, `dashboard/w8_streamlit.py`, `requirements-w8-ui.txt`, `tests/test_w8_fastapi.py`, `scripts/w8_peak_probe.py`, `tests/test_w8_peak_probe.py`, `docs/w8-fastapi-streamlit-demo-2026-12-02.md`, `docs/w8-peak-memory-probe-2026-12-02.md`, this checkpoint, and the context files. The context files already had uncommitted owner work; changes are narrow additions. No released pipeline, frozen NCA, protocol, annotation guideline, experiment configuration, split, gold or raw data file was edited. The pre-existing `README.md` edit was left unchanged because W8 archive source pins include it.

## Validation receipt

| Check | Result |
| --- | --- |
| Focused `python -B -m unittest test_w8_fastapi -q` | PASS, 3 tests, exit 0 after final UI correction |
| Full `python -B -m unittest discover -s tests -q` | PASS, final 645 tests, 158.544 s, exit 0; earlier API phase 644/644 also PASS |
| `python -B scripts/check_engineering_release.py` | PASS, 158 pins, exit 0 |
| Editor Problems on four new Python files | No errors |
| `git diff --check` | Exit 0; pre-existing CRLF warnings on context files |
| `python -m pip check`; `scripts/context_status.py --check` | PASS, exit 0 |
| Windows peak probe create/check | PASS, five fresh synthetic workers, final `_02` archive, exit 0 both commands |
| Focused API and peak probe tests | PASS, 4 tests, exit 0 |
| W8 v17 archived source/replay check | PASS after restoring the exact pre-session README bytes |
| Loopback server + Streamlit browser | PASS: both incident views, positive evidence `E-P2`, negative omitted fact/repair; after correction, positive original draft and `E-P2` candidate citation visible. Both services stopped after smoke. |

No new model inference, source acquisition, protected data read, research experiment, live SIEM connection, official annotation, or final evaluation was run. The only new performance execution was the permitted synthetic worker profiling above. The W8 synthetic fixture's fixed logits are not an actual NLI run. The UI is an additional **synthetic development** interface; it does not close live integration or confirmatory criteria.

Research guard: **PASS** on unchanged V0–V3, S0–S3, split/gold/metric/protocol files and synthetic-only case IDs; **PASS** on keeping Supported/Contradicted/Insufficient meanings in the reused W8 API; **UNKNOWN/NOT APPLICABLE** for independent gold quality because no new human annotations or eligible incidents were created. The exact checks were the focused scope/auth tests, full regression, release pins and W8 archive replay above.

## Before and after scope status

| Period or milestone | Before | After |
| --- | --- | --- |
| W1 | Design/protocol acceptance complete | Same |
| W2 | Development PDS-01 accepted; original source admission and independent gold incomplete | Same |
| W3 | Retrieval/V1/V2 engineering available; independent test incomplete | Same |
| W4 | V3 and development diagnostics available; confirmatory matched RQ1 blocked | Same |
| W5 | Internal generation/verification/repair/review implementation available | Same pipeline; additional FastAPI/Streamlit synthetic review interface |
| W6 | Synthetic perturbation/profile preparation; independent B and full resource study incomplete | Additional Windows worker high-water measurement for synthetic W8; B and full resource study still incomplete |
| W7 | Statistics/runners prepared; final calibration/evaluation not run | Same |
| W8 | Internal engineering/academic feasibility delivery; live/public/research delivery incomplete | Additional local API/UI demo and install guide; live/public/research delivery incomplete |
| M1 | Original qualifying pilots 0/10 | 0/10 |
| M2 | Original same-gold V2/V3 milestone not met | Same |
| M3 | Pipeline partial against original scope; independent OOD absent | Same |
| M4 | Original RQ1–RQ3 and public deliverables incomplete | Same |

## Original plan §14 acceptance

| Item | Status after this session |
| --- | --- |
| §14.1 scoped incident/provenance | PARTIAL: development bundles and synthetic demo; original qualified cohort absent |
| §14.1 V1/V2/V3 on same gold split | NOT MET: development comparisons only; independent gold absent |
| §14.1 S0–S3 and independent gold facts/CFR/UCR/CSA | NOT MET: development pipeline exists; independent gold/official metrics absent |
| §14.1 independent OOD and perturbation report | PARTIAL: synthetic perturbations; independent B absent |
| §14.1 latency p50/p95, measured peak RAM, tokens/cost | PARTIAL: synthetic worker high-water and descriptive latency added; actual-model/system peak and cost unavailable |
| §14.1 Splunk-to-review demo | NOT RUN live |
| §14.1 threat-model tests and limitations | PARTIAL: broad synthetic tests and documented limits; no real-world assurance |
| §14.1 reproducibility/scripts and safe data | PARTIAL: internal package and synthetic UI instructions; public release review remains |
| §14.2 source/requirements/config/tests | PARTIAL: internal engineering delivery plus optional pinned UI dependencies |
| §14.2 dataset/splits/annotations/provenance | PARTIAL: development data and protocol; independent gold/B absent |
| §14.2 experiments/ablation/uncertainty | PARTIAL: development/synthetic outputs; confirmatory results unavailable |
| §14.2 FastAPI, Streamlit, Splunk demo | PARTIAL: local synthetic FastAPI/Streamlit added; live Splunk NOT RUN |
| §14.2 academic report | PARTIAL: internal feasibility and engineering reports; original RQ conclusions absent |

## Owner boundary and next executable work

The existing single [owner action packet](datasets/accelerated-owner-actions-2026-12-02.md) contains exact elevated custody diagnostics and Host-first commands, D-026/O5/Environment B decisions and D-043 scope disposition. It remains the consolidated manual action list. Internal receipt integrity alone does not supply the missing historical independent pin. No approval or human label was inferred from this engineering work.

Next unblocked engineering task: build a blinded source-first annotation UI on top of the existing `AnnotationStore`, using only synthetic fixtures for tests and preserving independent initial judgments; keep model predictions hidden. Next source-dependent task, after the owner supplies valid independent custody evidence or a prospective recovery decision: execute the already approved D-036 Host-first intake in the owner Administrator context, then perform source admission before normalization. The original research gates remain closed until independent incidents, gold, B, split/method locks and W7 pre-test checks exist.
