"""Operational reference-gated metrics; no changes to historical metric code."""
import math

LABELS = ("supported", "contradicted", "insufficient")


def wilson(numerator, denominator):
    if denominator == 0:
        return None
    z = 1.959963984540054
    p = numerator / denominator
    scale = 1 + z*z/denominator
    center = (p + z*z/(2*denominator))/scale
    margin = z*math.sqrt(p*(1-p)/denominator + z*z/(4*denominator**2))/scale
    return [max(0., center-margin), min(1., center+margin)]


def fraction(numerator, denominator):
    return {"numerator": numerator, "denominator": denominator,
        "value": numerator/denominator if denominator else None,
        "wilson95_pairwise_descriptive": wilson(numerator, denominator)}


def classification(references, predictions):
    if (not references or len(references) != len(predictions)
            or any(x not in LABELS for x in references)
            or any(x not in (*LABELS, "FAILED") for x in predictions)):
        raise ValueError("complete_human_references_and_original_denominator_required")
    matrix = [[sum(a == gold and b == pred for a, b in zip(references, predictions))
               for pred in (*LABELS, "FAILED")] for gold in LABELS]
    per_class = {}
    for index, label in enumerate(LABELS):
        tp = matrix[index][index]
        ngold = sum(matrix[index])
        npred = sum(row[index] for row in matrix)
        per_class[label] = {"precision": fraction(tp, npred), "recall": fraction(tp, ngold),
            "f1": 2*tp/(ngold+npred) if ngold+npred else None}
    f1s = [per_class[label]["f1"] for label in LABELS]
    return {"n": len(references), "class_order": list(LABELS),
        "prediction_columns": [*LABELS, "FAILED"], "confusion_matrix": matrix,
        "failed_predictions": predictions.count("FAILED"), "per_class": per_class,
        "macro_f1": sum(f1s)/3 if all(x is not None for x in f1s) else None,
        "false_support": fraction(sum(g != "supported" and p == "supported"
            for g, p in zip(references, predictions)), sum(g != "supported" for g in references)),
        "false_contradiction": fraction(sum(g != "contradicted" and p == "contradicted"
            for g, p in zip(references, predictions)), sum(g != "contradicted" for g in references)),
        "uncertainty_caveat": "PAIRWISE_DESCRIPTIVE_ONLY_WITHIN_INCIDENT_DEPENDENCE_NOT_GENERALIZATION_CI"}
