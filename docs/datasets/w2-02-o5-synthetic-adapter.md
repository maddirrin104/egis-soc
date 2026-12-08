# W2-02 O5 source-specific staging adapter — synthetic fixtures only

The separate [canonical handoff](w2-02-canonical-handoff.md) can map a
synthetically authorized, W2-03-bound Syslog/XML staging record to a W1
`EvidenceEvent` sidecar; PCAP stays metadata-only. This staging adapter
itself still creates no W1 event, accepted evidence ID or real O5 access.

**Status:** offline implementation, not a real-data development authorization. [D-018](../context/DECISION_LOG.md) remains **PROPOSED**; the two acquired O5 records still have no Environment A development release. The [adapter](../../src/egis_soc/o5_adapter.py) accepts only a W2-01 acquired, permission-cleared `SYN-` A source with a synthetic URI, and verifies the supplied ZIP bytes against that synthetic source record's size and SHA-256 before parsing. The existing [W2-02 Windows parser](../../src/egis_soc/ingestion.py) and [W1-03 schemas](../../src/egis_soc/schemas.py) are unchanged. The adapter produces **internal staging records**, never `EvidenceEvent`, permanent evidence IDs, incident IDs, splits or gold.

## Interface and provenance

`stage_o5_archive(archive_bytes, registry=..., candidate_id=..., member_name=..., kind="syslog_jsonl" | "pcap") -> StagingBatch` is an in-memory function. The caller supplies exact ZIP bytes and the expected single member name. The registry's content digest supplies `manifest_sha256`; its source record supplies the artifact SHA-256/size and lifecycle assertion. This in-process check is **not** authenticated rights evidence or a real-data A release. No filesystem path is opened by the adapter.

Each `StagedRecord` retains exact `raw_bytes` and a `RawLocator` with candidate ID, manifest digest, ZIP SHA-256, member name and SHA-256, one-based JSONL line or PCAP packet ordinal, byte offset and length **inside the uncompressed member**, SHA-256 of those exact record bytes, and a deterministic provisional `zip-sha256:` locator. The locator is **not** a W1 evidence ID or an approved persistent raw-store key. The member and ZIP hashes are parent bindings; a future restricted W2-03 integration must verify them against the persisted bytes and an owner-approved manifest chain. Reconstructed staging batches reject duplicate references, inconsistent parent digests, wrong lengths and changed record hashes.

## Supported source structures

| Kind | Accepted staging metadata | Record-level quarantine examples |
| --- | --- | --- |
| `syslog_jsonl` | UTF-8 JSON object per exact line, including its original line ending; `Type=Syslog`, `SourceSystem=Linux`, explicit-offset outer `EventTime`; original time string and UTC string; top-level original field-type tags; `SyslogMessage` original XML text, one-layer escaped-XML parse view if needed; Linux-Sysmon provider/channel, validated event ID in observed set 1/3/5/11/23, original EventID/EventRecordID text and named `EventData` text values. Required event-specific names are checked without inventing absent data. The full original JSON and nested field types remain recoverable from `raw_bytes`. | `invalid_utf8`, `malformed_json`, `duplicate_json_key`, `nonfinite_json`, `invalid_json_structure`, `unsupported_outer_source`, `invalid_timestamp`, `missing_or_invalid_syslog_message`, `non_sysmon_message`, `unsafe_xml_declaration`, `incomplete_xml`, `malformed_xml_unescaped_ampersand`, `malformed_xml`, `xml_size_limit`, `xml_complexity_limit`, `invalid_sysmon_event_id`, `unsupported_sysmon_event_id`, `invalid_sysmon_system`, `missing_sysmon_fields`, `invalid_sysmon_fields`. |
| `pcap` | Classic PCAP 2.4, both byte orders and microsecond/nanosecond time precision; exact original seconds/fraction and precision plus a UTC string retaining nanoseconds; one-based packet index, record-header offset, captured/original lengths and truncation flag. Ethernet, one VLAN tag and IPv4 are parsed where present; TCP/UDP endpoint ports are recorded only when the corresponding header bytes and IP lengths support them. Other link and network protocols remain numeric/unknown; no payload or application interpretation occurs. Exact packet record header plus captured bytes remain in `raw_bytes`. | `truncated_packet_record`, `invalid_packet_timestamp`, `truncated_link_header`, `truncated_ip_header`, `malformed_ip_header`, `truncated_transport_header`, `malformed_transport_header`. |

Unsafe ZIP/member state fails the **whole call** with `O5AdapterError`, never a partial accepted batch: source-artifact mismatch, archive/member/read limits, extra or duplicate members, traversal/absolute/Windows-style paths, links or special entries, encrypted or unsupported compression, corrupt ZIP/CRC, unsupported PCAP magic/header or unsafe packet lengths. A nonzero classic-PCAP timezone correction is rejected rather than silently applied. Bounds are 16 MiB ZIP, four declared ZIP members with exactly one expected regular file, 8 MiB expanded member, 64 KiB JSONL record, 10,000 records/packets, 64 KiB XML text, 512 XML nodes, depth 20, 262,144 captured packet bytes and 4 MiB reported original packet bytes. No ZIP extraction or packet content execution occurs. Unsupported encodings do not receive a fallback decoder.

## Separate restricted structural classification of earlier O5 observations

The prior [O5 review](o5-provenance-lineage-review.md) reported 17 messages that failed a simple XML parse. A **bounded read-only diagnostic outside this development adapter** classified their structure without printing raw values: **16 complete `<Event>` strings each contain two bare ampersands in XML text; one `<Event>` string is incomplete and lacks a closing event element.** An in-memory ampersand-escape diagnostic made the 16 parseable, but it did not change source bytes or authorize repaired normalized records. These are distinct `malformed_xml_unescaped_ampersand` and `incomplete_xml` quarantine classes in the synthetic adapter. Their field contents, semantic meaning and suitability for any future repair remain unreviewed. Neither the real O5 ZIPs nor their contents were run through this adapter or copied into tests.

## Remaining integration and access gates

- The synthetic registry check cannot authenticate a real owner/reviewer decision, current private rights evidence, OS access control or an actual immutable manifest chain. `O5-JNDI-SYSMON` and `O5-JNDI-PCAP` are denied by the existing synthetic source gate; `export-a` remains empty. A later real-data invocation needs an approved D-018/lineage/privacy/access disposition and a separate trusted entry point. No flag here bypasses that guard.
- A restricted W2-03 integration must bind each parent ZIP and member hash plus line/packet byte range to an immutable snapshot/ref and approved evidence-ID namespace, verify duplicate/conflicting references across batches and custodians, and record any explicit repair as a separate derived view retaining original bytes. W2-04 must approve the already-triaged incident/tenant scope before creating a bundle.
- The staging parser does not validate upstream source truth, original run, packet checksum, sensor completeness, exploit outcome or incident boundary. It supports classic PCAP only, one expected regular ZIP member, UTF-8 JSONL and the documented Linux-Sysmon profile. Unknown/unsupported fields stay in exact raw bytes; no value is inferred from an application payload.

## Reproduction

From the project root, with the configured interpreter:

```powershell
$env:PYTHONPATH = 'src'
$env:PYTHONDONTWRITEBYTECODE = '1'
& '.\.venv\Scripts\python.exe' -m unittest discover -s tests -p test_o5_adapter.py -q
```

The [adapter tests](../../tests/test_o5_adapter.py) generate only synthetic ZIP, Syslog XML and PCAP bytes in memory or temporary directories; they do not read the restricted O5 archives or Environment B.
