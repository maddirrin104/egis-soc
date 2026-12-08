# ModernBERT v2 adaptation — executable preparation, NOT a trained model

## Verified local facts

- Actual installed/runtime: Python3.14.7, Torch2.15.0+cpu, Transformers5.22.1,
  safetensors0.8.0; CUDA unavailable. PEFT, Accelerate, python-evtx not installed.
  Runtime import/version checks supersede an environment tool's incomplete package list.
- Exact initial model: `tasksource/ModernBERT-base-nli` at
  `de4ab7e77845098b7fab7f6ab9d370ddff27b19c`,149,607,171parameters;
  `ModernBertForSequenceClassification`, prediction head + Linear classifier.
  Exact-revision Hub API metadata declaresApache-2.0; no new weights were acquired,
  saved or redistributed. This is a declared license record, not a legal finding
  about arbitrary downstream data or derivative redistribution.
- Native config maximum2048. Tokenizer advertises a huge sentinel, not verified
  usable context. Training must enforce actual2048; no8192 extrapolation.
- Actual class mapping:0entailment/Supported,1neutral/Insufficient,2contradiction/
  Contradicted. Mapping is asserted before training, not assumed from a generic NLI model.
- Gradient checkpointing supported. Actual synthetic28-token forward/backward
  completed0.258s/peak process working set1.52GiB,138parameter tensors with gradients.
  **Zero optimizer steps, zero saved weights, not fine-tuning or model-quality evidence.**
  This tiny probe cannot establish2048-token throughput, memory or total training time.
- Additional synthetic shape probes with gradientcheckpointing/batch1/FP32/8threads:
  128tokens0.599s;512tokens2.165s;2048tokens14.077s. Largest observed process peak
  working set2.09GiB. Still zero optimizer steps/checkpoints; optimizer states,
  repeated training, data loading and validation costs are not included. CPU is
  possible for a small pilot, not proven adequate for every1000–2000pair workload;
  no categorical claim that a GPU is mandatory follows from these measurements.
- Actual attention target names include `model.layers.N.attn.Wqkv` Linear modules.
  [PEFT custom-model guidance](https://huggingface.co/docs/peft/developer_guides/custom_models)
  requires inspecting target modules/head handling; these names alone do not certify
  PEFT integration, adapter save/load, numerical equivalence, compatibility or efficacy.
  No LoRA implementation/injection/training test has run. Full supervised SFT is the
  prepared method. [ModernBERT docs](https://huggingface.co/docs/transformers/model_doc/modernbert)
  provide architecture/task APIs, not proof that this checkpoint has an8192 context.

## Why actual training has not run

Existing50reviewed pairs are AI-assisted solo development (46S/1C/3I), allPDS01_ALL.
New300source-field candidates are **unlabeled**, not an authorized weak-label set.
Current48operational claims stay unchanged/blind, but sharePDS01_ALL. They cannot
be randomly split from PDS training and presented as independent validation or
fresh final acceptance. No eligible separate human-reviewed development validation
manifest currently exists. No test/gold/AIT/B is substituted to fill this gap.

## Prepared runner/configuration

[Runner](../scripts/train_modernbert_v2.py),
[configuration](../configs/modernbert-domain-adaptation-v2-proposed.json):
seed31,LR2e-5 constant,unweightedcrossentropy,batch1,accumulate8,epochs<=3,
early-stop after1nonimproving epoch,gradientclip1.0,FP32/eager,gradientcheckpointing,
context2048. Select highest development-valMacroF1,then lower FS,then lower FC.
No final test or final acceptance population is opened for selection.

Train and validation manifests require actual source/protocol evidence hashes,
exact pair-file hashes,representation=frozen_compact_v1,role and parent role.
Every row requires original pair/evidence/source/lineage,actual label provenance,
review_status=AUTHORIZED_TRAINING_INPUT and evaluation_gold=false. Validation
must be human-reviewed. Required3classes,duplicate IDs,cross-role evidence/lineage,
unapproved rows,over-budget claims/evidence and wrong initial-model/tokenizer bytes
fail before optimizer work. A self-declared field/hash is not human authentication;
the owner/source decisions must actually exist and be independently verified.

Initial model/config/tokenizer six-file SHA256 pins are included. Save only new
candidate checkpoints outside the repo and initial model directory; historical
weights remain unchanged. Log per-epoch loss,class distributions,validation
P/R/F1/accuracy/FS/FC/matrix,optimizer steps,selection,dependencies and data hashes.
No checkpoint is promoted to V5 or automatic acceptance.

## Local commands AFTER actual authorized manifests exist

```powershell
Set-Location 'D:/ml-for-cs/project.worktrees/egis-soc-phase-4-v5-validation-and-ood'
$egisPython='D:/ml-for-cs/project/.venv/Scripts/python.exe'
$env:PYTHONPATH='src;scripts;.'
$env:PYTHONDONTWRITEBYTECODE='1'
$env:HF_HUB_OFFLINE='1'
$env:TRANSFORMERS_OFFLINE='1'
$trainManifest=Read-Host 'Actual authorized TRAIN manifest path'
$validationManifest=Read-Host 'Actual lineage-disjoint HUMAN-REVIEWED development validation manifest path'
& $egisPython scripts/train_modernbert_v2.py --train-manifest $trainManifest `
    --validation-manifest $validationManifest --check
```

There are deliberately no fabricated manifest filenames/labels to make this pass.
If preflight passes and CPU training is selected:

```powershell
$trainingRoot='D:/ml-for-cs/egis-w2-backup/pds01/development-experiments-v1'
$trainingOutput=Join-Path $trainingRoot ('modernbert-v2-'+(Get-Date -Format 'yyyyMMdd-HHmmss'))
& $egisPython scripts/train_modernbert_v2.py --train-manifest $trainManifest `
    --validation-manifest $validationManifest --device cpu `
    --output-root $trainingRoot --output $trainingOutput
```

## Reproducible GPU execution workflow (prepared, NOT GPU-certified/executed)

No VM/cloud resources are deployed by this workflow. On an **already authorized**
GPU environment, provision the same tested code/config/model SHA256 set, record
actual Python/Torch/Transformers/CUDA versions and verify wheel/device compatibility.
The local CPU dependency versions are a starting lock, not a validated CUDA matrix.
Fetch only the exact public initial model snapshot if needed; do not upload private
PDS/EVTX/derived telemetry without explicit separate data-egress permission.

Point `--model-path` at that verified local snapshot; `--device cuda` refuses CPU
fallback when CUDA is absent. Use actual approved local train/validation manifests
and an approved private output parent. The same --check, no-leakage and token-budget
gates apply. A Colab runtime does not waive privacy/source/rights approvals. No
notebook, paid GPU job or upload is automatically created here.

After actual training, evaluate adapted semantic-only and hybrid as separately
versioned D/E arms on the SAME frozen evidence/IDs/representation and conditions
as A/B/C; split source-binding vs pointer-free cases. Do not feed new weights to
frozen V5's selected-spec guard or modify that guard to accept them. Build a
separate development hybrid adapter, freeze it before fresh human validation,
and retain original V5 as baseline. No such trained D/E arm currently exists.
