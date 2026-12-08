# W2-03 synthetic O5 source-to-snapshot binding

The separate [synthetic accepted-event index](w2-03-evidence-store.md#synthetic-accepted-event-binding-and-replay)
can now consume a W2-02 O5-style Syslog/XML canonical handoff after this
bridge's exact ZIP/member/record/snapshot replay and a synthetic W2-01 A-use
decision. It does not promote PCAP packets, issue real evidence IDs or release
the actual D-017 O5 artifacts. The permanent namespace remains a
[proposal](w2-03-identity-policy-proposal.md) for owner review.

**Status:** internal synthetic bridge, not W1 evidence registration or a real O5 development release. [D-018](../context/DECISION_LOG.md) remains PROPOSED, and the [source registry](../../src/egis_soc/source_registry.py) still exports no Environment A development artifact. No real O5 ZIP, Environment B material, incident, gold record, split or model result was processed by this bridge.

## Interface and authority

[`SyntheticO5BindingBridge`](../../src/egis_soc/o5_binding.py) is constructed with the existing [`SyntheticEvidenceStore`](../../src/egis_soc/evidence_store.py). Its `bind(batch, record_index, binding_key=..., source_private_root=..., source_raw_root=...)` and `verify(binding_key, source_private_root=..., source_raw_root=...)` methods use a **temporary internal staging key**. The key is not a W1 `EvidenceEvent.evidence_id`, incident ID or permission grant. The bridge uses the store's existing exclusive, synchronized snapshot writer and the same private SQLite connection, but writes to separate `o5_stage_bindings` and `o5_stage_attempts` tables. Existing W2-03 `register`/`verify` and Windows W2-02 behavior are unchanged.

The caller's staged identity and permission flags are **not** accepted as authority. Each bind and verify discovers the unique current digest-named source manifest head in the specified private root, loads and validates its complete predecessor chain, rejects an orphan/fork or changed head, looks up the candidate, applies the existing synthetic A source gate, and runs the registry's rights-evidence and artifact verification. It then reads the registered ZIP under the declared synthetic raw root, rechecks exact length/SHA-256, and replays [`stage_o5_archive`](../../src/egis_soc/o5_adapter.py) on those authoritative bytes. The supplied staging batch must equal the replayed batch. This is a structural synthetic check, not authentication of a human reviewer, legal rights, source truth or filesystem custody.

## Exact parent and snapshot chain

| Link | Bound values and verification |
| --- | --- |
| Manifest → source | Current source manifest SHA-256, candidate ID and the W2-03 canonical source-record fingerprint. A changed head, source record, rights evidence or artifact lifecycle fails closed. |
| Source → ZIP | Exact persisted ZIP byte length and SHA-256, compared with the authoritative source record and reread bytes. The ZIP hash covers its **compressed archive bytes**. |
| ZIP → member | Exact, unique expected ZIP member name, uncompressed member byte length and SHA-256; the bounded O5 adapter rejects unsafe paths/entries, duplicate members, unsupported compression and ZIP/CRC corruption. The member hash covers the complete **uncompressed member bytes**. |
| Member → record | One-based line/packet ordinal; offset and length are **uncompressed member-relative**, never compressed ZIP-file offsets. The byte slice at that offset must equal the replayed staged `raw_bytes` and its SHA-256. JSONL records include their original LF or CRLF terminator bytes when present. A PCAP record starts at its 16-byte per-packet header; its bound bytes are **that header plus the captured packet bytes**, excluding the 24-byte global header. The first packet therefore starts at member offset 24. |
| Record → private snapshot | The W2-03 writer creates or verifies a deterministic internal raw reference under the synthetic store root. The bridge reopens the file and checks exact byte equality, length and SHA-256 against the reconstructed member slice. The private table binds archive/member/range, source fingerprint, parser revision, parser-result fingerprint and any quarantine reason to that snapshot. Verification replays the parser and compares these fields before returning bytes. |

The `BoundSnapshot` return is an **internal staging view**. `accepted_for_staging=True` means only that the synthetic parser accepted the record shape; it does not make the record an accepted fact, valid model evidence, an incident member or an independently annotated critical fact. A parser-quarantined record can still have a verified exact-byte snapshot, but its reason remains attached and `accepted_for_staging=False`.

## Rejections, quarantine and limits

The bridge rejects changed manifest/source/artifact bytes, changed member contents, a missing or altered snapshot, incorrect record offsets/lengths/hashes, changed parser results, reused staging keys, and duplicate locator references. Binding failures are recorded as reason-only rows in the private attempts table; no caller bytes are promoted to accepted evidence. Parser-level quarantine, including malformed JSONL, bare-ampersand or incomplete XML, invalid timestamp and unsupported/truncated PCAP records, is stored in the binding row with its exact raw snapshot and reason. No XML is silently repaired. A missing or corrupted snapshot on later verification raises an integrity error and appends a reason-only audit attempt.

The bridge is **synthetic only**: acquired `SYN-` A fixture records with synthetic URIs can pass the structural source gate. B-reserved, O1 metadata-reserved, unacquired and existing `O5-JNDI-*` IDs fail before the registered ZIP is read. A forged synthetic-looking registry or filesystem root is not authenticated by Python alone; tests use isolated temporary roots, and real source authorization would require the owner-approved access procedure, OS controls and an independent lineage decision. The 16 MiB ZIP and other member/record/packet limits are inherited from the [O5 staging adapter](w2-02-o5-synthetic-adapter.md).

## Remaining W1/W2 boundary

The approved W1 schema has no ZIP member/range fields and no approved permanent evidence-ID generator or final tenant/incident identity for O5. The bridge therefore does **not** call the W2-03 W1-event registration path or populate its `evidence` table. A future restricted integration needs an approved evidence-ID namespace, scoped incident/tenant assignment, source/member/range binding in an immutable private manifest, operational ACL/access logs/retention and reviewed D-018/A access. Staging-key uniqueness is local to this SQLite store; an interrupted snapshot write may leave an unbound file for custodian review, matching the existing store's failure semantics.

Focused synthetic reproduction from the project root:

```powershell
$env:PYTHONPATH = 'src'
$env:PYTHONDONTWRITEBYTECODE = '1'
& '.\.venv\Scripts\python.exe' -m unittest discover -s tests -p test_o5_binding.py -q
```

The [binding tests](../../tests/test_o5_binding.py) create only generated ZIP, JSONL, XML, PCAP, rights and manifest fixtures in temporary directories. No restricted O5 file is opened.
