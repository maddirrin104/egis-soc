"""Render the single V5 post-selection replay,without changing any result."""
import json
from pathlib import Path
from v4_research import sha

ROOT=Path(__file__).resolve().parents[1]
PRIVATE=Path('D:/ml-for-cs/egis-w2-backup/pds01/development-experiments-v1/v5-seh-run-20261203-01')


def fmt(v):return 'NA' if v is None else f'{v:.6f}'


def main():
    result=json.loads((ROOT/'experiments/v5_seh_results_20261203.json').read_bytes())
    if sha(PRIVATE/'manifest.json')!=result['archive_manifest_sha256']:raise ValueError('V5_manifest_drift')
    m=json.loads((PRIVATE/'manifest.json').read_bytes())
    if any(sha(PRIVATE/n)!=h for n,h in m['files_sha256'].items()):raise ValueError('V5_archive_drift')
    text=['# V5-SEH — one post-selection review-only development replay','',
       '**NOT_GOLD; same exposed Phase3 method-selection48; not independent validation,calibrated deployment,original fine-tuned V5 or official RQ1/RQ3.**','',
       '## Decision and lock','',
       'After the [actual four-model study](phase3-semantic-model-results-2026-12-03.md),select ModernBERT2048 compact provisionally for development:full long-input retention,0/32 false supports,better Supported coverage and fewer false contradictions than current compact NLI,CPU/RAM fit. DeBERTa produced3 false supports;Qwen compact2 plus29 invalid/incomplete route outcomes and expensive CPU execution. Rule-only still beats all semantic-only arms on whole48. Selection is not solely Macro-F1 and is not human-qualified adoption.','',
       '[Candidate](../src/egis_soc/pds01/semantic_hybrid_v5.py), [replay](../scripts/v5_seh_replay.py), [results](../experiments/v5_seh_results_20261203.json). One source-proof/conflict-aware policy was pinned BEFORE V5 replay scoring;no strategy/threshold sweep. Same exact selected model/representation and saved predictions,no additional inference,no corpus generation,no source/reference edits. This is explicitly a post-selection decision-logic replay on already exposed data.','',
       'Full source refutation takes precedence;whole-claim source proof can support even when NLI cannot see opaque identity bindings;explicit source/semantic contradiction abstains. APPLICABLE_INSUFFICIENT cannot be rescued by semantics;only NOT_APPLICABLE reaches bounded nontruncated semantic fallback. Scope/provenance,exact selected model/representation and request identity remain enforced. Unsupported canonical IDs fail binding. No-rules removes semantic rules entirely but not scope/provenance;no-semantic reads no semantic result and calls no semantic backend.','',
       'Outputs separate semantic prediction,abstention,mandatory analyst review,fallback invoked/used,calibration status and automatic admissibility. All review flags remain true;automatic admission is false. Confidence is **UNAVAILABLE_REVIEW_ONLY**:no reviewed calibration population exists,no softmax/self-report threshold was fitted and no operational confidence claim is made.','',
       '## Matched48 results','',
       '|Arm|Macro-F1|S recall|C recall|False support|False contradiction|Abstention|Fallback used/invoked|Review|',
       '|---|---:|---:|---:|---:|---:|---:|---:|---:|']
    for arm,s in result['metrics'].items():
        text.append(f'|{arm}|{s["macro_f1"]:.6f}|{fmt(s["supported_recall"])}|{fmt(s["contradiction_recall"])}|{s["false_support_numerator"]}/{s["false_support_denominator"]}|{s["false_contradiction_n"]}/{s["false_contradiction_denominator"]}|{s["abstention_n"]}|{s["fallback_used_n"]}/{s["fallback_invoked_n"]}|{s["review_n"]}/48|')
    text+=['','|Arm|Supported P/R/F1|Contradicted P/R/F1|Insufficient P/R/F1|','|---|---|---|---|']
    for arm,s in result['metrics'].items():
        parts=[' / '.join(fmt(s['by_class'][label][key]) for key in ('precision','recall','f1')) for label in ('supported','contradicted','insufficient')]
        text.append('|'+arm+'|'+'|'.join(parts)+'|')
    text+=['','## Contribution and negative findings','',
       'Rule states:8 APPLICABLE_SUPPORTED,8 APPLICABLE_CONTRADICTED,32 NOT_APPLICABLE. V5 obtains8 supports and8 contradictions from full source proofs;the32 other cases actually use semantic fallback. Without semantics F1 .666667;without rules .522222;without applicability .412698;full .822222. This shows bounded decision-component contribution on constructed references,not population-level superiority.','',
       'The16 opaque-binding claims were not fully model-visible in the semantic-only premise. Source proofs repair that representation/binding disadvantage;V5 improvement over semantic-only is not proof of deeper NLI reasoning. On the32 pointer-free cases,V5 equals ModernBERT .777778;rules alone .222222. The semantic component provides coverage here,butstill makes8 false contradictions on missing-outcome/negative-absence/causal references. No improvement in this remaining semantic failure mode was achieved by fusion.','',
       'Supported recall16/16 and false support0/32 are AI-authored development-reference counts,not independent correctness guarantees. Both groups share one PDS01_ALL lineage and the same corpus was used for selection;no CI or generalization claim. Actual owner review remains pending. Mandatory review48/48,automatic coverage0,selective riskNA. There is no measured analyst workload reduction.','',
       '## Runtime and readiness limits','',
       'No model is loaded/executed in replay. V5 arm latency is fusion/rule decision time only;Semantic_only imports original model service latency. Never compare these as end-to-end speeds or call this a new NLI-free-system performance experiment. Removing a component is a classification counterfactual with the shared selected predictions held fixed;the no-semantic branch itself neither consumes a semantic result nor calls a backend.','',
       'An operational V5 lazy semantic invocation/profile path,validated calibration/independent references and selected-model OOD adapter/method approval are still required;this replay does not prove those are complete. The reusable semantic backend exists,butno final production verifier or method is adopted. AIT acquisition/admission/qualification and official OOD remain gated in the [owner packet](proposals/d049-phase3-owner-actions-2026-12-03.md).','',
       f'Lock SHA256 `{result["lock_sha256"]}`;prediction seal `{result["prediction_seal_sha256"]}`;archive manifest `{result["archive_manifest_sha256"]}`. Candidate and selected semantic/model-study sources remain byte-pinned. Final tests/integrity receipt in newest [handoff](context/HANDOFF.md).']
    with (ROOT/'docs/v5-seh-development-replay-2026-12-03.md').open('x',encoding='utf-8') as f:f.write('\n'.join(text)+'\n')
    print('PASS V5 single-policy replay report;no superiority/adoption approval')


if __name__=='__main__':main()
