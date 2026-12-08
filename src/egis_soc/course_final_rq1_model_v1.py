"""Pinned frozen ModernBERT paired features and data-only learned linear heads."""
from dataclasses import dataclass
import math

from egis_soc.course_semantic_verifier_v1 import LABELS
from egis_soc.pds01.d03_review_runtime import ENCODER, REVISION

CONTRACT = "modernbert-compact-pair-last-cls-mean-nli-v1"
WIDTH = 768
CAP = 2048


def validate_backend(backend):
    spec = backend.spec
    if ((spec.model_id, spec.revision, spec.context_cap) != (ENCODER, REVISION, CAP)
            or backend.model.config.hidden_size != WIDTH or set(backend.mapping) != {0, 1, 2}
            or set(backend.mapping.values()) != set(LABELS) or backend.model.training):
        raise ValueError("proof_first_encoder_identity_mismatch")


class PairFeatures:
    def __init__(self, backend):
        validate_backend(backend)
        self.backend = backend

    def extract(self, pairs, *, batch_size=8, cls_only=False):
        import numpy as np
        import torch

        width = WIDTH if cls_only else 2 * WIDTH + 3
        if not pairs:
            return np.empty((0, width), dtype=np.float32), []
        premise, claim = zip(*pairs, strict=True)
        encoded = self.backend.tokenizer(list(premise), list(claim), truncation=False)
        lengths = [len(value) for value in encoded["input_ids"]]
        result = np.full((len(pairs), width), np.nan, dtype=np.float32)
        usable = sorted((i for i, length in enumerate(lengths) if length <= CAP), key=lengths.__getitem__)
        order = [next(i for i, label in self.backend.mapping.items() if label == k) for k in LABELS]
        for offset in range(0, len(usable), batch_size):
            indices = usable[offset:offset + batch_size]
            batch = self.backend.tokenizer.pad(
                {name: [values[i] for i in indices] for name, values in encoded.items()},
                padding=True, return_tensors="pt",
            )
            with torch.inference_mode():
                if cls_only:
                    vectors = self.backend.model.base_model(**batch).last_hidden_state[:, 0]
                else:
                    output = self.backend.model(**batch, output_hidden_states=True)
                    last = output.hidden_states[-1]
                    mask = batch["attention_mask"].unsqueeze(-1)
                    pooled = (last * mask).sum(1) / mask.sum(1)
                    vectors = torch.cat((last[:, 0], pooled, output.logits[:, order]), dim=1)
                if not bool(torch.isfinite(vectors).all()):
                    raise ValueError("nonfinite_proof_first_features")
                result[indices] = vectors.numpy()
        return result, lengths


def columns(name):
    if name == "nli-logits":
        return slice(2 * WIDTH, 2 * WIDTH + 3)
    if name in {"cls", "cls-shrunk"}:
        return slice(0, WIDTH)
    if name == "paired":
        return slice(0, 2 * WIDTH + 3)
    raise ValueError("unknown_proof_first_feature_set")


@dataclass(frozen=True)
class LinearHead:
    name: str
    labels: tuple
    center: object
    scale: object
    weights: object
    bias: object

    @classmethod
    def load(cls, path, name):
        import numpy as np

        with np.load(path, allow_pickle=False) as payload:
            if str(payload["contract"]) != CONTRACT or str(payload["features"]) != name:
                raise ValueError("proof_first_feature_contract_mismatch")
            labels = tuple(payload["labels"].tolist())
            arrays = tuple(payload[k] for k in ("center", "scale", "weights", "bias"))
        col = columns(name)
        n = col.stop - col.start
        if (len(labels) != len(LABELS) or set(labels) != set(LABELS)
                or tuple(v.shape for v in arrays) != ((n,), (n,), (3, n), (3,))
                or not all(np.isfinite(a).all() for a in arrays) or (arrays[1] <= 0).any()):
            raise ValueError("proof_first_classifier_contract_mismatch")
        return cls(name, labels, *arrays)

    def scores(self, vectors):
        values = (vectors[:, columns(self.name)] - self.center) / self.scale
        return (values @ self.weights.T) + self.bias


def probabilities(logits, temperature=1.0):
    if not math.isfinite(temperature) or temperature <= 0:
        raise ValueError("invalid_semantic_temperature")
    values = [x / temperature for x in logits]
    weights = [math.exp(x - max(values)) for x in values]
    return [x / sum(weights) for x in weights]
