"""Audit fixed development training data and fit resumable paired-feature challengers."""
from argparse import ArgumentParser
from collections import Counter, defaultdict
import hashlib
import json
import os
from pathlib import Path
import re
from tempfile import NamedTemporaryFile
from time import perf_counter

from course_final_rq1_train_v1 import BASE, HEADS, SEED, training_data
from course_socbed_v1 import pinned, read, sha
from egis_soc.course_final_rq1_model_v1 import CAP, CONTRACT, PairFeatures, WIDTH, columns
from egis_soc.course_semantic_verifier_v1 import LABELS
from egis_soc.pds01.d03_review_runtime import ENCODER, REVISION
from fasttrack_verifier import models
from operational_readiness import MemoryProbe, file_pins, private_folder, write_new

OLD = BASE / "course-final-rq1-v1-20261207-01" / "training-cls-features-v1"
SOURCE = Path(__file__)
BATCH_SIZE = 12
CHUNK_SIZE = 48
THREADS = 6
TOLERANCE = 1e-4


def audit_rows(rows):
    exact = defaultdict(set)
    claim_counts = Counter()
    templates = Counter()
    key_counts = Counter()
    lengths = []
    for row in rows:
        claim, premise = row["claim"], row["premise"]
        if not all(isinstance(item, str) and item.strip() for item in (claim, premise)):
            raise ValueError("empty_or_nontext_train_pair")
        key = (premise, claim)
        key_counts[key] += 1
        exact[key].add(row["label"])
        claim_counts[" ".join(claim.casefold().split())] += 1
        templates[re.sub(r'"[^"]*"|\d+', "#", " ".join(claim.casefold().split()))] += 1
        lengths.append(row["input_tokens"])
    return {
        "exact_input_duplicate_rows": len(rows) - len(exact),
        "conflicting_exact_input_groups": sum(len(labels) > 1 for labels in exact.values()),
        "conflicting_exact_input_rows": sum(key_counts[key] for key, labels in exact.items() if len(labels) > 1),
        "normalized_claim_duplicate_rows": len(rows) - len(claim_counts),
        "template_signatures": len(templates),
        "largest_template_group": max(templates.values()),
        "recorded_token_count": {"minimum": min(lengths), "maximum": max(lengths)},
        "eligible_training_rows_unchanged": True,
        "limitations": ["Exact identity audit does not measure semantic duplicates or label accuracy.",
                        "No independent human annotation or verified independent train groups."],
    }


def atomic_npz(path, **fields):
    import numpy as np

    with NamedTemporaryFile(dir=path.parent, suffix=".tmp", delete=False) as stream:
        tmp = Path(stream.name)
        try:
            np.savez(stream, **fields)
            stream.flush()
            os.fsync(stream.fileno())
        finally:
            stream.close()
    try:
        # Create-only atomic publication: a partial temporary file is not a chunk.
        os.link(tmp, path)
    finally:
        tmp.unlink()


def vector_hash(vectors):
    return hashlib.sha256(vectors.tobytes(order="C")).hexdigest()


def load_chunk(file, plan_pin, indices):
    import numpy as np

    with np.load(file, allow_pickle=False) as pack:
        vectors = pack["vectors"]
        if (str(pack["plan_sha256"]) != plan_pin or pack["indices"].tolist() != indices
                or vectors.shape != (len(indices), 2 * WIDTH + 3) or vectors.dtype != np.float32
                or not np.isfinite(vectors).all() or str(pack["vector_sha256"]) != vector_hash(vectors)):
            raise ValueError("unverified_training_feature_chunk")
    return vectors


def parity(rows, extractor):
    import numpy as np
    import torch

    metadata = read(OLD / "features.json")
    old_file = pinned(OLD / "vectors.npy", metadata["vectors_sha256"])
    old = np.load(old_file, allow_pickle=False, mmap_mode="r")
    if old.shape != (len(rows), WIDTH):
        raise ValueError("historical_feature_shape_mismatch")
    probe_indices = tuple(round(i * (len(rows) - 1) / 11) for i in range(12))
    pairs = [(rows[i]["premise"], rows[i]["claim"]) for i in probe_indices]
    fresh, tokens = extractor.extract(pairs)
    singles, _ = extractor.extract(pairs, batch_size=1, cls_only=True)
    cls = fresh[:, :WIDTH]
    old_delta = float(np.max(np.abs(old[list(probe_indices)] - cls)))
    batch_delta = float(np.max(np.abs(singles - cls)))
    scores = np.empty((len(pairs), 3), dtype=np.float32)
    for index, (premise, claim) in enumerate(pairs):
        batch = extractor.backend.tokenizer(premise, claim, return_tensors="pt", truncation=False)
        with torch.inference_mode():
            model_logits = extractor.backend.model(**batch).logits[0]
        scores[index] = [model_logits[next(k for k, v in extractor.backend.mapping.items() if v == label)]
                         for label in LABELS]
    logits_delta = float(np.max(np.abs(scores - fresh[:, 2 * WIDTH:])))
    receipt = {
        "scope": "12 fixed positional probes from the original train roster only",
        "probe_indices": probe_indices, "token_lengths": tokens,
        "old_cls_sha256": sha(old_file), "old_cls_to_fresh_max_abs": old_delta,
        "singleton_cls_to_batched_max_abs": batch_delta, "direct_logits_to_paired_max_abs": logits_delta,
        "tolerance_abs": TOLERANCE, "historical_cache_parity": old_delta <= TOLERANCE,
        "fresh_feature_parity": max(batch_delta, logits_delta) <= TOLERANCE,
        "old_vectors_reused_in_training": 0,
    }
    return receipt


def run(out, stop_after_chunks):
    import numpy as np
    import sklearn
    import torch
    import transformers
    from sklearn.linear_model import LogisticRegression
    from sklearn.preprocessing import StandardScaler
    from threadpoolctl import threadpool_limits

    rows, contract = training_data()
    if out.exists():
        if any(path.is_symlink() or path.is_junction() for path in (out, *out.parents)):
            raise PermissionError("linked_training_directory")
        if (out / "manifest.json").exists():
            raise FileExistsError("training_is_already_sealed")
    else:
        private_folder(out)
    audit_file = out / "data-audit.json"
    audit = {**contract, **audit_rows(rows)}
    if not audit_file.exists():
        write_new(audit_file, audit)
    elif read(audit_file) != audit:
        raise ValueError("training_audit_drift")
    started = perf_counter()
    with MemoryProbe() as memory:
        backend = models().backend
        torch.set_num_threads(THREADS)
        extractor = PairFeatures(backend)
        pairs = [(row["premise"], row["claim"]) for row in rows]
        lengths = [len(token_ids) for token_ids in backend.tokenizer(
            [premise for premise, _ in pairs], [claim for _, claim in pairs], truncation=False)["input_ids"]]
        if max(lengths) > CAP:
            raise ValueError("fixed_training_row_exceeds_model_context")
        plan = {
            "feature_contract": CONTRACT, "revision": REVISION, "encoder": ENCODER, "cap": CAP,
            "label_order": list(LABELS), "dataset_sha256": contract["pairs_sha256"],
            "code_sha256": sha(SOURCE), "feature_source_sha256": sha(Path("src/egis_soc/course_final_rq1_model_v1.py")),
            "batch_size": BATCH_SIZE, "chunk_size": CHUNK_SIZE, "threads": THREADS,
            "token_lengths": lengths, "dtype": "float32", "runtime": {
                "torch": str(torch.__version__), "transformers": transformers.__version__,
                "numpy": np.__version__, "sklearn": sklearn.__version__, "cuda": torch.cuda.is_available()},
        }
        plan_file = out / "plan.json"
        if not plan_file.exists():
            write_new(plan_file, plan)
        elif read(plan_file) != plan:
            raise ValueError("training_plan_drift")
        plan_pin = sha(plan_file)
        parity_file = out / "parity.json"
        if not parity_file.exists():
            write_new(parity_file, parity(rows, extractor))
        if not read(parity_file)["fresh_feature_parity"]:
            raise ValueError("fresh_feature_parity_failed")
        order = sorted(range(len(rows)), key=lengths.__getitem__)
        vectors = np.empty((len(rows), 2 * WIDTH + 3), dtype=np.float32)
        started_chunks = 0
        for offset in range(0, len(order), CHUNK_SIZE):
            indices = order[offset:offset + CHUNK_SIZE]
            file = out / f"features-{offset:04d}.npz"
            if file.exists():
                block = load_chunk(file, plan_pin, indices)
            else:
                if stop_after_chunks is not None and started_chunks >= stop_after_chunks:
                    print(f"Checkpoint: {offset}/{len(rows)} rows verified.", flush=True)
                    return
                tick = perf_counter()
                block, counts = extractor.extract([pairs[i] for i in indices], batch_size=BATCH_SIZE)
                if counts != [lengths[i] for i in indices] or not np.isfinite(block).all():
                    raise ValueError("training_feature_contract_drift")
                atomic_npz(file, plan_sha256=plan_pin, indices=indices, vectors=block,
                           vector_sha256=vector_hash(block), seconds=perf_counter() - tick)
                started_chunks += 1
            vectors[indices] = block
            print(f"Feature rows verified: {offset + len(indices)}/{len(rows)}", flush=True)
        labels = [row["label"] for row in rows]
        results = {}
        for name, c in (*HEADS, ("paired-shrink", .003)):
            feature_name = "paired" if name == "paired-shrink" else name
            file = out / f"{name}.npz"
            with threadpool_limits(THREADS):
                data = vectors[:, columns(feature_name)]
                tick = perf_counter()
                scaler = StandardScaler().fit(data)
                ready = scaler.transform(data)
                fit = LogisticRegression(C=c, class_weight="balanced", max_iter=1000, random_state=SEED)
                fit.fit(ready, labels)
                fit_seconds = perf_counter() - tick
            if not file.exists():
                atomic_npz(file, contract=CONTRACT, features=feature_name, labels=fit.classes_,
                           center=scaler.mean_, scale=scaler.scale_, weights=fit.coef_, bias=fit.intercept_)
            else:
                with np.load(file, allow_pickle=False) as existing:
                    if not (str(existing["contract"]) == CONTRACT and str(existing["features"]) == feature_name
                            and np.array_equal(existing["labels"], fit.classes_)
                            and np.array_equal(existing["center"], scaler.mean_)
                            and np.array_equal(existing["scale"], scaler.scale_)
                            and np.array_equal(existing["weights"], fit.coef_)
                            and np.array_equal(existing["bias"], fit.intercept_)):
                        raise ValueError("resumed_head_does_not_match_refit")
            results[name] = {"C": c, "iterations": fit.n_iter_.tolist(), "fit_seconds": fit_seconds,
                             "features": feature_name, "sha256": sha(file)}
    receipt = {"actual_heads_fitted": results, "training_rows": len(rows), "plan_sha256": plan_pin,
               "fresh_features": len(rows), "historical_vectors_reused": 0, "fixture_rows_in_fit": 0,
               "seed": SEED, "encoder_frozen": True, "scaler_fit_scope": "fixed train only",
               "wall_seconds_last_invocation": perf_counter() - started, "memory": memory.record}
    write_new(out / "training-receipt.json", receipt)
    write_new(out / "manifest.json", {"files_sha256": file_pins(out)})
    print("Actual training complete:", ", ".join(results), flush=True)


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--stop-after-chunks", type=int)
    args = parser.parse_args()
    out = args.output.resolve()
    if out == BASE.resolve() or not out.is_relative_to(BASE.resolve()):
        raise PermissionError("private_output_required")
    if args.stop_after_chunks is not None and args.stop_after_chunks < 1:
        parser.error("chunk limit must be positive")
    run(out, args.stop_after_chunks)


if __name__ == "__main__":
    main()

