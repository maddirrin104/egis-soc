"""Train-only lexical shortcut control and source-blind overlap audit."""
from argparse import ArgumentParser
from collections import Counter
from pathlib import Path
from time import perf_counter

from course_final_rq1_experiment_v1 import BASE, LOCK, LOCK_PIN, SPLIT, SPLIT_PIN, refs_from
from course_final_rq1_train_v1 import SEED, training_data
from course_semantic_bench_v1 import immutable_requests, metrics_for
from course_socbed_v1 import pinned, sha
from operational_readiness import file_pins, private_folder, write_new

SIMILARITY = .97


def audit(out):
    import numpy as np
    from sklearn.feature_extraction.text import TfidfVectorizer
    from sklearn.linear_model import LogisticRegression
    from threadpoolctl import threadpool_limits

    pinned(LOCK, LOCK_PIN)
    rows, data = training_data()
    requests, incoming = immutable_requests(SPLIT, SPLIT_PIN, "development")
    train_claims = [row["claim"] for row in rows]
    dev_claims = [request.pair.claim for request in requests.values()]
    y = np.array([row["label"] for row in rows])
    started = perf_counter()
    with threadpool_limits(4):
        vectorizer = TfidfVectorizer(analyzer="char_wb", ngram_range=(3, 5), min_df=2, sublinear_tf=True)
        train = vectorizer.fit_transform(train_claims)
        dev = vectorizer.transform(dev_claims)
        inside = (train @ train.T).toarray()
        np.fill_diagonal(inside, 0.)
        first, second = np.where(np.triu(inside >= SIMILARITY, k=1))
        across = (dev @ train.T).toarray()
        feature_suppression = Counter(
            "zero_features" if count == 0 else "nonempty" for count in dev.getnnz(axis=1))
        fit = LogisticRegression(C=.3, class_weight="balanced", max_iter=1000, random_state=SEED)
        fit.fit(train, y)
        predictions = fit.predict(dev)
    diagram = {key: {"arms": {"claim-only": observed}}
               for key, observed in zip(requests, predictions.tolist(), strict=True)}
    weights = out / "claim-only-lr.npz"
    with weights.open("xb") as stream:
        np.savez(stream, idf=vectorizer.idf_, weights=fit.coef_, bias=fit.intercept_, labels=fit.classes_)
    # Derived vocabulary may disclose training content; keep it in private custody.
    write_new(out / "claim-only-vocabulary.json", vectorizer.vocabulary_)
    write_new(out / "shortcut-audit.json", {
        "data": data, "dev_pin": SPLIT_PIN, "dev_rows": len(incoming),
        "near_duplicate_method": "train-fitted char 3–5 TF-IDF cosine; lexical similarity only",
        "near_duplicate_threshold": SIMILARITY, "train_near_duplicate_pairs": len(first),
        "train_near_duplicate_pairs_with_different_targets": int(np.sum(y[first] != y[second])),
        "dev_with_near_duplicate_train_claim": int(np.sum(np.max(across, axis=1) >= SIMILARITY)),
        "maximum_dev_to_train_claim_cosine": float(across.max()),
        "dev_feature_availability": dict(feature_suppression),
        "claim_only_control": metrics_for(diagram, refs_from("development")),
        "control_is_not_candidate": True, "training_rows": len(rows), "fit_fields": ["claim", "label target"],
        "weights_sha256": sha(weights), "seed": SEED, "wall_seconds": perf_counter() - started,
        "source_sha256": sha(Path(__file__)), "fit_labels_from_development": False,
    })
    write_new(out / "manifest.json", {"files_sha256": file_pins(out)})
    print("Actual lexical control fit; rows", len(rows), "near-duplicate pairs", len(first), flush=True)


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    if not args.output.resolve().is_relative_to(BASE.resolve()):
        parser.error("output must be private")
    audit(private_folder(args.output))

