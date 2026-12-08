# W5-CP scoped synthetic source checkpoint

## Scope and authority

The local branch `w5-cp-verified-20261114` contains tested source commit `8684a2a8352e63aca8f862fcc26299e79b7a90f3` (tree `c21e1bce2d11a22ee1f212dd6df45950c3a59962`), based on `0228669522df4eb2197a1bd982f9fa5e519d7986`. A documentation-only child commit records the final verification without changing tested source bytes. The source commit contains the W4/W5 synthetic chain, its safe W3/W2 import dependencies, selected tests, pinned synthetic archives and a private-data ignore policy. The [exact path inventory](w5-cp-path-inventory-2026-11-14.json) captures the original dirty worktree before this inventory file: **293 changed or untracked paths**, of which **126** were initially selected and **167** excluded. The tested Git tree changes **128 paths**, including the preliminary version of this report and the inventory. There was no merge or push.

W3 source use is development engineering under D-031. W4 and W5 work remains synthetic engineering; D-032 is still a proposed verifier policy, not a research lock. The approved D-028 additions to [research protocol](research-protocol.md) and [split policy](split-freeze-policy.md) were inspected against the exact proposal but are **excluded** from this synthetic source checkpoint. Existing W2 owner-workflow modules and scripts containing an owner name or machine SID, `.vscode/`, ignored `data/`, the external PDS-01 backup, credentials and sealed labels are excluded. No source-specific A activation, independent gold, split freeze, metric change or empirical claim is made by this Git checkpoint.

## Findings and corrections

1. A clean candidate copied from `main` passed W5 tests **50/50**, but the original W5 archive CLI import failed because its W4 helper imported private W3/PDS-01 owner-workflow code. [W5 model binding](../scripts/w5_model_binding.py) now checks the SHA-pinned public synthetic W4 manifest, fixture, result, source bytes and seven local model-cache files directly, without importing private review modules. The W5-04/05/06/07 `--check` commands passed against their unchanged archives after this refactor. The earlier W5-08 v1 archive remains untouched and is stale against the changed CLI hash; [W5-08 v2](../experiments/w5_08_synthetic_qa_v2/) is create-only and checks successfully.
2. Git on this host has `core.autocrlf=true`. A fresh worktree checked out three W4 source files as CRLF, changing their raw SHA-256 although their Git content was equivalent. [Line-ending policy](../.gitattributes) now requests LF for source, manifests and documentation; exact current W4 bytes were restored in the candidate. The pinned W4 synthetic manifest's source/model/result checks and W5-08 v2 archive check then passed. A final clean checkout after committing the branch must confirm the policy is sufficient without manual copying.
3. The W3 suite in the preliminary copied candidate ran **32 tests and failed two imports** (`test_development_benchmark_run`, `test_development_v2_qa`) because those private W3 scripts still import the excluded owner-workflow module. Those scripts/tests were left outside the staged checkpoint. The final **clean Git checkout** passed the included safe W3 subset **18/18**, W4 **25/25**, W5 **50/50**, and its entire available offline suite **357/357**. This is a narrower suite than the prior **488/488** dirty-worktree run, since excluded W2/private tests and code are absent. Full project reproducibility remains unverified.

## Checkpoint validation

The validation checkout `D:\ml-for-cs\project-w5-cp-clean` was a detached checkout of the exact candidate commit above. Its `git status --short` was empty before and after tests. The branch ref was created **after** those checks and independently confirmed to point to the tested commit/tree. The commands used the configured `.venv` outside the branch and a separately provisioned pinned local model cache; neither is committed:

```powershell
$env:PYTHONPATH='src;scripts;tests'
$env:PYTHONDONTWRITEBYTECODE='1'
& 'D:/ml-for-cs/project/.venv/Scripts/python.exe' -m unittest discover -s tests -p 'test_w5_*.py' -q
& 'D:/ml-for-cs/project/.venv/Scripts/python.exe' -m unittest discover -s tests -p 'test_w4_*.py' -q
& 'D:/ml-for-cs/project/.venv/Scripts/python.exe' -m unittest tests.test_development_benchmark tests.test_development_data tests.test_development_layout tests.test_development_retrieval tests.test_development_v1_v2 -q
& 'D:/ml-for-cs/project/.venv/Scripts/python.exe' -m unittest discover -s tests -p 'test_*.py' -q
$env:PYTHONPATH='src;scripts'
& 'D:/ml-for-cs/project/.venv/Scripts/python.exe' scripts/w5_synthetic_qa.py --model 'qwen3.5:4b-q4_K_M' --digest 'd8b0f5e9760cd1682034f292d7ef72ec46f432149be0df7574bf2d6e92e38c04' --check
```

The clean synthetic QA check returned exit 0, retained fork SHA-256 `d19105d2faff4a9022ba4867b693749569003a95d9746367b249e11e1ada2758` and current W5-08 v2 manifest SHA-256 `71fb57e0249665dc99fe525e7cb708a1f82b428aaa603ed98dba860d2011db68`. The clean W5, W4, safe W3 and full available offline commands all returned exit 0 with the counts above. W5-08's saved nine-stage PASS means archival/source contract integrity only; its V3 Insufficient, S2 abstention, one unadjudicated operational candidate, zero S3 rounds and empty final report remain negative synthetic findings. CFR/UCR/CSA are NOT SCORED.

## Boundaries

This checkpoint is a reviewable **synthetic source subset**, not a full W2 acceptance package, an independent environment, a source-rights decision, a clean reinstall of Python dependencies, or a release build. The original dirty `main` worktree and all historical W2/W3/W4 manifests are preserved. W5-09 remains blocked by W2 source rights, scope, human annotations and real-use approval; accepted development/original M1 pilots remain 0/10 and original M2 is NOT MET.

The separate `D:\ml-for-cs\project-w5-cp-candidate` worktree and its `w5-cp-synthetic-20261114` branch are **scratch**, still containing copied but unstaged excluded paths. Use `w5-cp-verified-20261114` for review. No scratch worktree was removed or reset.
