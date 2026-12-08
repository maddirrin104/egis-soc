"""D-035 accepted development adapters isolated from frozen synthetic contracts."""

from __future__ import annotations

from dataclasses import dataclass, replace
from types import MappingProxyType
from typing import Mapping

from egis_soc.development.contract import (
    CitationCheck, OrderedEvidence, VerifierInput,
    _FORBIDDEN_FIELDS, _identifier, _snapshot,
)
from egis_soc.development_data import DevelopmentData
from egis_soc.development_retrieval import DevelopmentRetriever, _passage
from egis_soc.development_v1 import (
    LABELS as V1_LABELS, SEED, VERSION as V1_VERSION,
    DevelopmentPair, DevelopmentV1,
)
from egis_soc.development_v2 import (
    LABEL_MAP, MODEL_ID, MODEL_REVISION, NLI_LABELS,
    VERSION as V2_VERSION, DevelopmentV2, NLIPair, _probabilities,
)
from egis_soc.pds01.accepted_development import ACCEPTANCE_SHA256


def _accepted_profile(data: DevelopmentData) -> bool:
    return (
        isinstance(data, DevelopmentData)
        and data.source_dataset == "PDS-01"
        and data.partition == "train_designated_grouped"
        and data.lineage_group == "PDS01_ALL"
        and data.tenant_id == "PDS01-AR-eac2f8f675ec"
        and data.incident_id.startswith("PDS01-DEV-S")
        and data.manifest_sha256 == ACCEPTANCE_SHA256
    )


class AcceptedDevelopmentRetriever(DevelopmentRetriever):
    """Reuse W3 BM25 search over a separately admitted D-035 incident."""

    def __init__(self, data: DevelopmentData):
        if not _accepted_profile(data) or not data.events:
            raise ValueError("accepted_retrieval_profile_required")
        seen: set[str] = set()
        for event in data.events:
            evidence_id = event.get("evidence_id")
            if (not isinstance(evidence_id, str) or not evidence_id
                    or evidence_id in seen
                    or event.get("incident_id") != data.incident_id
                    or event.get("tenant_id") != data.tenant_id
                    or not isinstance(event.get("source_ref"), str)
                    or not event["source_ref"]
                    or not isinstance(event.get("timestamp_utc"), str)
                    or not isinstance(event.get("event_data"), Mapping)
                    or any(key.casefold() in _FORBIDDEN_FIELDS
                           or "gold" in key.casefold()
                           or key.casefold().startswith("human_")
                           for key in event if isinstance(key, str))):
                raise ValueError("invalid_accepted_retrieval_event")
            seen.add(evidence_id)
        self._data = data


@dataclass(frozen=True)
class AcceptedVerifierInput(VerifierInput):
    """One fixed accepted pair evidence set; no review label is present."""

    def __post_init__(self) -> None:
        if (not _accepted_profile(self.data) or not isinstance(self.pair, NLIPair)
                or type(self.data.events) is not tuple
                or type(self.pair.evidence_ids) is not tuple
                or type(self.evidence) is not tuple
                or type(self.citation_ids) is not tuple):
            raise ValueError("invalid_accepted_verifier_type_or_profile")
        object.__setattr__(self, "data", replace(
            self.data, events=tuple(_snapshot(item) for item in self.data.events)))
        AcceptedDevelopmentRetriever(self.data)
        if (not _identifier(self.pair.pair_id)
                or not isinstance(self.pair.claim, str)
                or not self.pair.claim.strip()
                or self.pair.claim != self.pair.claim.strip()
                or self.pair.gold_status != "NOT_GOLD"
                or self.pair.incident_id != self.data.incident_id
                or self.pair.tenant_id != self.data.tenant_id
                or not self.pair.evidence_ids
                or len(set(self.pair.evidence_ids)) != len(self.pair.evidence_ids)
                or any(not _identifier(item) for item in self.citation_ids)
                or len(set(self.citation_ids)) != len(self.citation_ids)
                or len(self.evidence) != len(self.pair.evidence_ids)):
            raise ValueError("invalid_accepted_verifier_claim_or_scope")
        for event in self.data.events:
            fields = event["event_data"]
            if any(not isinstance(key, str) or key.casefold() in _FORBIDDEN_FIELDS
                   or "gold" in key.casefold() or key.casefold().startswith("human_")
                   for key in fields):
                raise ValueError("gold_bearing_accepted_evidence")
        for item, evidence_id in zip(self.evidence, self.pair.evidence_ids):
            event = self.data.resolve(evidence_id, incident_id=self.pair.incident_id,
                                      tenant_id=self.pair.tenant_id)
            if (not isinstance(item, OrderedEvidence)
                    or item.evidence_id != evidence_id
                    or item.incident_id != self.pair.incident_id
                    or item.tenant_id != self.pair.tenant_id
                    or item.text != _passage(event)):
                raise ValueError("accepted_verifier_evidence_mismatch")

    @classmethod
    def from_accepted_development(cls, data: DevelopmentData, pair: NLIPair,
                                  *, citation_ids: tuple[str, ...] = ()
                                  ) -> AcceptedVerifierInput:
        AcceptedDevelopmentRetriever(data)
        if (pair.incident_id != data.incident_id
                or pair.tenant_id != data.tenant_id
                or not pair.evidence_ids):
            raise ValueError("invalid_accepted_verifier_scope")
        evidence = tuple(OrderedEvidence(
            evidence_id,
            _passage(data.resolve(evidence_id, incident_id=pair.incident_id,
                                  tenant_id=pair.tenant_id)),
            pair.incident_id, pair.tenant_id) for evidence_id in pair.evidence_ids)
        return cls(data, pair, evidence, citation_ids)


class AcceptedDevelopmentV2(DevelopmentV2):
    """Same pinned backend, ordering and label mapping as V2; D-035 gate."""

    def predict(self, data: DevelopmentData, pair: NLIPair) -> dict:
        AcceptedDevelopmentRetriever(data)
        if (pair.incident_id != data.incident_id
                or pair.tenant_id != data.tenant_id
                or not pair.pair_id or not pair.claim.strip()
                or len(pair.evidence_ids) != len(set(pair.evidence_ids))
                or pair.gold_status != "NOT_GOLD"):
            raise ValueError("invalid_accepted_nli_pair_scope")
        if not pair.evidence_ids:
            return {"version": V2_VERSION, "pair_id": pair.pair_id,
                    "prediction": "insufficient", "scores": None,
                    "reason": "EMPTY_EVIDENCE", "truncated": False,
                    "model_called": False, "model_id": MODEL_ID,
                    "model_revision": MODEL_REVISION,
                    "status": "DEVELOPMENT_DIAGNOSTIC_NOT_GOLD"}
        premise = "\n---\n".join(_passage(data.resolve(
            evidence_id, incident_id=pair.incident_id, tenant_id=pair.tenant_id))
            for evidence_id in pair.evidence_ids)
        logits, truncated = self.backend.score(premise, pair.claim)
        scores = _probabilities(logits)
        choice = NLI_LABELS[max(range(3), key=lambda index: logits[index])]
        return {"version": V2_VERSION, "pair_id": pair.pair_id,
                "prediction": LABEL_MAP[choice], "scores": scores,
                "reason": "PINNED_NLI_ARGMAX", "truncated": truncated,
                "model_called": True, "model_id": MODEL_ID,
                "model_revision": MODEL_REVISION,
                "status": "DEVELOPMENT_DIAGNOSTIC_NOT_GOLD"}


def _accepted_pair_text(data: DevelopmentData, pair: DevelopmentPair) -> str:
    AcceptedDevelopmentRetriever(data)
    if (pair.incident_id != data.incident_id
            or pair.tenant_id != data.tenant_id
            or not pair.pair_id or not pair.claim.strip()
            or not pair.evidence_ids
            or len(set(pair.evidence_ids)) != len(pair.evidence_ids)
            or pair.gold_status != "NOT_GOLD"
            or pair.annotation_source != "HUMAN_REVIEWED_DEV"):
        raise ValueError("invalid_accepted_v1_pair")
    passages = [_passage(data.resolve(
        evidence_id, incident_id=pair.incident_id, tenant_id=pair.tenant_id))
        for evidence_id in pair.evidence_ids]
    return "Claim: " + pair.claim + "\nEvidence:\n" + "\n---\n".join(passages)


class AcceptedDevelopmentV1(DevelopmentV1):
    """V1 in-sample diagnostic confined to the owner-reviewed D-035 cohort."""

    def fit(self, samples: tuple[tuple[DevelopmentData, DevelopmentPair], ...]
            ) -> AcceptedDevelopmentV1:
        if (len(samples) < 6
                or {pair.label for _, pair in samples} != set(V1_LABELS)
                or any(not _accepted_profile(data)
                       or pair.annotation_source != "HUMAN_REVIEWED_DEV"
                       for data, pair in samples)):
            raise ValueError("invalid_accepted_v1_training_population")
        texts = [_accepted_pair_text(data, pair) for data, pair in samples]
        labels = [pair.label for _, pair in samples]
        from sklearn.feature_extraction.text import TfidfVectorizer
        from sklearn.linear_model import LogisticRegression
        from sklearn.pipeline import Pipeline

        self.model = Pipeline([
            ("tfidf", TfidfVectorizer(lowercase=True, ngram_range=(1, 2),
                                     token_pattern=r"(?u)\b\w+\b")),
            ("lr", LogisticRegression(max_iter=1000, random_state=SEED)),
        ])
        self.model.fit(texts, labels)
        self.training_source = "PDS-01"
        self.training_provenance = "HUMAN_REVIEWED_DEV"
        self.training_lineages = ("PDS01_ALL",)
        return self

    def predict(self, data: DevelopmentData, pair: DevelopmentPair) -> dict:
        if self.model is None or self.training_provenance != "HUMAN_REVIEWED_DEV":
            raise ValueError("accepted_v1_not_fitted")
        text = _accepted_pair_text(data, pair)
        probabilities = self.model.predict_proba([text])[0]
        classes = list(self.model.classes_)
        return {
            "version": V1_VERSION, "pair_id": pair.pair_id,
            "prediction": str(classes[max(range(len(classes)),
                                      key=lambda index: probabilities[index])]),
            "probabilities": {label: float(probabilities[classes.index(label)])
                              for label in V1_LABELS},
            "prediction_status": "DEVELOPMENT_DIAGNOSTIC_NOT_GOLD",
            "input_label_provenance": pair.annotation_source,
            "training_label_provenance": self.training_provenance,
            "training_source": self.training_source,
            "training_lineages": self.training_lineages,
        }
