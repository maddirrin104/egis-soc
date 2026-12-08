# W2-02 canonical normalization handoff — synthetic formats only

**Status:** technical synthetic extension. W2-02 remains `IN_PROGRESS` until
an authorized real source, reviewed format, operational provenance/ID custody
and an accepted real-data path are verified. No restricted O5 archive, B source,
sealed evaluation record, real incident or gold annotation was opened or made.

## Exact supported profiles

| Input | W1 `EvidenceEvent`? | Boundary |
| --- | --- | --- |
| Strict Windows Security/Sysmon JSONL | Yes | The existing [parser](../../src/egis_soc/ingestion.py) still requires `provider`, `channel`, `event_id`, `time_created`, `computer`, `event_record_id`, `event_data`. Parser revision is now `synthetic-windows-jsonl-v2` because the observable common projection was added. Old v1 snapshot bindings fail closed under W2-03 parser-revision verification and need a reviewed migration/re-ingestion if they exist. No real v1 pilot is known. |
| Synthetic Splunk-export JSONL v1 | Yes | One top-level `result` object with `_raw` containing the **same supported Windows JSON profile**, `_time`, `host`, `source`, and `sourcetype=XmlWinEventLog`. Host, source, UTC time and optional `EventCode` must agree with `_raw`. Other result fields are preserved as `splunk_fields`; XML `_raw`, other sourcetypes and broader Splunk exports are quarantined/unsupported. This profile does not use B-reserved Splunk Attack Data. |
| O5-style ZIP member, Syslog JSONL and Linux-Sysmon XML | Yes, as a handoff only | The existing [bounded staging adapter](../../src/egis_soc/o5_adapter.py) and [W2-03 binding bridge](../../src/egis_soc/o5_binding.py) must first verify the synthetic ZIP/member/record/snapshot chain. Only accepted Linux-Sysmon IDs 1/3/5/11/23 are mapped. Malformed/incomplete XML and duplicate named XML fields are quarantined without repairing raw bytes. This does not put an event in the accepted W2-03 evidence index. |
| Classic PCAP in the O5-shaped ZIP | No | Exact packet locator, timestamp precision and header-level metadata remain a `PacketHandoff` with `staged_metadata_only`. No application, attack or network-event semantics are invented from packet bytes. |

The common `normalized_fields` projection records `event_time_utc`,
`event_provider`, `event_code`, `host`, `user`, `source_ip`, `dest_ip`,
`source_port`, `dest_port`, `process_name`, `command_line`, `logon_type`, `source_format` and
`outcome=None`. It copies a field only when the supported source format
actually supplies an unambiguous value; unknowns remain `None`, while the
original `event_data`, Syslog outer fields or Splunk optional fields remain
available in their source-derived structures. No parser converts a recorded
4624, 4625 or Sysmon process event into a compromise, brute-force or malicious
execution conclusion. The approved W1-03 schema is unchanged.
Windows uses `time_created`; Splunk `_time` must equal the inner
`time_created` after UTC conversion; O5 uses the outer explicit-offset
`EventTime`. Embedded XML time fields remain in `event_data` and are not
silently substituted for the outer time.

## Authority, byte binding and handoff

The new [canonical entry point](../../src/egis_soc/canonical_ingestion.py)
first applies the synthetic-only A source gate and then verifies a separately
approved W2-01 `a_development_export` decision against the current controlled
source manifest, rights files and artifact bytes. The only positive fixtures
have `SYN-` identities and synthetic URIs. Real O5 IDs and B/O1 roles fail
before this code opens source bytes. A positive acquisition lifecycle or a
forged `intended_use` string is insufficient.

For direct JSONL, `SourceLineLocator` binds one-based line ordinal,
artifact-relative byte offset/length and SHA-256 to the registered file.
The source file is bounded, re-read and rehashed; the claimed line must match
the exact line at that ordinal. For O5, the bridge reloads the authoritative
synthetic archive and verifies ZIP SHA-256, member name/hash, uncompressed
member-relative range, parser fingerprint and exact private snapshot bytes.
No archive is extracted. A separate, controlled `ScopedSourceRecord` binds
source/manifests, exact raw locator/hash, caller-preassigned evidence ID,
incident/tenant, collection ID, reviewer reference and UTC time; its
canonical private JSON bytes and hash are rechecked. This is a technical
binding of a custodian assertion, **not** authentication of the reviewer or
proof that a security incident occurred.

`CanonicalHandoff` contains the validated W1 event plus source ID, manifest,
source-record and artifact digests, authorization decision digest, parser
revision, exact file or member locator, original timestamp, collection/scope
reference, raw bytes/hash and status. The W1 `EvidenceProvenance` contains
the exact decoded raw record, raw snapshot reference/hash, source channel,
acquisition method and UTC time. The sidecar is required because W1 models
have no ZIP-member, byte-range or authorization fields. No evidence ID is
allocated here: the caller-supplied ID remains **preassigned, not an approved
permanent namespace**. An `accepted_handoff` is not an accepted incident,
gold fact or real-source acceptance.

The existing [W2-03 Windows store](../../src/egis_soc/evidence_store.py)
can register and reverify a Windows handoff with the same exact bytes and
caller ID. Synthetic integration tests exercise source → parser → W1 event →
store register/verify. The store currently replays only the Windows parser;
Splunk and O5 event handoffs remain `pending_w2_03_binding` and O5 snapshots
stay in the staging table. The next W2-03 task needs a reviewed permanent-ID
policy and parser-specific accepted-event binding/replay with the source
artifact/member/range ancestry preserved. No alternative ID scheme or hidden
store promotion was added.

## Quarantine and acceptance limits

The narrow parsers quarantine missing/malformed JSON/XML, duplicate JSON or
Sysmon fields, bad or ambiguous timestamps, unsupported profiles, source
metadata disagreement and W1 schema errors. Authorization, source artifact,
locator and incident/tenant scope failures deny the operation before an event
is returned. Raw source files remain unchanged. Tests use generated temporary
files only; host ACLs, authentic reviewers, rights, source truth, real O5
format fitness, incident boundary and W2-03 ID custody remain external gates.
See the current [handoff](../context/HANDOFF.md) for exact observed test runs.
