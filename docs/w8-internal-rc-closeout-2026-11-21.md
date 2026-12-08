# EGIS-SOC offline synthetic Internal RC closeout — 2026-11-21

**Status:** `ENGINEERING_MVP = COMPLETE` for the offline synthetic scope; `INTERNAL_RC = READY` for local development, testing, demonstration and archival; `PUBLIC_RELEASE = BLOCKED`; `RESEARCH_COMPLETE = NO`. The project owner explicitly chose **internal release candidate, local only** and granted no public redistribution license or publication authority.

## Built candidate and provenance

- [Internal RC](../../egis-w8-internal-rc1/) contains **74 exact files**: 73 content files plus [sealed manifest](../../egis-w8-internal-rc1/INTERNAL_RC_MANIFEST.json). Manifest SHA-256 `fd09f706e6c2223d83dd9b3defeed0525fb8f28358c4f27218a05bd61f11e5ae`, `--check` PASS after moving to the final path.
- Origin [67-file allowlist](w8-offline-release-allowlist-v1.json) and clean-input manifest SHA-256 `745a04f123aaae144de17c4f5312bb11fff450a7024f2c9bdc234b722220c576` were verified before build. The [builder](../scripts/w8_internal_rc.py) copied each named file, excluded the historical W8 v14 archive from the final RC, replaced only its README with a [self-contained internal version](../../egis-w8-internal-rc1/README.md), added the [rights notice](../../egis-w8-internal-rc1/INTERNAL_USE_NOTICE.md) and generated a new create-only RC-bound [demo archive](../../egis-w8-internal-rc1/experiments/w8_02_synthetic_demo_internal_rc1/) with manifest SHA-256 `c0ef1af4e2819518ec5ae4673aa6d5dc206e53b03c1ef3c7c6e4a374f8ff0238`. The original repository README and v14 archive were not changed.
- A first staging attempt stopped before archive creation because its `experiments/` parent was absent. The packaging helper was narrowly fixed, and a new staging directory succeeded. The failed staging directory is outside the RC and was not promoted; no accepted source/archive was overwritten.

## Ten original README links resolved by scope

The 67-file clean snapshot had ten missing local references in the original README. **None is required to execute the default offline demo.** The internal README replaces those links with self-contained scope, quick-start and limitation text; it has seven local links, all present in the final RC.

| Missing original target | Classification | Internal RC action |
| --- | --- | --- |
| `docs/annotation-guidelines.md` | Controlled research methodology | Excluded; research gate stated in README |
| `docs/model-cards/w8-02-actual-adapters.md` | Optional actual-model documentation | Excluded; RC has no actual-model adapter run |
| `docs/research-protocol.md` | Controlled research methodology | Excluded; no confirmatory claim |
| `docs/w8-01-paper-skeleton-2026-11-15.md` | Optional research draft | Excluded |
| `docs/w8-01-public-safe-checklist.md` | Development/release review document | Excluded; internal rights notice included instead |
| `docs/w8-02d-citation-aware-engineering-2026-11-19.md` | Development diagnostic with restricted context references | Excluded |
| `experiments/w8_engineering_package_v3/` | Optional exploratory development artifact | Excluded; remains verified in development workspace |
| `experiments/w8_natural_actual_v1/` | Optional actual-model diagnostic output | Excluded; zero-final limitation disclosed |
| `experiments/w8_natural_train_v1/` | Optional injected synthetic train artifact | Excluded |
| `tests/fixtures/w8_natural_train_v1.json` | Optional development fixture | Excluded; default W8 fixtures retained |

There were no external links among these ten missing local references. No private document or placeholder was copied merely to close a link.

## Final validation on exact RC bytes

| Gate | Result |
| --- | --- |
| File set and SHA-256 | **PASS**, 74/74 exact files, no symlinks or extras; sealed manifest check exit 0 at final path |
| Dependencies | Separate Python 3.14.7 venv outside RC; `pydantic==2.14.1` from `requirements-w8-offline.txt`; no vendored wheels or model cache |
| Saved demo archive | **PASS**, create-only RC archive `--check` exit 0 after final move, source/fixture hashes bound to release README |
| Clean-room smoke | **15/15 PASS**, exit 0: W8 demo 6, local review mechanics 6, fake Splunk transport 3 |
| Independent offline replay | New create/check PASS outside RC; positive/negative stable report hashes and all source hashes match RC archive. Raw negative hash differs only in measured repair latency. |
| Demo behavior | Positive: 1 draft, 1 cited final Supported claim. Negative: contradiction removed, unsupported claim abstained, one omitted source fact added only after fresh Supported verification. All final citations resolve to same-incident evidence; `NOT_GOLD`. |
| README and static security scan | 7 local links, **0 missing**. No machine-absolute path, auth URL query, email, `.git`, `.env`, `data/`, `private/`, actual-model archive, W2 private data/rights/attestations or live credential in RC. Literal test credentials are synthetic fixtures only. |

Reproduce from the [internal README](../../egis-w8-internal-rc1/README.md) with a venv outside the RC folder. From the RC root after setting `PYTHONPATH=src;scripts`, run `scripts/w8_internal_rc.py --check --output .`, `scripts/w8_offline_demo.py --output experiments/w8_02_synthetic_demo_internal_rc1 --check`, and `python -m unittest discover -s tests -p 'test_w8_*.py' -q` with that venv's interpreter. The [acceptance report inside the RC](../../egis-w8-internal-rc1/INTERNAL_RC_ACCEPTANCE.md) records the same boundaries.

The repository-wide offline regression remains the latest **564/564 PASS** from the preceding engineering checkpoint; it was not rerun because this closeout changed only packaging, README copy and documentation. The [packaging helper](../scripts/w8_release_preflight.py) tamper test **1/1 PASS**; no ML source, verifier grammar/threshold, fixed population, W2 acceptance or research protocol changed.

## Explicit limits

- **Internal use only.** The owner did not grant a source/dashboard public license. Python dependencies are installed separately; local distribution metadata reported MIT for Pydantic, pydantic-core, annotated-types and typing-inspection, and PSF-2.0 for typing-extensions. This is not a license for EGIS-SOC assets. No commit, push, GitHub release, deployment or external distribution was made.
- The exact import closure includes W2 development **code** and a dormant public GitHub fetch endpoint; no private W2 source evidence, rights receipt or owner annotation was copied, and no offline test invoked that endpoint. `.git` history is excluded. Public release still needs a separate rights/license decision, source-scope audit and owner approval.
- Actual-model quality remains PARTIAL: the separately saved actual Qwen/NLI natural diagnostic generated one cited claim, V2 Supported, V0/V3 Insufficient, S2 abstain and zero final claims. Those outputs are not in this RC. W2 accepted development pilots remain `AI_ASSISTED_SOLO_DEVELOPMENT / NOT_GOLD`; original M1 0/10, M2 NOT MET. Independent gold, method/calibration lock, independent OOD Environment B and authorized held-out RQ1–RQ3 remain blocked.
