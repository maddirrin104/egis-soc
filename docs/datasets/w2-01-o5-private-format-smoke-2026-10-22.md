# W2-01 O5 private-research format smoke test — 2026-10-22

**Status:** bounded diagnostic under the two-artifact D-017 private-research scope and the owner's D-019 O5 source preference. This is **not** Environment A development release, accepted evidence, an incident, gold, model work or approval of D-018. Raw ZIPs were read only; the exact-byte, reason-coded receipt was created by exclusive write under the ignored private diagnostic root. No raw telemetry, endpoint, command line, full member name or private path is in this report.

## Authorization and preflight

- [D-017](../context/DECISION_LOG.md) permits only `O5-JNDI-SYSMON` and `O5-JNDI-PCAP` at OTRF commit `d9d40ef123d2c87d5d3df28c96bcab4f0faccc87` for private academic research. [D-019](../context/DECISION_LOG.md) retains O5 as the owner's preferred research source **without** changing D-017/D-018 rights, custody, A or B gates. [D-018](../context/DECISION_LOG.md) is still PROPOSED.
- [Private diagnostic entrypoint](../../src/egis_soc/o5_private_diagnostic.py) required the exact eight-revision manifest head `991627070cdda7c91a50fec52f60c5b0cbc309092dcfce627068960595840479`, both expected candidate IDs, pinned URL/revision, acquired/private-research rights evidence, registered length/SHA-256 and pinned Git blob ID. It called the existing [source registry verifier](../../src/egis_soc/source_registry.py), reread the bounded ZIP bytes, then checked the one regular ZIP member, path/compression/size/CRC and record limits before parsing. No synthetic A gate was altered or invoked with a disguised source identity.
- The two ZIPs again matched the [registered local byte identities](w2-01-source-register.md): Syslog 7,031 bytes / SHA-256 `c667b9e7e3a7969e3ef612e65a7dd5f122c856aa5e8b89db935b82b18d2f8b69`; PCAP 3,439 bytes / SHA-256 `8ca6128bb0f14c88d9c2bdd6bb29c6ecd8210e5f8c337a4b66d85c5672491c6a`. The private receipt SHA-256 is `ede406affb091d9496f480c4429fb81976fa9e74e2dc77ca6b770b0e0067e241`. The command re-ran the complete check and compared results before publishing that receipt; a repeat of the final diagnostic returned the same receipt digest.
- The legacy acquisition review field reads `internal_a_development` in these historical records, but [the separate authorization contract](w2-01-source-authorization.md) explicitly says that field does **not** grant A use. No current real `a_development_export` decision/head was created; no-argument [A export](../../src/egis_soc/source_registry.py) still releases zero artifacts.

## Actual format and sanitized counts

| Observation | O5-JNDI-SYSMON | O5-JNDI-PCAP |
| --- | --- | --- |
| Safe member type | One `.json`-named member containing **JSON Lines**, 194,767 expanded bytes. Member basename is withheld; name and bytes are hash-bound in the private receipt. | One `.pcap` member, classic PCAP 2.4, 7,958 expanded bytes. Basename withheld. |
| Raw record units | **93 JSONL rows** | **67 packet records**, not canonical security events |
| Parsed/staged metadata | **76 Linux-Sysmon XML records**, 76 distinct embedded EventRecordIDs. Event ID counts: 1:28, 3:6, 5:36, 11:4, 23:2. | **67 packet metadata records**; 65 IPv4 TCP records expose directional IP/port header fields, two are non-IPv4; all use microsecond PCAP timestamps. No application outcome is inferred. |
| Time | All 93 outer `EventTime` strings have explicit offsets and normalize to **2022-05-11 18:10:20–18:10:33 UTC**. | All 67 timestamps parse, **18:10:20.898048–18:10:33.162785 UTC**. |
| Parser quarantine | **16 `malformed_xml_unescaped_ampersand`; 1 `incomplete_xml`**. Raw lines retain exact offset/length/SHA-256 and reason in the private receipt. No repair or silent discard. | **0 packet-format quarantine** in this bounded file. |
| Shared canonical field projection | **76/76 parsed rows** passed the existing [canonical projection](../../src/egis_soc/ingestion.py) on real source-derived values. Non-null counts: host/user/process name 76 each; source/destination IP and ports 6 each; command line 28. No W1 `EvidenceEvent` or permanent ID was constructed. | **0 W1 event candidates**; PCAP remains packet metadata. |

The [diagnostic](../../src/egis_soc/o5_private_diagnostic.py) also recomputed a **structural** directional four-tuple/time check: **3 of 6** Sysmon network-connect rows have a matching PCAP packet within two seconds. This confirms the earlier [O5 review](o5-provenance-lineage-review.md) count, but does not prove one original run, exploit causation, a reverse shell, complete collection or a security-incident boundary. Per-record flow hashes and locators are private; no address was printed.

## Canonical ingestion boundary

The existing [synthetic O5 adapter](../../src/egis_soc/o5_adapter.py) and [canonical handoff](../../src/egis_soc/canonical_ingestion.py) still reject real O5 candidate IDs because no Environment A authorization exists. The private diagnostic reused only their bounded, pure format/projection functions after a separate D-017 verification. It did **not** call the W2-03 accepted-evidence index, assign an incident/tenant or evidence ID, persist a raw snapshot in an inference store, or expose evaluation gold. Thus **76 projection-ready records are not 76 accepted canonical events**. The 17 quarantined XML rows need independent parser/semantic review; the complete-but-bare-ampersand rows must not be silently rewritten as original evidence.

The observed `.json` suffix matters: an initial strict extension check rejected it and the command exited without parsing or changing the source. A synthetic regression now permits `.json` or `.jsonl` **only when the content passes the strict JSONL parser**; `.pcap` remains required for the packet member. The successful run and private receipt above use the corrected diagnostic version. The approved [W1-03 schemas](../../src/egis_soc/schemas.py) were not changed.

## Incident and W2-05 feasibility

There is **one plausible 13-second correlated activity window**, not a human-confirmed incident. No attributable original operator/run/collection ID, verified concrete template, trigger/alert reference, pre/post context, completeness statement, tenant/scope decision or outcome review was supplied by this format diagnostic or the pinned [catalog metadata](https://github.com/OTRF/Security-Datasets/blob/d9d40ef123d2c87d5d3df28c96bcab4f0faccc87/datasets/compound/_metadata/Log4Shell.yaml). The two ZIPs remain **zero qualifying pilot bundles**. Additional OTRF scenario collections may be screened by metadata if O5 alone cannot meet the ≥10 target, but each acquisition/ingestion needs its own owner-authorized registration and lineage review. O1 and Splunk B remain reserved.

| First pilot requirement | Current result / owner |
| --- | --- |
| Exact artifact identity and private diagnostic permission | **VERIFIED for D-017 only**; W2-01 register and this receipt. |
| Environment A ingest/annotation/model-use right; privacy, retention, access logs and trusted authorization head | **BLOCKED — owner, rights/lineage reviewer and custodian.** D-019 is only source preference; D-018 remains proposed. |
| Permanent evidence-ID namespace and operational raw-store custody | **BLOCKED — owner W2-03 policy decision.** Synthetic `SYN-EV1-` IDs cannot be used for real data. |
| Reviewed original run/collection/template, tenant, already-triaged incident boundary and alert refs | **NOT VERIFIED — independent source/incident reviewer.** No incident ID should be invented. |
| Accepted canonical event set with exact source/member/line binding, UTC and quarantine | **INCOMPLETE — Codex after A authorization.** 76 rows are only projection-ready diagnostics; 17 are quarantined. PCAP is metadata. |
| Valid W1 incident bundle, independent critical facts, S/C/I diagnostic pairs | **BLOCKED — W2-04/05 reviewer and W2-06/07/08 annotators.** Source-derived diagnostics stay separate from later frozen primary draft pairs. |
| End-to-end pilot QA and ≥10 distinct accepted incidents | **BLOCKED — W2-10 and dataset governance.** This O5 pair alone proves no qualifying pilot or independent cluster count. |

## Validation and limitations

The new [synthetic tests](../../tests/test_o5_private_diagnostic.py) cover bounded parsing, `.json` JSONL content, XML quarantine, packet-only metadata, structural flow match, safe public summary, repeatability and private receipt tamper detection. The final [CLI](../../scripts/inspect_o5_private.py) printed only aggregates, hashes and `a_development_release=false`; it wrote no raw telemetry to Git or terminal. The command performs no extraction, model inference, training, retrieval or final evaluation.

**Observed checks:** focused `test_o5_private_diagnostic.py` **PASSED 8/8**; existing O5 adapter, binding, canonical ingestion, source registry, incident scope and accepted-evidence suites **PASSED 10/10, 13/13, 15/15, 36/36, 11/11 and 24/24**; full offline unittest **PASSED 229/229**, exit 0. The initial overly strict `.jsonl` extension check failed closed on the verified `.json` member with a sanitized error and no source change; the final `.json`/`.jsonl` strict-content rule then passed tests and the real diagnostic. The final command's private receipt digest is the value above. No test fixture used real O5 bytes.

Remaining gates: D-018 owner/independent disposition, source-specific rights for A use, collection/run and incident boundary evidence, privacy/access-log/retention policy, current trusted authorization head, real evidence-ID policy and human annotation. The safe next Codex task **after those approvals** is a separately scoped W2-02 real-source handoff with source/member/line provenance and fail-closed quarantine; do not promote this private diagnostic to A.
