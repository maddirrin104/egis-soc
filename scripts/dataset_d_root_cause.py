"""Saved-data attribution audit: associations, NOT unsupported causal explanations."""
from collections import Counter, defaultdict
import json
import re
from pathlib import Path

from egis_soc.dataset_v2 import sha
from egis_soc.pds01.natural_claim_adapter_v1 import _value
from operational_component_validation import verify_files
from operational_readiness import private_folder, write_new, file_pins
from dataset_d_complete import BASE, DATASET


def read(path):
    return json.loads(Path(path).read_bytes())


def associations(rows, feature):
    cells = defaultdict(Counter)
    for r in rows:
        cells[str(feature(r))][r['label']] += 1
    return {'counts': {k: dict(v) for k, v in cells.items()},
        'majority_lookup_resubstitution_accuracy_not_validation': sum(max(v.values()) for v in cells.values()) / len(rows)}


def visible_frame(row):
    text = re.sub(r'"(?:\\.|[^"\\])*"|“[^”]*”', '<VALUE>', row['claim'])
    text = re.sub(r'\d{4}-\d\d-\d\d[Tt][\d:.]+(?:[+-]\d\d:\d\d|[Zz])', '<TIME>', text)
    text = re.sub(r'\b[Ee]vent \d+', 'event <CODE>', text)
    text = re.sub(r'REAL-[A-Z0-9-]+|PDS01-LOC[A-Z0-9-]+', '<OPAQUE_ID>', text)
    return text


def run():
    old = BASE / 'dataset-v2-labeled-train-20261204-01'
    verify_files(old)
    verify_files(DATASET)
    c = [json.loads(x) for x in (old / 'pairs.jsonl').read_bytes().splitlines()]
    d = [json.loads(x) for x in (DATASET / 'pairs.jsonl').read_bytes().splitlines()]
    out = private_folder(BASE / 'dataset-d-root-cause-20261204-02')
    result = {'scope': 'SAVED_ARTIFACTS_AND_PARSER_REPRO_NO_C_RETRAINING_OR_NEW_MODEL_SELECTION',
        'sources': {'C_training_manifest_sha256': sha((old / 'manifest.json').read_bytes()),
            'D_training_manifest_sha256': sha((DATASET / 'manifest.json').read_bytes())},
        'C': {'n': len(c), 'family': associations(c, lambda r: r['claim_type']),
            'visible_claim_frame': associations(c, visible_frame),
            'cardinality': associations(c, lambda r: len(r['evidence_ids']))},
        'D': {'n': len(d), 'family': associations(d, lambda r: r['claim_type']),
            'visible_claim_frame': associations(d, visible_frame),
            'cardinality': associations(d, lambda r: len(r['evidence_ids'])),
            'template': associations(d, lambda r: r['template_id'])}}
    value = r'C:\Windows\new\example.exe'
    quoted = json.dumps(value)
    result['synthetic_escaping_reproduction'] = {
        'legacy_literal_parser_equal_to_original': _value(quoted) == value,
        'json_decode_once_equal_to_original': json.loads(quoted) == value,
        'new_D_convention': 'LITERAL_CURLY_QUOTES_NO_JSON_ESCAPING_IN_CLAIM; PREMISE_JSON_DECODE_ONCE',
        'frozen_legacy_parser_modified': False,
        'historical_interop_flags': 26, 'flags_are_not_human_reference_error_count': True}
    historical = read(BASE / 'dataset-v2-full-comparison-20261204-01/predictions.json')
    refs = read(BASE / 'dataset-v2-new-development-20261204-01/cases-with-weak-references.json')
    temporal = [i for i, r in enumerate(refs) if r['kind'] == 'temporal_order_or_missing_endpoint']
    result['saved_temporal_predictions'] = {arm: dict(Counter(historical[i]['arms'][arm]['prediction'] for i in temporal))
        for arm in ('original-modernbert', 'pilot-modernbert', 'full-modernbert')}
    result['causal_hypotheses'] = {
        'weak_label_shortcuts': 'CHECK_VISIBLE_FRAME_AND_CARDINALITY_ASSOCIATIONS; CLAIM_TYPE_METADATA_IS_NOT_MODEL_VISIBLE_AND_ITS_HIGH_LOOKUP_ACCURACY_IS_NOT_INPUT_LEAKAGE_PROOF',
        'training_distribution_bias': 'C_HAS_40_TEMPORAL_S_C_AND_NO_TEMPORAL_MISSING_ENDPOINT_I; D_CHANGES_THIS_NOT_CAUSAL_PROOF',
        'overfitting': 'UNRESOLVED_NO_ELIGIBLE_HELDOUT_HUMAN_VALIDATION_OR_FIXED_WEIGHT_TRAIN_GENERALIZATION_GAP',
        'catastrophic_forgetting': 'UNRESOLVED_NO_CONTROLLED_UNEXPOSED_RETENTION_TASK_BATTERY',
        'learning_rate': 'UNIDENTIFIED_PILOT_AND_C_DIFFER_IN_BUDGET_ACCUMULATION_LR; NO_LR_SWEEP_AUTHORIZED_WITHOUT_VALIDATION',
        'serialization': 'CONFIRMED_LITERAL_JSON_INTEROPERABILITY_MECHANISM_NOT_PROVEN_CAUSE_OF_ALL_TEMPORAL_S',
        'temporal_representation': 'RULE_FRAME_COVERAGE_AND_MODEL_ERRORS_OBSERVED; NO_GENERAL_NEURAL_TEMPORAL_COMPETENCE_ESTABLISHED',
        'multi_event_insufficiency': 'MISSING_ENDPOINT_PATTERN_ABSENT_FROM_C_TEMPORAL_TRAINING; ASSOCIATION_NOT_CAUSATION',
        'truncation_and_label_mapping': 'PRIOR_REPLAY_FOUND_NATIVE2048_MAX999_NO_TRUNCATION_OR_MAPPING_DRIFT_NOT_SUPPORTED_AS_CAUSE'}
    result['limitations'] = ['ALL_COUNTS_ARE_WEAK_TRAIN_DEVELOPMENT', 'NO_HUMAN_JUDGMENTS_CREATED',
        'FAMILY_METADATA_NOT_PASSED_TO_NLI; ITS_ASSOCIATIONS_ARE_CONSTRUCTION_AUDIT_ONLY',
        'VISIBLE_FRAME_LOOKUP_IS_RESUBSTITUTION_NOT_VALIDATION_NOT_A_CAUSAL_SHORTCUT_TEST',
        'NO_UNEXPOSED_60_OR_150_SCORES_FOR_SELECTION', 'TEMPORAL_WITNESS_SHARES_REFERENCE_SOURCE_ORDER_LOGIC_CIRCULARITY',
        'NO_HPARAM_CAUSAL_OR_INDEPENDENT_GENERALIZATION_CLAIM']
    write_new(out / 'analysis.json', result)
    write_new(out / 'manifest.json', {'files_sha256': file_pins(out), 'source_sha256': sha(Path(__file__).read_bytes())})
    print(json.dumps({'C_family': result['C']['family'], 'D_family': result['D']['family'],
        'escaping': result['synthetic_escaping_reproduction'], 'temporal_predictions': result['saved_temporal_predictions']}), flush=True)


if __name__ == '__main__':
    run()
