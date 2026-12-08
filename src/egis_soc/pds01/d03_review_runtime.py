"""Hash-pinned, local-only D03 CLS/LR inference and opt-in review runtime."""
import hashlib
from io import BytesIO
import json
import math
import time

from egis_soc.offline_v6 import V6Verifier
from egis_soc.operational_runtime import PRIVATE, ROOT, digest
from egis_soc.pds01.development_candidate_v6 import BoundSemantic, structured_representation
from egis_soc.pds01.evidence_nli_compact_v1 import checked_events
from egis_soc.pds01.reliability_candidate_v6_r1 import ReliabilityCandidate
from egis_soc.pds01.reliability_decision_v2 import LABELS, r2_decision, trace_decision
from egis_soc.pds01.semantic_verifier_v1 import SemanticVerdict, representation, verify_representation

BASE_CONFIG = ROOT / "configs/engineering-preview-structured-20261205.json"
FIT = PRIVATE / "development-experiments-v1/existing-data-reliability-20261206-01/expanded-fit"
FIT_MANIFEST = "5f7978e3742706d50b9408fa5a57d9ddcbd7a278f978ea91ce33bc7924ed6d44"
TRAIN_PLAN = "491fec54cd1d386521b27a970a164b64384ac4685fc47f9b86551d6c14f25a67"
HEAD = "bc65338bd40849987e26ed6c5168b940511990747a0be3d4fbf0929d9383feeb"
LEXICAL = "e19d5fb7efeb4913d8b3f14ae1bfc2c9864edd925df9e1919c3d84f5ca1e053d"
ENCODER = "tasksource/ModernBERT-base-nli"
REVISION = "de4ab7e77845098b7fab7f6ab9d370ddff27b19c"
CLASS_ORDER = ("contradicted", "insufficient", "supported")
MODES = {
    "structured-v6": ("structured", "v6"),
    "structured-r1": ("structured", "r1"),
    "structured-r2": ("structured", "r2"),
    "d03-v6": ("compact-cls", "v6"),
    "d03-r1": ("compact-cls", "r1"),
    "d03-r2": ("compact-cls", "r2"),
}


def checked_bytes(path, expected):
    if any(p.is_symlink() or p.is_junction() for p in (path, *path.parents)):
        raise PermissionError("LINKED_ARTIFACT_REJECTED")
    payload = path.read_bytes()
    if hashlib.sha256(payload).hexdigest() != expected:
        raise ValueError("PINNED_ARTIFACT_DRIFT")
    return payload


def pinned_estimator(filename, expected):
    import joblib

    manifest = json.loads(checked_bytes(FIT / "manifest.json", FIT_MANIFEST))
    if manifest["files_sha256"][filename] != expected:
        raise ValueError("PINNED_FIT_MEMBER_MISMATCH")
    # Deserialize only these fixed owner-produced bytes after their independent
    # content pin and fit manifest have both passed; no caller-supplied paths.
    return joblib.load(BytesIO(checked_bytes(FIT / filename, expected)))


class D03Head:
    def __init__(self, pretrained):
        from sklearn.linear_model import LogisticRegression

        self.encoder = pretrained
        self.spec = pretrained.spec
        plan = json.loads(checked_bytes(FIT / "training-plan.json", TRAIN_PLAN))
        if ((self.spec.model_id, self.spec.revision, self.spec.context_cap) != (ENCODER, REVISION, 2048)
                or (plan["encoder"], plan["revision"], plan["representation"], plan["embedding"]) !=
                (ENCODER, REVISION, "frozen_compact_v1", "frozen_final_layer_CLS_float32")):
            raise ValueError("D03_ENCODER_CONTRACT_DRIFT")
        self.head = pinned_estimator("modernbert-cls-lr.joblib", HEAD)
        if (type(self.head) is not LogisticRegression or tuple(self.head.classes_) != CLASS_ORDER
                or self.head.n_features_in_ != self.encoder.model.config.hidden_size):
            raise ValueError("D03_CLASSIFIER_CONTRACT_DRIFT")

    def verdict(self, vector, elapsed, diagnostic):
        diagnostic = dict(diagnostic, classifier_called=False)
        if vector is None:
            return SemanticVerdict(
                "insufficient", None, None, True, True, "JOINT_INPUT_OVER_BUDGET_NO_TRUNCATION",
                self.spec.model_id, self.spec.revision, elapsed, diagnostic,
            )
        started = time.perf_counter_ns()
        values = self.head.predict_proba(vector)[0].tolist()
        if any(not math.isfinite(value) or not 0 <= value <= 1 for value in values):
            raise ValueError("D03_INVALID_CLASSIFIER_PROBABILITIES")
        scores = dict(zip(CLASS_ORDER, values, strict=True))
        label = max(scores, key=scores.get)
        diagnostic["classifier_called"] = True
        return SemanticVerdict(
            label, label, scores[label], False, True, "FROZEN_CLS_LR_UNCALIBRATED",
            self.spec.model_id, self.spec.revision,
            elapsed + time.perf_counter_ns() - started, diagnostic, scores,
        )

    def encode(self, request, compact):
        import numpy as np
        import torch

        started = time.perf_counter_ns()
        verify_representation(request, compact)
        if compact.mode != "compact":
            raise ValueError("D03_COMPACT_REPRESENTATION_REQUIRED")
        encoded = self.encoder.tokenizer(
            [compact.premise], [request.pair.claim], truncation=False)
        used = len(encoded["input_ids"][0])
        fits = used <= self.spec.context_cap
        diagnostic = {"context_cap": self.spec.context_cap, "tokens_before": used,
                      "tokens_used": used if fits else 0, "truncated": False, "model_called": False}
        vector = None
        if fits:
            batch = self.encoder.tokenizer.pad(encoded, return_tensors="pt", padding=True)
            with torch.inference_mode():
                states = self.encoder.model.base_model(**batch).last_hidden_state
                vector = states[:, 0, :].numpy()
            if vector.dtype != np.float32 or not np.isfinite(vector).all():
                raise ValueError("D03_INVALID_CLS_VECTOR")
            diagnostic["model_called"] = True
        return vector, time.perf_counter_ns() - started, diagnostic

    def predict(self, request, compact):
        return self.verdict(*self.encode(request, compact))


class ReviewVerifier(V6Verifier):
    """Explicit backend/fusion selection; the normal preview entry point is untouched."""

    def __init__(self, config, mode, *, matched=False):
        self.view, self.fusion = MODES[mode]
        super().__init__(config)
        self.mode = mode
        self.d03 = D03Head(self.backend) if self.view == "compact-cls" or matched else None
        self.r1 = ReliabilityCandidate(self.spec)

    def fuse(self, request, rep, semantic, fusion):
        bound = BoundSemantic(request, rep, semantic)
        if fusion == "r2":
            return r2_decision(self.candidate, request, bound)
        candidate = self.r1 if fusion == "r1" else self.candidate
        return trace_decision(candidate.evaluate(request, bound), semantic)

    def evaluate(self, request):
        checked_events(request)
        if self.view == "compact-cls":
            rep = representation(request, "compact")
            semantic = self.d03.predict(request, rep)
        else:
            rep = structured_representation(request)
            semantic = self.backend.predict(request, rep)
        trace = self.fuse(request, rep, semantic, self.fusion)
        if trace.disposition == "SCOPE_REJECTED":
            raise PermissionError("CLAIM_REFERENCE_OUTSIDE_FIXED_EVIDENCE")
        display_state = {
            ("supported", "deterministic"): "EVIDENCE_PROVEN_PENDING_ANALYST_REVIEW",
            ("supported", "semantic_hypothesis"): "SEMANTIC_HYPOTHESIS_NOT_CONFIRMED",
            ("contradicted", "deterministic"): "EVIDENCE_REFUTED_PENDING_ANALYST_REVIEW",
            ("contradicted", "semantic_hypothesis"): "SEMANTIC_CONTRADICTION_PENDING_ANALYST_REVIEW",
        }.get((trace.prediction, trace.origin), trace.disposition)
        return {"prediction": trace.prediction, "decision_trace": trace.record,
                "display_state": display_state, "semantic": semantic.record,
                "representation_sha256": digest(rep.premise),
                "request_sha256": rep.request_sha256}
