# W2 ranked real-pilot source screen — 2026-10-25

**Acceptance counts:** independently verified original runs **0**; reviewed
incident boundaries **0**; QA-accepted real pilots **0/10**. The rows below are
**15 metadata screening units**, not 15 incidents or independent lineage
clusters. `CANDIDATE` means worth metadata/source-rights review; `BLOCKED`
means a known role, timing or format issue makes it a later reserve. No row is
`VERIFIED` as an original incident. No Environment A source-specific grant was
found in the current [decision log](../context/DECISION_LOG.md) or
[source register](w2-01-source-register.md).

All OTRF paths below refer to pinned repository revision
`d9d40ef123d2c87d5d3df28c96bcab4f0faccc87`, **not** the mutable `/master/`
links embedded in upstream YAML. A path listed by metadata is not a locally
acquired artifact, verified byte hash, original run or permission to download.
The upstream repository MIT/GPL-3.0 discrepancy and unknown artifact/third-
party rights apply to every new OTRF artifact until separately reviewed.
Original operator/run ID, incident boundary, alert/tenant, B overlap and
human-annotation sufficiency are **UNKNOWN** for all rows unless a narrower
observation is explicitly stated.

| Rank | Screen / exact pinned metadata | Exact artifact path(s) proposed for review | Run and boundary | Rights; acquisition; A status | Format/parser; owner action | State |
| --- | --- | --- | --- | --- | --- | --- |
| 1 | [O5 JNDI](https://github.com/OTRF/Security-Datasets/blob/d9d40ef123d2c87d5d3df28c96bcab4f0faccc87/datasets/compound/_metadata/Log4Shell.yaml) | `datasets/compound/Log4Shell/syslog_sysmon_log4shell_cve2021_44228_jndi_reference.zip`; `datasets/compound/Log4Shell/pcap_log4shell_cve2021_44228_jndi_reference.zip` | Run UNKNOWN; one suspected related 13-second window, no reviewed incident | D-017/D-018 private-only; two exact ZIPs acquired/verified; **no A** | ZIP JSONL Syslog/XML diagnostic 76 parsed/17 quarantined; PCAP metadata only. Owner reviews source/run/boundary, A rights and B overlap before source-specific D-020 A decision. | CANDIDATE, A BLOCKED |
| 2 | [LSASS 01 / O2](https://github.com/OTRF/Security-Datasets/blob/d9d40ef123d2c87d5d3df28c96bcab4f0faccc87/datasets/compound/_metadata/LSASS_campaign_01.yaml) | `datasets/compound/LSASS_campaign_01/metasploit_logonpasswords_lsass_memory_dump.zip` (Host); `datasets/compound/LSASS_campaign_01/metasploit_logonpasswords_lsass_memory_dump_zeek_logs.zip` (Zeek) | Run/boundary UNKNOWN; compare LSASS 02–07 | D-022 exact private acquisition approved; **not acquired/registered; no A**. PCAPNG excluded. | ZIP inner formats UNKNOWN. Owner closes D-025 custody, approves revised Host-first intake, then privately inspects Host before Zeek. | CANDIDATE, intake BLOCKED |
| 3 | [LSASS 02 / O3](https://github.com/OTRF/Security-Datasets/blob/d9d40ef123d2c87d5d3df28c96bcab4f0faccc87/datasets/compound/_metadata/LSASS_campaign_02.yaml) | `datasets/compound/LSASS_campaign_02/metasploit_procdump_lsass_memory_dump.zip` (Host); `.../metasploit_procdump_lsass_memory_dump_zeek_logs.zip` (Zeek, same directory) | UNKNOWN; compare source events/run/template with 01 | Catalog only; separate exact-artifact private rights/acquisition and A decisions needed | ZIP inner formats UNKNOWN; reuse parser only after format match and new owner decision. | CANDIDATE |
| 4 | [LSASS 03 / O4](https://github.com/OTRF/Security-Datasets/blob/d9d40ef123d2c87d5d3df28c96bcab4f0faccc87/datasets/compound/_metadata/LSASS_campaign_03.yaml) | `datasets/compound/LSASS_campaign_03/metasploit_comsvcs_lsass_memory_dump.zip` (Host); `.../metasploit_comsvcs_lsass_memory_dump_zeek_logs.zip` (Zeek) | UNKNOWN; compare 01/02; dump, transfer and exfiltration claims separate | Catalog only; separate private rights/acquisition and A decisions | ZIP inner formats UNKNOWN; owner reviews actual outcome/boundary and parser profile. | CANDIDATE |
| 5 | [LSASS 04](https://github.com/OTRF/Security-Datasets/blob/d9d40ef123d2c87d5d3df28c96bcab4f0faccc87/datasets/compound/_metadata/LSASS_campaign_04.yaml) | `datasets/compound/LSASS_campaign_04/metasploit_out-minidump_lsass_memory_dump.zip` (Host); `.../metasploit_out-minidump_lsass_memory_dump_zeek_logs.zip` (Zeek) | UNKNOWN; family/run overlap check | Catalog only; separate private rights/acquisition and A decisions | ZIP inner formats UNKNOWN; owner proves distinct run and viable boundary. | CANDIDATE |
| 6 | [LSASS 05](https://github.com/OTRF/Security-Datasets/blob/d9d40ef123d2c87d5d3df28c96bcab4f0faccc87/datasets/compound/_metadata/LSASS_campaign_05.yaml) | `datasets/compound/LSASS_campaign_05/metasploit_sharpdump_lsass_memory_dump.zip` (Host); `.../metasploit_sharpdump_lsass_memory_dump_zeek_logs.zip` (Zeek) | UNKNOWN; family/run overlap check | Catalog only; separate private rights/acquisition and A decisions | ZIP inner formats UNKNOWN; owner proves distinct run and facts. | CANDIDATE |
| 7 | [LSASS 06](https://github.com/OTRF/Security-Datasets/blob/d9d40ef123d2c87d5d3df28c96bcab4f0faccc87/datasets/compound/_metadata/LSASS_campaign_06.yaml) | `datasets/compound/LSASS_campaign_06/metasploit_outflank-dumpert_lsass_memory_dump.zip` (Host); `.../metasploit_outflank-dumpert_lsass_memory_dump_zeek_logs.zip` (Zeek) | UNKNOWN; family/run overlap check | Catalog only; separate private rights/acquisition and A decisions | ZIP inner formats UNKNOWN; owner proves distinct run and facts. | CANDIDATE |
| 8 | [LSASS 07](https://github.com/OTRF/Security-Datasets/blob/d9d40ef123d2c87d5d3df28c96bcab4f0faccc87/datasets/compound/_metadata/LSASS_campaign_07.yaml) | `datasets/compound/LSASS_campaign_07/metasploit_nanodump_lsass_memory_dump.zip` (Host); `.../metasploit_nanodump_lsass_memory_dump_zeek_logs.zip` (Zeek) | UNKNOWN; family/run overlap check | Catalog only; separate private rights/acquisition and A decisions | ZIP inner formats UNKNOWN; owner proves distinct run and facts. | CANDIDATE |
| 9 | [PurpleSharp AD1](https://github.com/OTRF/Security-Datasets/blob/d9d40ef123d2c87d5d3df28c96bcab4f0faccc87/datasets/atomic/_metadata/SDWIN-201022042947.yaml) | `datasets/atomic/windows/lateral_movement/host/purplesharp_ad_playbook_I.zip`; `datasets/atomic/windows/lateral_movement/network/purplesharp_ad_playbook_I.zip` | UNKNOWN; one playbook may be one run; Shire overlap | Catalog only; separate private rights/acquisition and A decisions | Host/network ZIP inner formats UNKNOWN; owner compares Shire source collection with Empire/Covenant, reviews one bounded incident. | CANDIDATE |
| 10 | [Remote Task](https://github.com/OTRF/Security-Datasets/blob/d9d40ef123d2c87d5d3df28c96bcab4f0faccc87/datasets/atomic/_metadata/SDWIN-201219070027.yaml) | `datasets/atomic/windows/lateral_movement/host/schtask_create.zip`; `datasets/atomic/windows/lateral_movement/network/schtask_create.zip` | UNKNOWN; short action may lack sufficient facts | Catalog only; separate private rights/acquisition and A decisions | Host/network ZIP inner formats UNKNOWN; owner checks alert, execution outcome and annotation sufficiency. | CANDIDATE |
| 11 | [Empire DCSync](https://github.com/OTRF/Security-Datasets/blob/d9d40ef123d2c87d5d3df28c96bcab4f0faccc87/datasets/atomic/_metadata/SDWIN-190301174830.yaml) | `datasets/atomic/windows/credential_access/host/empire_dcsync_dcerpc_drsuapi_DsGetNCChanges.zip`; `datasets/atomic/windows/credential_access/network/empire_dcsync_dcerpc_drsuapi_DsGetNCChanges.zip` | UNKNOWN; possible shared Shire ancestry | Catalog only; separate private rights/acquisition and A decisions | Host/network ZIP inner formats UNKNOWN; owner reviews lineage and avoids inferring exfiltration from title. | CANDIDATE |
| 12 | [Covenant WMI](https://github.com/OTRF/Security-Datasets/blob/d9d40ef123d2c87d5d3df28c96bcab4f0faccc87/datasets/atomic/_metadata/SDWIN-200806035621.yaml) | `datasets/atomic/windows/lateral_movement/host/covenant_sharpwmi_create_dcerpc_wmi.zip`; `datasets/atomic/windows/lateral_movement/network/covenant_sharpwmi_create_dcerpc_wmi.zip` | UNKNOWN; possible shared Shire ancestry and thin incident | Catalog only; separate private rights/acquisition and A decisions | Host/network ZIP inner formats UNKNOWN; owner checks original run, alert and fact coverage. | CANDIDATE |
| 13 | [APT29 Day 1](https://github.com/OTRF/Security-Datasets/blob/d9d40ef123d2c87d5d3df28c96bcab4f0faccc87/datasets/compound/apt29/day1/README.md) | `datasets/compound/apt29/day1/apt29_evals_day1_manual.zip`; `.../pcaps/SCRANTON.zip`; `.../pcaps/NASHUA.zip` | UNKNOWN; Day 1 time conflict and Day 2 lineage | Catalog only; separate private rights/acquisition and A decisions | Large host/network archives; parser and episode boundary unverified. Resolve published timing before source selection. | BLOCKED — time/lineage |
| 14 | [APT3 Caldera](https://github.com/OTRF/Security-Datasets/blob/d9d40ef123d2c87d5d3df28c96bcab4f0faccc87/datasets/compound/windows/apt3/README.md) | `datasets/compound/windows/apt3/caldera_attack_evals_round1_day1_2019-10-20201108.tar.gz` | UNKNOWN; Caldera/Empire ancestry | Catalog only; separate private rights/acquisition and A decisions | TAR.GZ format outside current approved real ZIP/JSONL path; inspect metadata and decide parser only after rights. | BLOCKED — format/lineage |
| 15 | [AWS S3](https://github.com/OTRF/Security-Datasets/blob/d9d40ef123d2c87d5d3df28c96bcab4f0faccc87/datasets/atomic/_metadata/SDAWS-200914011940.yaml) | `datasets/atomic/aws/collection/ec2_proxy_s3_exfiltration.zip` | UNKNOWN; B/cloud overlap role unresolved | Catalog only; no acquisition or A decision | Cloud format/parser absent. Keep out of A until O1/B independence and source role are reviewed. | BLOCKED — B role/parser |

The `.../` shorthand repeats the full directory at the beginning of the same
row; it is **not** a ready-to-download URL. Before any owner acquisition,
reconstruct and review the exact pinned path, Git blob/size, license evidence,
private custody and candidate-specific decision. For all unacquired rows,
the ZIP's true inner format and local SHA-256 are unknown. A catalog UUID or
YAML simulation transcript is a lineage hint, never a verified run ID.

## Shortest defensible path toward 1/10 and 10/10

1. **First real pilot candidate: O5, conditionally.** Its two exact private
   artifacts already have recorded byte hashes and a bounded format diagnostic,
   so no new acquisition is needed. The owner must close applicable custody
   gates, review artifact-specific A rights and source/run/tenant/alert/window
   plus B overlap, and issue one source-specific D-020 train/validation-only A
   decision with current trusted heads. The 13-second window may still fail
   incident or fact sufficiency; do not allocate real IDs until review passes.
2. **Second acquisition track: LSASS 01.** After separate owner approval of
   the revised Host-first intake and custody gates, privately acquire exactly
   the D-022 Host then Zeek ZIPs, verify new local hashes, protected fresh
   checkpoint/receipt and member formats. D-022 is not A authorization.
3. **Cohort screen before buying/acquiring more bytes:** compare LSASS 02–07
   pinned metadata for independent original runs and source-event/template
   overlap; screen PurpleSharp/Remote Task for different collection families.
   Seek exact-artifact private rights approvals one candidate at a time, then
   actual A decisions only after acquired bytes and boundary review. Even if
   O5 and all seven LSASS screens later prove distinct, that is at most eight
   *screen groups* and at least two additional independent groups are needed
   for ten pilots; overlap or rejection can increase the shortfall.
4. **Per accepted pilot:** original artifact/right/custody registration →
   source-specific A decision → exact-byte parser/replay and D-021 evidence
   identity → human-reviewed tenant/alert/incident/window/evidence membership
   → W1 `IncidentBundle` and timeline QA → owner-reviewed source-derived fact
   candidates and at least five justified fixed-evidence S/C/I diagnostic
   pairs → W2-09 lineage isolation and W2-10 pilot manifest/QA. Only the final
   human- and QA-accepted unique incident increments M1. Solo development
   review is not independent confirmatory gold annotation.

## Minimum source-specific A decision for O5 — draft, not approval

The current A-use result is **NO**. D-017/D-018 authorize private acquisition
and restricted review of `O5-JNDI-SYSMON` and `O5-JNDI-PCAP`, not A ingestion.
The [D-020 solo path](../context/DECISION_LOG.md) requires a separate private,
versioned opt-in decision. The **minimum first decision** binds
`O5-JNDI-SYSMON` and its local SHA-256 from the
[source register](w2-01-source-register.md), current source-manifest head,
`a_development_pilot` purpose, train/validation partition, owner identity,
artifact-specific A rights/privacy, protected custody and access-log evidence,
an independently reviewed original run/collection and O5 Sysmon–PCAP
relationship, tenant/alert/UTC incident window and complete evidence
membership, B/source-overlap disposition, approved real-ID policy version and
current independently retained decision/audit heads. The separately acquired
`O5-JNDI-PCAP` may inform only its already approved restricted private review;
it needs its **own** artifact-specific A decision if packet metadata is later
admitted to A. Each `SoloDevelopmentDecision` binds one artifact. The owner
must retain actual
approval evidence and limitations in private custody. Missing run/boundary
or rights fields stay `UNKNOWN`; this draft grants nothing.

No real O5 ingestion, evidence ID, bundle, fact candidate or pair was made.
