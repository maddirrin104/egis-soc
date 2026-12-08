"""Matched synthetic train smoke; fixed NLI logits, not a model benchmark."""

import json

from egis_soc.development.fusion import SyntheticV3Verifier
from egis_soc.development_v2 import DevelopmentV2
from egis_soc.pds01.remediation_candidate_v1 import UnanchoredFieldRulesV1
from egis_soc.pds01.structured_candidate import CandidateFieldRules, FieldProposition
from test_pds01_structured_candidate import event, request


class FixedEntailment:
    def score(self, premise, hypothesis):
        return (0.0, 4.0, 0.0), False


def main():
    cases = (
        ("exact", "synthetic.exe", "NODE7", 1, None),
        ("value", "other.exe", "NODE7", 1, None),
        ("host", "synthetic.exe", "OTHER", 1, None),
        ("code", "synthetic.exe", "NODE7", 2, None),
        ("time", "synthetic.exe", "NODE7", 1, "2026-02-01T00:02:00+00:00"),
    )
    rows = []
    for name, value, host, code, time in cases:
        proposition = FieldProposition("Image", value, host, code, time, ("EV-1",))
        req = request(proposition, (event(),))
        arms = {}
        for label, cls in (("original", CandidateFieldRules),
                           ("candidate", UnanchoredFieldRulesV1)):
            rules = cls({"SYN-PAIR": proposition})
            v0 = rules.evaluate(req)
            v2, v3 = SyntheticV3Verifier(DevelopmentV2(FixedEntailment()),
                                        rules=rules).compare(req)
            arms[label] = {"v0": v0.prediction, "v2": v2.prediction,
                           "v3": v3.prediction, "review": v3.review_required,
                           "reason": v3.decision_reason}
        rows.append({"case": name, "reference": "supported" if name == "exact"
                     else "insufficient", "arms": arms})
    print(json.dumps({"scope": "AUTHORED_SYNTHETIC_TRAIN_FIXED_NLI_NOT_GOLD",
                      "model_inference": False, "cases": rows}, indent=2))


if __name__ == "__main__":
    main()
