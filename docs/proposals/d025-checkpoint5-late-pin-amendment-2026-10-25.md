# PROPOSED D-025-A1 — checkpoint 5 prospective late-pin recovery

**Status: PROPOSED FOR OWNER REVIEW. NOT APPROVED.** This is a narrow operational
amendment to the owner-run receipt-head procedure in the [D-025 phased action
plan](../datasets/w2-preingestion-owner-action-plan-2026-10-24.md). It does not
change the research protocol, D-023 retention date, original Security log,
existing receipt/head files, or source authorization. Do not execute a late
pin or advance D-022 on the basis of this draft alone.

## Finding and reason for an exception

The owner reports checkpoint 4 was independently preserved with head SHA-256
`0c2c62e45665f6d1961cb33eea181ada58f28f84448c03742b07f5c39eeb8c2c`
and last RecordId 219703. Checkpoint 5 reports head SHA-256
`1f8a7b40f6ba8afb2853a339710102e728b6e051406a0cef1397f8c59117b986`,
`PreviousHeadHash` equal to checkpoint 4, batch range 219704–223465, and a
passing internal `Assert-Store`. **The checkpoint 5 hash was not preserved in
an independent owner-held location at Capture time.** The repository does not
contain the exact owner-held receipt/head paths or a live Security-log replay
of that interval. Internal checks demonstrate structural consistency of the
present files; they cannot retroactively create a contemporaneous independent
anchor or prove the batch was never altered before a late pin.

The approved procedure says to preserve each printed new head independently
before using it as the expected head for the next Capture/Verify. No approved
late-pin recovery path was found. Merely copying the current head out of the
receipt directory and calling `Verify` with it would be self-comparison. A
**prospective** independent anchor can be proposed, but accepting it as an
exception to the D-025 gate needs a separate, versioned owner decision.

## Exact proposed owner decision text

> I approve D-025-A1 solely for prospective recovery of the existing checkpoint
> 5 head `1f8a7b40f6ba8afb2853a339710102e728b6e051406a0cef1397f8c59117b986`.
> I confirm that this head was **not independently preserved at Capture time**.
> I have checked my independently retained checkpoint 4 head against its exact
> file, the unchanged checkpoint 5 head/batch chain and RecordId range, and the
> current owner-only receipt custody. I will record the actual UTC approval and
> pin times, preserve the existing bytes without deletion or replacement, and
> create two new no-overwrite copies of a *late-pin declaration* outside the
> receipt/head directories, one in protected owner-local custody and one on a
> separate owner-controlled offline non-cloud medium. The declaration will
> identify checkpoint 4 and 5 hashes, range 219704–223465, the missing
> capture-time pin, any live-log replay result and unresolved limitations.
> This decision authenticates a new owner-held anchor **from its recorded pin
> time onward only**. It makes no claim of historical independent pinning,
> complete pre-genesis capture, independent third-party attestation, or a
> guaranteed future capture interval. I will not use checkpoint 5 to clear
> D-022 custody or Environment A until the separate retention, effective
> denial/4656, source-rights and boundary gates are reviewed and recorded.

The owner should add their own real name/identity and UTC decision record in
private custody. A name and SHA-256 are not authentication by themselves.
If the owner intends to **waive** the missing capture-time protection as
equivalent to normal D-025 compliance, that is a broader policy change and is
**not** authorized by this proposal. It requires a separately stated
amendment and risk acceptance; no retroactive PASS is available.

## Proposed recovery procedure — no command executed by Codex

1. Obtain the exact owner-held receipt and matching head directories; verify
   their expected owner-only ACLs, no reparse points, and current independent
   checkpoint 4 head. Record the original checkpoint 5 Capture time if known.
2. With read-only operations, recompute the exact checkpoint 4 and 5 head-file
   SHA-256 values, checkpoint 5 batch-file SHA-256, previous-head link,
   sequence and 219704–223465 bounds. Run the existing collector's `Verify`
   using the **claimed** checkpoint 5 digest. Label this an *internal chain
   check*, not independent checkpoint 5 verification.
3. If the live Security log still retains every RecordId 219704–223465,
   independently compare the ordered interval and allowlisted 4656/4663 row
   metadata with batch 5. A missing/wrapped range, log clear or row mismatch
   remains **NOT VERIFIED**; do not alter either record to make it pass.
4. After the owner explicitly approves this exception, create a new dated
   late-pin declaration by exclusive create in two separate approved locations
   outside the collector directories. Both must preserve identical declaration
   bytes, the actual pin UTC and the explicit `capture_time_pin=false` flag.
   Record the declaration's SHA-256 separately. Do not overwrite or regenerate
   checkpoint 4, checkpoint 5 or the batch.
5. With the prospectively preserved head 5, rerun `Verify`. Before any later
   `Capture`, compare the Security-log oldest RecordId to the previous receipt
   last ID and demonstrate a measured capture interval. Do not `Initialize`,
   roll back or skip a gap. If the owner cannot verify the Security interval,
   the historical batch and sustained-retention gate remain qualified or
   blocked even after late pinning.

The [focused D-022 decision package](../datasets/w2-d022-checkpoint5-decision-2026-10-25.md)
contains guarded read-only chain commands and the owner decision sequence.
