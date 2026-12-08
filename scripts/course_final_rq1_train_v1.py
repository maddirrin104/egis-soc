"""Fit lightweight heads to the original sealed 1,335 training pairs, never evaluation."""
from argparse import ArgumentParser
from collections import Counter
import os
from pathlib import Path
from time import perf_counter

from course_opt_generate_v1 import BASE
from course_rq12_v1 import jsonl
from course_semantic_bench_v1 import file_from
from course_semantic_dataset_v1 import TRAINING, TRAINING_PIN
from course_socbed_v1 import read, sha
from egis_soc.course_final_rq1_model_v1 import CONTRACT, PairFeatures, columns
from egis_soc.pds01.d03_review_runtime import ENCODER, REVISION
from fasttrack_verifier import models
from operational_readiness import MemoryProbe, file_pins, private_folder, write_new

SEED = 31
HEADS = (("nli-logits", 0.3), ("cls", 0.03), ("paired", 0.03))
CACHED_HEADS = (("cls", 0.03), ("cls-shrunk", 0.003))
COUNTS = {"supported": 528, "contradicted": 451, "insufficient": 356}


def training_data():
    manifest = TRAINING / "manifest.json"
    config = read(file_from(TRAINING, TRAINING_PIN, "training-config.json"))
    pairs = file_from(TRAINING, TRAINING_PIN, "training-pairs.jsonl")
    rows = jsonl(pairs)
    if (len(rows) != 1335 or Counter(r["label"] for r in rows) != COUNTS
            or len({r["pair_id"] for r in rows}) != len(rows)
            or any(r["partition"] != "train" or r["parent_partition"] != "train"
                   or r["evaluation_gold"] is not False or not r["evidence_ids"]
                   or not (r.get("source_manifest_sha256") or r.get("membership_sha256")) or not r.get("provenance")
                   or not r["claim"] or not r["premise"] for r in rows)
            or (config["encoder"], config["revision"], config["training_pairs_sha256"])
            != (ENCODER, REVISION, sha(pairs))):
        raise ValueError("sealed_training_population_mismatch")
    return rows, {"manifest_sha256": sha(manifest), "pairs_sha256": sha(pairs), "count": len(rows),
                  "class_counts": COUNTS, "independent_training_groups": None,
                  "recorded_lineage_components": dict(Counter(r["lineage_component"] for r in rows)),
                  "rows_with_source_scope": sum(bool(r.get("scope_id")) for r in rows),
                  "source_scope_count": len({r["scope_id"] for r in rows if r.get("scope_id")}),
                  "dataset_expansion": False, "fit_fields": ["premise", "claim", "label target only"]}


def fit(output, *, reuse_cls=False):
    import numpy as np
    import torch
    from sklearn.linear_model import LogisticRegression
    from sklearn.preprocessing import StandardScaler
    from threadpoolctl import threadpool_limits
    import sklearn
    import transformers

    started = perf_counter()
    rows, contract = training_data()
    cache = output.parent / ("training-cls-features-v1" if reuse_cls else "training-features-v1")
    if not cache.exists():
        private_folder(cache)
    vector_file = cache / "vectors.npy"
    input_pin = cache / "features.json"
    source = Path("src/egis_soc/course_final_rq1_model_v1.py")
    feature_pin = {"contract": CONTRACT, "training_pairs_sha256": contract["pairs_sha256"],
                   "encoder": ENCODER, "revision": REVISION, "source_sha256": sha(source),
                   "feature_extraction": "pinned_historical_cls_plus_actual_delta" if reuse_cls else "actual_all_pairs"}
    with MemoryProbe() as memory:
        if input_pin.exists():
            cached = read(input_pin)
            if (any(cached[key] != value for key, value in feature_pin.items())
                    or not vector_file.exists() or sha(vector_file) != cached["vectors_sha256"]):
                raise ValueError("training_feature_cache_pin_mismatch")
            vectors = np.load(vector_file, allow_pickle=False)
            feature_seconds = cached["feature_seconds"]
            max_token_count = cached["maximum_training_input_tokens"]
        else:
            if vector_file.exists():
                raise ValueError("unsealed_training_features_choose_new_namespace")
            before = perf_counter()
            backend = models().backend
            torch.set_num_threads(8)
            extractor = PairFeatures(backend)
            parent = {}
            fresh = rows
            if reuse_cls:
                from course_train_v1 import D03, D03_PAIRS, old_vectors
                from course_socbed_v1 import pinned

                original = jsonl(pinned(D03 / "expanded-train/pairs.jsonl", D03_PAIRS))
                if original != rows[:len(original)] or len(original) != 1134:
                    raise ValueError("historical_frozen_cls_roster_mismatch")
                parent, _ = old_vectors(original)
                fresh = rows[len(original):]
            pairs = [(r["premise"], r["claim"]) for r in fresh]
            blocks, lengths = [], []
            for start in range(0, len(fresh), 24):
                block, counts = extractor.extract(pairs[start:start + 24], cls_only=reuse_cls)
                blocks.append(block)
                lengths.extend(counts)
                print(f"training encoded {len(lengths)}/{len(fresh)} fresh examples", flush=True)
            if parent:
                blocks.insert(0, np.stack([parent[r["pair_id"]] for r in rows[:len(parent)]]))
            vectors = np.concatenate(blocks)
            feature_seconds = perf_counter() - before
            max_token_count = max(max(lengths), max(r["input_tokens"] for r in rows))
            if not np.isfinite(vectors).all():
                raise ValueError("training_representation_over_budget_or_invalid")
            with vector_file.open("xb") as stream:
                np.save(stream, vectors, allow_pickle=False)
            write_new(input_pin, {**feature_pin, "vectors_sha256": sha(vector_file),
                                  "feature_seconds": feature_seconds,
                                  "maximum_training_input_tokens": max_token_count})
        if vectors.shape != (len(rows), 768 if reuse_cls else 1539) or not np.isfinite(vectors).all():
            raise ValueError("training_feature_shape_mismatch")
        y = [r["label"] for r in rows]
        results = {}
        for name, rate in CACHED_HEADS if reuse_cls else HEADS:
            before = perf_counter()
            with threadpool_limits(4):
                values = vectors[:, columns(name)]
                scaler = StandardScaler().fit(values)
                estimator = LogisticRegression(C=rate, class_weight="balanced", solver="lbfgs",
                                               max_iter=1000, random_state=SEED)
                estimator.fit(scaler.transform(values), y)
            artifact = output / f"{name}.npz"
            with artifact.open("xb") as stream:
                np.savez(stream, contract=CONTRACT, features=name, labels=estimator.classes_,
                         center=scaler.mean_, scale=scaler.scale_, weights=estimator.coef_,
                         bias=estimator.intercept_)
            results[name] = {"C": rate, "class_weight": "balanced", "iterations": estimator.n_iter_.tolist(),
                             "fit_seconds": perf_counter() - before, "artifact_sha256": sha(artifact)}
    write_new(output / "training-receipt.json", {
        **contract, **feature_pin, "actual_heads_fitted": results, "weights_frozen": True,
        "fixture_rows_in_fit": 0, "feature_seconds": feature_seconds, "max_input_tokens": max_token_count,
        "fresh_training_vectors": 201 if reuse_cls else len(rows),
        "pinned_training_vectors_reused": 1134 if reuse_cls else 0,
        "wall_seconds": perf_counter() - started, "memory": memory.record, "seed": SEED,
        "runtime": {"torch": str(torch.__version__), "transformers": transformers.__version__,
                    "numpy": np.__version__, "sklearn": sklearn.__version__, "device": "cpu",
                    "cuda_available": torch.cuda.is_available(), "threads": torch.get_num_threads(),
                    "logical_cpus": os.cpu_count()},
    })
    write_new(output / "manifest.json", {"files_sha256": file_pins(output)})


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--reuse-cls", action="store_true")
    args = parser.parse_args()
    if not args.output.resolve().is_relative_to(BASE):
        raise ValueError("private_output_required")
    fit(private_folder(args.output), reuse_cls=args.reuse_cls)


if __name__ == "__main__":
    main()
