
"""Recheck sealed training and corpus pins; triage train-only near-duplicates."""
from argparse import ArgumentParser
from collections import Counter
from pathlib import Path

import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer

from course_final_rq1_experiment_v1 import SPLIT, SPLIT_PIN, corpus_contract
from course_final_rq1_train_v1 import training_data
from course_rq12_v1 import jsonl
from course_semantic_bench_v1 import file_from
from course_socbed_v1 import sha
from operational_readiness import file_pins, private_folder, write_new


def audit(out):
    rows, training = training_data()
    development = jsonl(file_from(SPLIT, SPLIT_PIN, "development-inputs.jsonl"))
    training.update(corpus_contract(rows, development))
    # Reproduce the declared lexical screening, without fitting a classifier or
    # inferring a label correction from lexical similarity or premise drift.
    vectors = TfidfVectorizer(analyzer="char_wb", ngram_range=(3, 5), min_df=2,
                              sublinear_tf=True).fit_transform([row["claim"] for row in rows])
    hits = np.triu((vectors @ vectors.T).toarray() >= .97, k=1)
    candidates = []
    for first, second in zip(*np.where(hits), strict=True):
        a, b = rows[first], rows[second]
        if a["label"] == b["label"]:
            continue
        same_evidence = (a.get("scope_id"), tuple(a["evidence_ids"])) == (
            b.get("scope_id"), tuple(b["evidence_ids"]))
        exact_claim = a["claim"].strip().casefold() == b["claim"].strip().casefold()
        same_premise = a["premise"] == b["premise"]
        status = ("identical_input_inconsistent_target" if exact_claim and same_premise and same_evidence
                  else "different_evidence_needs_source_adjudication" if not same_evidence
                  else "same_evidence_claim_or_representation_differs_needs_adjudication")
        candidates.append({"pair_ids": [a["pair_id"], b["pair_id"]], "exact_claim": exact_claim,
                           "same_evidence": same_evidence, "same_premise": same_premise, "status": status})
    write_new(out / "private-cases.json", candidates)
    write_new(out / "data-integrity.json", {
        "contract": training, "threshold": .97, "near_duplicates": int(hits.sum()),
        "different_label_pairs": len(candidates), "dispositions": dict(Counter(row["status"] for row in candidates)),
        "changed_rows": 0, "new_rows": 0, "training_run": False,
    })
    write_new(out / "manifest.json", {"script_sha256": sha(Path(__file__)), "files_sha256": file_pins(out)})


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True, type=Path)
    audit(private_folder(parser.parse_args().output))
