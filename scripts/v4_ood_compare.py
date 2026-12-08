"""Count-only matched A/B export validator; never opens payload/gold or unseals B.

Comparability and source declarations require separate human/custodian evidence.
This is an aggregate analysis tool, NOT a protected incident inference runner.
"""
import argparse
import hashlib
import json
from pathlib import Path

LABELS = ("supported", "contradicted", "insufficient")
ARMS = {"V0", "V1", "V2", "V3", "V4-AAH"}


def validate(export):
    required = {"environment", "collection", "components", "population_contract_sha256", "method_sha256", "reference_provenance", "arms"}
    if set(export) != required or not set(export["arms"]) <= ARMS or not {"V2", "V3"} <= set(export["arms"]):
        raise ValueError("aggregate_export_contract")
    if (export["environment"] not in {"A", "B"} or not export["collection"]
            or not export["components"] or len(set(export["components"])) != len(export["components"])
            or export["reference_provenance"] not in {"INDEPENDENT_HUMAN", "OWNER_REVIEWED_EXPLORATORY", "AI_AUTHORED_DEVELOPMENT"}):
        raise ValueError("unresolved_population_metadata")
    for name in ("population_contract_sha256", "method_sha256"):
        value = export[name]
        if len(value) != 64 or any(c not in "0123456789abcdef" for c in value):
            raise ValueError("exact_contract_hash_required")
    distributions = []
    for counts in export["arms"].values():
        if set(counts) != {"matrix", "review_n", "applicable_n", "latency_ns"}:
            raise ValueError("missing_metric_counts")
        m = counts["matrix"]
        if (set(m) != set(LABELS) or any(set(row) != set(LABELS) for row in m.values())
                or any(type(v) is not int or v < 0 for row in m.values() for v in row.values())):
            raise ValueError("invalid_confusion_counts")
        distribution = tuple(sum(m[label].values()) for label in LABELS)
        total = sum(distribution)
        if not total or any(type(counts[k]) is not int or not 0 <= counts[k] <= total for k in ("review_n", "applicable_n")):
            raise ValueError("invalid_denominator")
        if counts["latency_ns"] is not None and (type(counts["latency_ns"]) is not int or counts["latency_ns"] < 0):
            raise ValueError("invalid_latency")
        distributions.append(distribution)
    if len(set(distributions)) != 1:
        raise ValueError("arms_not_same_reference_population")
    return distributions[0]


def score(counts):
    matrix = counts["matrix"]
    classes = {}
    for label in LABELS:
        true = sum(matrix[label].values())
        predicted = sum(matrix[row][label] for row in LABELS)
        tp = matrix[label][label]
        classes[label] = {"precision": tp/predicted if predicted else None,
                          "recall": tp/true if true else None,
                          "f1": 2*tp/(true+predicted) if true+predicted else 0.,
                          "reference_n": true, "predicted_n": predicted}
    n = sum(sum(row.values()) for row in matrix.values())
    non_supported = n - sum(matrix["supported"].values())
    false = sum(matrix[label]["supported"] for label in LABELS if label != "supported")
    return {"macro_f1": sum(r["f1"] for r in classes.values())/3, "by_class": classes,
            "false_support": {"numerator": false, "denominator": non_supported,
                              "value": false/non_supported if non_supported else None},
            "review_rate": counts["review_n"]/n, "applicability": counts["applicable_n"]/n,
            "n": n, "latency_ns": counts["latency_ns"]}


def compare(a, b):
    dist_a, dist_b = validate(a), validate(b)
    if a["environment"] != "A" or b["environment"] != "B":
        raise ValueError("ordered_A_B_required")
    if a["collection"] == b["collection"] or set(a["components"]) & set(b["components"]):
        raise ValueError("declared_source_or_component_overlap")
    for name in ("population_contract_sha256", "method_sha256", "reference_provenance"):
        if a[name] != b[name]:
            raise ValueError("incompatible_" + name)
    if a["arms"].keys() != b["arms"].keys():
        raise ValueError("unmatched_arms")
    values = {env: {arm: score(c) for arm,c in doc["arms"].items()} for env,doc in (("A",a),("B",b))}
    drops = {}
    for arm in a["arms"]:
        sa, sb = values["A"][arm], values["B"][arm]
        drops[arm] = {"macro_f1_A_minus_B": sa["macro_f1"]-sb["macro_f1"],
                      "per_class_f1_A_minus_B": {label: sa["by_class"][label]["f1"]-sb["by_class"][label]["f1"] for label in LABELS},
                      "supported_recall_A_minus_B": (sa["by_class"]["supported"]["recall"]-sb["by_class"]["supported"]["recall"]
                          if sa["by_class"]["supported"]["recall"] is not None and sb["by_class"]["supported"]["recall"] is not None else None),
                      "false_support_B_minus_A": (sb["false_support"]["value"]-sa["false_support"]["value"] if sa["false_support"]["value"] is not None and sb["false_support"]["value"] is not None else None),
                      "review_B_minus_A": sb["review_rate"]-sa["review_rate"],
                      "applicability_B_minus_A": sb["applicability"]-sa["applicability"]}
    return {"scope": "COUNT_ONLY_DECLARATIONS_NOT_AUTHENTICATED_NOT_CONFIRMATORY_RQ3",
            "heldout_execution_authorized": False, "independence_verified_by_tool": False,
            "scores": values, "drops": drops,
            "hybrid_robustness_advantage_V3_over_V2": drops["V2"]["macro_f1_A_minus_B"]-drops["V3"]["macro_f1_A_minus_B"],
            "relative_robustness_advantage_over_V2": {
                arm: drops["V2"]["macro_f1_A_minus_B"]-drops[arm]["macro_f1_A_minus_B"]
                for arm in ("V3", "V4-AAH") if arm in drops},
            "reference_distribution_A_B": [dist_a,dist_b],
            "composition_warning": "Matching construction/representation required; differing class mixes and source semantics may explain differences. Hash declarations are not evidence of independent collection."}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--a", type=Path, required=True)
    parser.add_argument("--b", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    a,b = (json.loads(p.read_text(encoding="utf-8-sig")) for p in (args.a,args.b))
    result = compare(a,b)
    result["input_sha256"] = {name: hashlib.sha256(path.read_bytes()).hexdigest() for name,path in (("A",args.a),("B",args.b))}
    with args.output.open("x",encoding="utf-8") as stream:
        json.dump(result,stream,indent=2)
        stream.write("\n")
    print("PASS count-export comparison; no payload read or held-out authorization")


if __name__ == "__main__":
    main()
