"""Experimental conservative rules for unanchored field propositions.

Train/engineering only. This does not replace the D-035 demo or D-032 policy.
"""

from dataclasses import replace

from egis_soc.pds01.structured_candidate import CandidateFieldRules


class UnanchoredFieldRulesV1(CandidateFieldRules):
    """Do not infer refutation from a different event's observed attributes.

    FieldProposition.text does not identify a unique event. An unequal host,
    timestamp, code or value on a cited event therefore does not establish that
    no other matching event exists. Positive matches remain source-exact.
    """

    def evaluate(self, request):
        result = super().evaluate(request)
        if not any(item.outcome == "contradiction" for item in result.rule_trace):
            return result
        traces = tuple(
            replace(item, outcome="insufficient",
                    reason="UNANCHORED_ATTRIBUTE_MISMATCH")
            if item.outcome == "contradiction" else item
            for item in result.rule_trace
        )
        return replace(result, prediction="insufficient", review_required=True,
                       decision_reason="UNANCHORED_EVENT_IDENTITY", rule_trace=traces)
