"""Separately versioned local-weight candidate; frozen V5/runtime remain unchanged.

Reuse unchanged fusion under an explicit SHA256 local-model identity. This is
NOT a Hub revision, NOT the frozen V5 selected checkpoint and NOT adoption.
"""
from pathlib import Path
import hashlib
import json

from egis_soc.pds01.semantic_verifier_v1 import ModelSpec,HFVerifier
from egis_soc.pds01.semantic_hybrid_v5 import SemanticHybrid

VERSION='adapted-hybrid-exploratory-1'


class LocalTrainedSpec(ModelSpec):
    revision_kind='SHA256_LOCAL_TRAINED_WEIGHTS_NOT_HF_HUB_REVISION'

    def __post_init__(self):
        if (self.provider!='hf' or self.context_cap!=2048
                or not self.model_id.startswith('local-trained-modernbert-')
                or len(self.revision)!=64 or any(x not in '0123456789abcdef' for x in self.revision)):
            raise ValueError('explicit_local_trained_sha256_identity_required')


class AdaptedHybridCandidate(SemanticHybrid):
    version=VERSION
    automatic_admission=False


def load_candidate(training_folder):
    training_folder=Path(training_folder)
    result=json.loads((training_folder/'result.json').read_bytes())
    if (result.get('optimizer_steps',0)<1 or result.get('automatic_admission') is not False
            or result.get('reload_logits_allclose') is not True
            or result.get('generalization_claim') is not False):
        raise ValueError('actual_trained_reloaded_nonadopted_candidate_required')
    checkpoint=training_folder/result['checkpoint']
    if not checkpoint.resolve().is_relative_to(training_folder.resolve()):
        raise ValueError('candidate_checkpoint_path_escape')
    weights=checkpoint/'model.safetensors'
    digest=hashlib.sha256(weights.read_bytes()).hexdigest()
    if digest!=result['candidate_weights_sha256']:
        raise ValueError('trained_candidate_weights_changed')
    frozen=training_folder/'frozen-initial-weights-verification.json'
    if not frozen.is_file() or json.loads(frozen.read_bytes()).get('unchanged') is not True:
        raise ValueError('completed_frozen_initial_weights_check_required')
    config=json.loads((checkpoint/'config.json').read_bytes())
    if (config.get('max_position_embeddings')!=2048 or
            {int(k):v.casefold() for k,v in config['id2label'].items()}!={0:'entailment',1:'neutral',2:'contradiction'}):
        raise ValueError('trained_candidate_label_or_native_context_changed')
    spec=LocalTrainedSpec(result.get('candidate_model_id','local-trained-modernbert-v2-pilot'),digest,str(checkpoint),2048,'hf')
    return spec,HFVerifier(spec),AdaptedHybridCandidate(spec)
