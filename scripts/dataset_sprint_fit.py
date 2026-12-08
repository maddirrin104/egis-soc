"""Fixed-budget, resumable development fits on the owner-bound D02 train snapshot."""
import argparse
from collections import Counter
import hashlib
from importlib.metadata import version
import json
from pathlib import Path
import platform
from tempfile import NamedTemporaryFile
import time

from fasttrack_verifier import (
    ADMISSION_PIN, BASE, D_PIN, LABELS, SEED, admitted_rows, head_rows, models,
    read, sha, text_input,
)
from operational_readiness import file_pins, private_folder, write_new

BUDGETS = (120, 300, 600, 1108)
BATCH_SIZE = 4


def fixed_subsets(rows):
    """Preserve the historical 120 IDs, then balance within the one declared lineage."""
    anchors = head_rows(rows)
    anchor_ids = {row["pair_id"] for row in anchors}
    if (len(rows) != BUDGETS[-1] or len(anchor_ids) != BUDGETS[0]
            or len({row["lineage_component"] for row in rows}) != 1):
        raise ValueError("UNEXPECTED_TRAIN_POPULATION")
    remaining = sorted(
        (row for row in rows if row["pair_id"] not in anchor_ids),
        key=lambda row: hashlib.sha256(f"{SEED}:{row['pair_id']}".encode()).hexdigest(),
    )
    balance_rank = Counter()
    ranked = []
    for row in remaining:
        label = row["label"]
        ranked.append((balance_rank[label], LABELS.index(label), row))
        balance_rank[label] += 1
    return anchors + [row for _, _, row in sorted(ranked, key=lambda item: item[:2])]


def save_exclusive(path, writer):
    """Expose only completed files; a crashed write leaves an unreferenced temp file."""
    with NamedTemporaryFile(dir=path.parent, prefix=".pending-", delete=False) as stream:
        temporary = Path(stream.name)
        writer(stream)
    temporary.rename(path)  # On the supported Windows host, refuses an existing target.


def run(output, resume=False):
    import joblib
    import numpy as np
    import psutil
    import torch
    from sklearn.feature_extraction.text import TfidfVectorizer
    from sklearn.linear_model import LogisticRegression
    from sklearn.metrics import log_loss
    from sklearn.pipeline import make_pipeline
    from threadpoolctl import threadpool_limits

    if resume:
        if (output.parent.resolve() != BASE.resolve() or output.is_symlink()
                or output.is_junction() or not output.is_dir()
                or (output / "manifest.json").exists()):
            raise ValueError("RESUME_REQUIRES_INCOMPLETE_PRIVATE_CHILD")
        folder = output.resolve()
    else:
        if output.parent.resolve() != BASE.resolve():
            raise ValueError("PRIVATE_DIRECT_CHILD_REQUIRED")
        folder = private_folder(output)

    rows = fixed_subsets(admitted_rows())
    verifier = models()
    backend = verifier.backend
    cache = folder / "embeddings"
    if cache.is_symlink() or cache.is_junction():
        raise ValueError("PRIVATE_CACHE_MUST_NOT_BE_LINKED")
    cache.mkdir(exist_ok=True)
    encoded = backend.tokenizer(
        [row["premise"] for row in rows], [row["claim"] for row in rows], truncation=False,
    )
    lengths = list(map(len, encoded["input_ids"]))
    if max(lengths) > backend.spec.context_cap:
        raise ValueError("HEAD_INPUT_OVER_BUDGET_NO_TRUNCATION")
    plan = {
        "version": "dataset-sprint-d02-fixed-cls-v1",
        "dataset_manifest_sha256": D_PIN, "admission_manifest_sha256": ADMISSION_PIN,
        "seed": SEED, "encoder": backend.spec.model_id, "revision": backend.spec.revision,
        "source_pins": {path.name: sha(path) for path in (
            Path(__file__), Path(__file__).with_name("fasttrack_verifier.py"))},
        "dependencies": {name: version(name) for name in (
            "numpy", "scikit-learn", "torch", "transformers", "joblib")},
        "python": platform.python_version(), "torch_threads": torch.get_num_threads(),
        "cuda_available": torch.cuda.is_available(), "physical_memory_bytes": psutil.virtual_memory().total,
        "representation": "frozen_compact_v1", "embedding": "frozen_final_layer_CLS_float32",
        "batch_size": BATCH_SIZE, "max_observed_tokens": max(lengths),
        "tfidf": {"ngram_range": [1, 2], "token_pattern": r"(?u)\b\w+\b"},
        "logistic": {"max_iter": 1000, "C": 1.0, "solver": "lbfgs"},
        "budgets": list(BUDGETS), "ordered_pair_ids": [row["pair_id"] for row in rows],
        "class_counts": {str(n): dict(Counter(row["label"] for row in rows[:n])) for n in BUDGETS},
        "lineage_components": 1, "validation": None, "selection": "NONE_FIXED_PREDECLARED_FIT",
    }
    plan_path = folder / "training-plan.json"
    if plan_path.exists():
        if read(plan_path) != plan:
            raise ValueError("RESUME_PLAN_DRIFT")
    else:
        write_new(plan_path, plan)
    plan_hash = sha(plan_path)
    labels = [row["label"] for row in rows]
    vectors = {}
    batch_receipts = {}
    started = time.perf_counter()
    with threadpool_limits(limits=4, user_api="blas"):
        baseline_path = folder / "tfidf-lr.joblib"
        if not baseline_path.exists():
            baseline = make_pipeline(
                TfidfVectorizer(ngram_range=(1, 2), token_pattern=plan["tfidf"]["token_pattern"]),
                LogisticRegression(max_iter=1000, random_state=SEED),
            )
            baseline.fit([text_input(row) for row in rows], labels)
            save_exclusive(baseline_path, lambda stream: joblib.dump(baseline, stream))
            print(f"TF-IDF/LR: fitted {len(rows)} rows in {time.perf_counter()-started:.2f} s", flush=True)

        fit_results = {}
        previous_budget = 0
        for budget in BUDGETS:
            # Batch nearby lengths inside each wave; the ordered prefix stays fixed.
            indexes = sorted(range(previous_budget, budget), key=lengths.__getitem__)
            wave_started = time.perf_counter()
            for offset in range(0, len(indexes), BATCH_SIZE):
                group = indexes[offset:offset + BATCH_SIZE]
                key = hashlib.sha256(json.dumps([plan_hash, group]).encode()).hexdigest()
                path = cache / f"{key}.npz"
                if path.exists():
                    if path.is_symlink() or path.is_junction():
                        raise ValueError("LINKED_EMBEDDING")
                    with np.load(path, allow_pickle=False) as entry:
                        batch_vectors = entry["vectors"]
                        expected = hashlib.sha256(batch_vectors.tobytes()).hexdigest()
                        if entry["key"].item() != key or entry["sha256"].item() != expected:
                            raise ValueError("EMBEDDING_CACHE_DRIFT")
                else:
                    features = [{name: values[index] for name, values in encoded.items()} for index in group]
                    batch = backend.tokenizer.pad(features, return_tensors="pt", padding=True)
                    with torch.inference_mode():
                        batch_vectors = backend.model.base_model(**batch).last_hidden_state[:, 0, :].numpy()
                    digest = hashlib.sha256(batch_vectors.tobytes()).hexdigest()
                    save_exclusive(path, lambda stream: np.savez(
                        stream, vectors=batch_vectors, key=key, sha256=digest))
                if (batch_vectors.shape != (len(group), backend.model.config.hidden_size)
                        or batch_vectors.dtype != np.float32 or not np.isfinite(batch_vectors).all()):
                    raise ValueError("INVALID_EMBEDDING_BATCH")
                vectors.update(zip(group, batch_vectors, strict=True))
                batch_receipts[key] = group
                if (offset // BATCH_SIZE + 1) % 10 == 0:
                    print(f"Frozen embeddings: {len(vectors)}/{len(rows)}", flush=True)

            model_path = folder / f"modernbert-cls-lr-{budget}.joblib"
            X = np.stack([vectors[index] for index in range(budget)])
            fit_started = time.perf_counter()
            head = LogisticRegression(max_iter=1000, random_state=SEED).fit(X, labels[:budget])
            fit_seconds = time.perf_counter() - fit_started
            if not model_path.exists():
                save_exclusive(model_path, lambda stream: joblib.dump(head, stream))
            elif sha(model_path) != hashlib.sha256(serialized_head(head)).hexdigest():
                raise ValueError("RESUMED_CHECKPOINT_DRIFT")
            fit_results[str(budget)] = {
                "fit_seconds": fit_seconds,
                "wave_seconds_this_invocation": time.perf_counter() - wave_started,
                "train_log_loss": log_loss(labels[:budget], head.predict_proba(X), labels=head.classes_),
                "solver_iterations": int(head.n_iter_.max()),
            }
            previous_budget = budget
            print(f"Saved development head: {budget} pairs", flush=True)

    result = {
        "heads": fit_results, "cached_batches": len(batch_receipts),
        "training_plan_sha256": plan_hash, "validation_metrics": None,
        "peak_worker_wset_bytes": getattr(psutil.Process().memory_info(), "peak_wset", None),
        "wall_seconds_this_invocation": time.perf_counter() - started, "candidate_promoted": False,
    }
    write_new(folder / "embedding-index.json", batch_receipts)
    write_new(folder / "training-result.json", result)
    write_new(folder / "manifest.json", {"files_sha256": {
        name: digest for name, digest in file_pins(folder).items() if ".pending-" not in name}})
    return result


def serialized_head(head):
    from io import BytesIO
    import joblib

    stream = BytesIO()
    joblib.dump(head, stream)
    return stream.getvalue()


if __name__ == "__main__":
    from phase4_development_replay import check_development_custody

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--resume", action="store_true")
    args = parser.parse_args()
    check_development_custody()
    print(json.dumps(run(args.output, args.resume), allow_nan=False))
