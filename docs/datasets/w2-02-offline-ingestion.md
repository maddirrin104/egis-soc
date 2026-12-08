# W2-02 offline synthetic ingestion and normalization

The [new canonical handoff](w2-02-canonical-handoff.md) documents the
synthetic Windows v2 projection, narrow Splunk-export JSONL profile, O5
Syslog/XML handoff, PCAP staging boundary and W2-01 authorization check.
The historical v1 shape and limits below explain the original parser path.

## Pre-implementation gap inventory — 2026-10-20

The existing `ingest_jsonl_lines` accepts only a strict synthetic Windows
Security/Sysmon JSON object and produces W1 `EvidenceEvent` objects. It keeps
the original line bytes through the W2-03 store, but source-file membership is
only a caller assertion and its normalized mapping has no explicit common
host/user/process/network projection. Splunk-export JSONL has no supported
profile. The O5 ZIP adapter parses Syslog/XML or PCAP into provisional staging
records, and the binding bridge proves synthetic ZIP/member/range/snapshot
ancestry, but neither emits a W1 event or permanent ID. PCAP metadata is not
an approved network-event semantic mapping. The W2-03 accepted-event store
replays only the Windows JSONL parser; there is no accepted Splunk/O5 evidence
index path. All of these paths are offline; the real O5 IDs and B-reserved
sources remain denied. The existing caller-provided incident/tenant IDs and
`acquired_verified` state are not proof of an independently reviewed incident
or Environment A development authorization.

**Status:** synthetic parser implemented; W2-02 remains **IN_PROGRESS** until real-source development access, format validation and W1-03 integration are approved and verified. This document describes only the in-memory JSONL profile exercised by [ingestion.py](../../src/egis_soc/ingestion.py) and [synthetic tests](../../tests/test_ingestion.py). This parser did not read a third-party artifact, live SIEM, homelab capture, sealed data or incident.

**O5 extension, still synthetic only:** [The source-specific staging adapter](w2-02-o5-synthetic-adapter.md) accepts synthetic O5-shaped ZIP/JSONL and PCAP fixtures, retaining byte/member provenance and explicit quarantine. It is separate from this W1-event-producing Windows profile and denies both real O5 candidate IDs before archive parsing. The historical description below remains the contract for `ingest_jsonl_lines`.

## Input and custody boundary

`ingest_jsonl_lines(items, source_record=...)` receives individual **exact byte snapshots**. A caller supplies each `JsonlRecord.raw_bytes` and a `RecordContext` with `candidate_id`, preassigned `evidence_id`, `incident_id`, `tenant_id`, opaque `raw_message_ref`, expected lowercase SHA-256 of those exact bytes, and `acquisition_method`. If the persisted snapshot includes a JSONL newline, the supplied bytes and digest include that newline. The parser verifies the digest before decoding; it does not generate IDs, choose a raw-store key, write a snapshot, or decide which bytes W2-03 should persist.

The caller also supplies a validated W2-01 `SourceRecord`. The parser requires its role to be an A candidate, its lifecycle to be `acquired_verified`, its permission state to be `cleared`, and its candidate ID and acquisition method to match the context. This offline adapter additionally accepts only clearly synthetic `SYN-` candidates under a `homelab://synthetic` or `.invalid` source URI. It rejects B, metadata-reserved and real-style sources **before parsing their bytes**. A Python lifecycle value or synthetic-looking URI is a structural guard, not authenticated access authority: a future real-data adapter must obtain a trusted private registry, verify the source artifact and rights evidence, and enforce filesystem ACLs outside this module. This parser does **not** prove that a supplied record belongs to the source artifact; W2-03 must bind exact record snapshots to its persistent store and source lineage. No real registry or acquisition approval currently exists.

## Supported synthetic JSONL shape

The parser accepts one UTF-8 JSON object per supplied snapshot with exactly these top-level fields:

| Field | Synthetic profile rule |
| --- | --- |
| `provider`, `channel` | Nonblank strings; exact accepted pairs are `Microsoft-Windows-Security-Auditing` / `Security` and `Microsoft-Windows-Sysmon` / `Microsoft-Windows-Sysmon/Operational`. |
| `event_id` | Positive JSON integer; booleans and numeric strings are not coerced. Event semantics are not inferred from the number. |
| `time_created` | ISO 8601 string with an explicit UTC offset; normalized to UTC. Naive, impossible or non-string times are rejected. |
| `computer` | Nonblank source string. |
| `event_record_id` | Positive JSON integer or nonblank source string, preserved in its original type. |
| `event_data` | JSON object; source keys and values, including explicit `null`, are preserved. No missing attribute is filled in. |

Missing required fields, unsupported top-level fields, unknown provider/channel pairs, malformed JSON, duplicate keys, nonfinite values, invalid UTF-8, bad timestamps, digest mismatches and W1 schema failures are quarantined with explicit stable reason codes. This narrow shape is a **synthetic JSON export profile**, not a claim that real EVTX, Splunk exports, OTRF archives or every Sysmon event use it. A real source adapter and field mapping require review after W2-01 authorization and artifact inspection.

For an accepted line, the parser creates the approved [EvidenceProvenance](../../src/egis_soc/schemas.py) and [EvidenceEvent](../../src/egis_soc/schemas.py) without changing those classes. Provenance `source` is the observed channel; `timestamp_utc` is the converted source time; `raw_message` is the exact decoded input; `raw_message_ref`, `sha256` and `acquisition_method` come from the caller after verification. `normalized_fields` preserves observed provider, channel, event ID, computer, record ID and the full `event_data` object. Unknown nested values remain `null`. The W1 model enforces strict JSON and deep immutability.

## Batch outcomes and downstream boundary

`IngestionBatch` contains `AcceptedRecord(input_index, event)` and `QuarantinedRecord(input_index, candidate_id, evidence_id, reason_code, field)` entries. Every input index has exactly one outcome. Quarantine entries contain no raw content or private path; they remain linked to the caller's input order and supplied identity for a restricted audit. A duplicate **accepted** evidence ID in one batch is quarantined rather than silently replacing an earlier event. Repeating the same fixed inputs produces the same output objects and ordering; the parser does not consult the clock or generate randomness.

This module does not create an [IncidentBundle](../../src/egis_soc/schemas.py), authorize retrieval, assign splits, store raw bytes, assign stable evidence IDs, resolve source-event lineage or produce gold annotations. W2-03 must implement persistent snapshot references and stable IDs; W2-04 must validate incident/tenant scope; W2-09 must review lineage and split isolation. Keep B/O1 and sealed material outside the development process regardless of this in-process check.

## Verification

Run the focused synthetic suite with `PYTHONPATH=src` and `PYTHONDONTWRITEBYTECODE=1`:

```powershell
$env:PYTHONPATH = 'src'
$env:PYTHONDONTWRITEBYTECODE = '1'
& '.\.venv\Scripts\python.exe' -m unittest discover -s tests -p test_ingestion.py -v
```

The tests construct temporary synthetic W2-01 source records, exact input bytes and caller-supplied digests. They cover Windows Security and Sysmon records, UTC conversion, explicit unknown nested data, malformed/missing fields, quarantine, deterministic batch results, source restrictions and W1 schema round trips. Test fixtures do not imply actual acquisition, licensed use or OOD qualification.
