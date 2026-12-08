"""Expand authorized TRAIN_ONLY supervision, then fit fixed CLS and lexical heads."""
import argparse
import hashlib
from collections import Counter, defaultdict
from importlib.metadata import version
import json
from pathlib import Path
import re
from time import perf_counter

from course_socbed_v1 import PROVENANCE, digest, pinned, read, sha, write_jsonl
from dataset_d_complete import BATCH, exclusions
from egis_soc.dataset_v2 import json_bytes
from egis_soc.dataset_d import LABELS, adjudicate, compact, equivalent, literal, render_claim
from egis_soc.pds01.d03_review_runtime import FIT_MANIFEST
from fasttrack_verifier import ADMISSION, BASE, CASES, CASE_PIN, SEED, features, models, text_input
from operational_readiness import file_pins, private_folder, write_new

D03 = BASE / "existing-data-reliability-20261206-01"
D03_PAIRS = "3b1bcf58c575b278713ec90dabe80dc897af60b1df85645365b6fcd9db13dbd0"
AUTH = "36d0411ebb1540a6fa9ea811507d2f2ebae9cab02cfd9cc4380976e5ab66d83f"
INGEST = "824c7619d99bcbaae65e4e3de21910085af7769b0d1b60667a3606b86f5ae886"
FIELDS = ("Initiated", "Protocol", "LogonType", "Status", "SubStatus", "AuthenticationPackageName",
          "LogonProcessName", "Image", "ParentImage", "ImageLoaded", "EventType", "ResultCode",
          "TokenElevationType", "MandatoryLabel", "Signed", "SignatureStatus")
CAP = 36


def jsonl(path):
    with path.open("rb") as stream:
        return [json.loads(row) for row in stream]


def scope_rows():
    admission = read(pinned(ADMISSION / "manifest.json", AUTH))
    roster = read(pinned(ADMISSION / "admission.json", admission["files_sha256"]["admission.json"]))
    ingest = BASE / "dataset-v2-ingest-20261204-02"
    hashes = read(pinned(ingest / "manifest.json", INGEST))["files_sha256"]
    for scope in roster["rows"]:
        if scope["admission"] != "ADMITTED_RESTRICTED_LOCAL_TRAIN_ONLY":
            continue
        source = scope["candidate_id"]
        if not re.fullmatch(r"V2-(?:EV-[1-8]|SP-[0-9]{2})", source):
            raise ValueError("unrecognized authorized scope")
        member = BATCH / f"{source}-membership.json"
        ids = set(read(pinned(member, scope["membership_sha256"]))["include_evidence_ids"])
        relative = f"{source}/events.jsonl"
        events = [e for e in jsonl(pinned(ingest / relative, hashes[relative])) if e["evidence_id"] in ids]
        if len(events) != len(ids) or {e["evidence_id"] for e in events} != ids or any(
                e["source_sha256"] != scope["source_sha256"] for e in events):
            raise ValueError("authorized evidence membership changed")
        yield scope, events


def usable(value):
    return isinstance(value, (str, int, bool)) and str(value).strip() not in ("", "-", "N/A", "NULL")


def make_rows(parent, tokenizer):
    from sklearn.feature_extraction.text import HashingVectorizer

    history = read(pinned(CASES / "manifest.json", CASE_PIN))
    historical = read(pinned(CASES / "label-free-inputs.json",
                             history["files_sha256"]["label-free-inputs.json"]))
    blocked = exclusions() | {i for r in parent + historical for i in r.get("evidence_ids", [])}
    raw_seen = {p["raw_sha256"] for row in parent for p in row["provenance"]}
    canonical = lambda value: " ".join(value.casefold().split())
    seen = {canonical(row["claim"]) for row in parent + historical}
    labels, mechanisms, reasons = Counter(), Counter(), Counter()
    selected = []
    for scope, events in scope_rows():
        sources = defaultdict(set)
        coords = Counter((e["host"], e["event_id"], e["timestamp_utc"]) for e in events)
        for event in events:
            for key in FIELDS:
                value = event["event_data"].get(key)
                if usable(value):
                    sources[(event["provider"], event["event_id"], key)].add(str(value))
                    sources[(event["provider"], None, key)].add(str(value))
        quota = Counter()
        for event in sorted(events, key=lambda e: digest([SEED, e["evidence_id"]])):
            if sum(quota.values()) >= CAP:
                break
            if (event["evidence_id"] in blocked or event["raw_sha256"] in raw_seen
                    or coords[(event["host"], event["event_id"], event["timestamp_utc"])] != 1):
                continue
            order = sorted(LABELS, key=lambda label: (quota[label], labels[label], label))
            candidates = []
            for key in FIELDS:
                actual = event["event_data"].get(key)
                alternatives = sorted(sources[(event["provider"], event["event_id"], key)])
                if usable(actual):
                    candidates.append(("supported", key, str(actual)))
                    other = next((v for v in alternatives if not equivalent(key, actual, v)), None)
                    if other is not None:
                        candidates.append(("contradicted", key, other))
                elif key not in event["event_data"] and alternatives:
                    candidates.append(("insufficient", key, alternatives[0]))
            for label, key, value in sorted(candidates, key=lambda c: (
                    order.index(c[0]), mechanisms[(c[0], c[1])], FIELDS.index(c[1]))):
                try:
                    literal(value)
                    proof = {"kind": "field", "a": event, "field": key,
                             "asserted": value, "style": mechanisms[(label, key)] % 4}
                    claim = render_claim(proof)
                    if canonical(claim) in seen or adjudicate(proof, [event]) != label:
                        continue
                    premise = compact([event])
                    tokens = len(tokenizer(premise, claim, truncation=False)["input_ids"])
                    if tokens > 2048:
                        reasons["OVER_BUDGET_NO_TRUNCATION"] += 1
                        continue
                except (ValueError, TypeError):
                    reasons["UNSAFE_OR_UNBOUND_LITERAL"] += 1
                    continue
                selected.append({
                    "pair_id": "COURSE-TRAIN-" + digest([event["evidence_id"], claim])[:24],
                    "scope_id": scope["candidate_id"], "source_collection": scope["repository"],
                    "lineage_component": "DEVELOPMENT_UNRESOLVED_ALL", "partition": "train",
                    "parent_partition": "train", "claim_type": key, "claim": claim, "premise": premise,
                    "label": label, "evidence_ids": [event["evidence_id"]],
                    "annotation_source": "RULE_DERIVED", "reference_provenance": PROVENANCE,
                    "evaluation_gold": False, "review_status": "AUTHORIZED_TRAINING_INPUT",
                    "representation": "frozen_compact_v1", "input_tokens": tokens,
                    "annotation_rationale": {
                        "supported": "Exact value in the bound source record.",
                        "contradicted": "A different explicit value in that bound source field.",
                        "insufficient": "The bound record does not provide that field.",
                    }[label],
                    "provenance": [{"evidence_id": event["evidence_id"], "raw_sha256": event["raw_sha256"],
                                    "source_ref": event.get("source_ref", event.get("source_path")),
                                    "source_sha256": event["source_sha256"]}],
                    "membership_sha256": scope["membership_sha256"],
                })
                seen.add(canonical(claim))
                raw_seen.add(event["raw_sha256"])
                labels[label] += 1
                quota[label] += 1
                mechanisms[(label, key)] += 1
                break
    vectorizer = HashingVectorizer(analyzer="char", ngram_range=(3, 4), alternate_sign=False,
                                   binary=True, n_features=2**18)
    compare = vectorizer.transform([canonical(row["claim"]) + "\n" +
                  canonical(row.get("compact_premise", row.get("premise", ""))) for row in historical])
    proposed = vectorizer.transform([canonical(row["claim"]) + "\n" + canonical(row["premise"])
                                    for row in selected])
    similarity = (proposed @ compare.T).toarray().max(axis=1)
    added = [row for row, score in zip(selected, similarity, strict=True) if score < .90]
    reasons["EXPOSED_SIMILARITY_GE_0_90"] = len(selected) - len(added)
    if not added or set(LABELS) != {row["label"] for row in parent + added}:
        raise ValueError("missing class in new training delta")
    return added, reasons


def old_vectors(parent):
    import numpy as np

    old = BASE / "dataset-sprint-d02-fit-20261206-01"
    ext = D03 / "expanded-fit"
    manifest = read(pinned(ext / "manifest.json", FIT_MANIFEST))["files_sha256"]
    plan = read(pinned(ext / "training-plan.json", manifest["training-plan.json"]))
    old_manifest = read(pinned(old / "manifest.json", plan["old_cache_manifest_sha256"]))["files_sha256"]
    previous = read(pinned(old / "training-plan.json", old_manifest["training-plan.json"]))
    index = read(pinned(old / "embedding-index.json", old_manifest["embedding-index.json"]))
    vectors = {}
    for key, group in index.items():
        file = f"embeddings/{key}.npz"
        with np.load(pinned(old / file, old_manifest[file]), allow_pickle=False) as pack:
            for i, vector in zip(group, pack["vectors"], strict=True):
                vectors[previous["ordered_pair_ids"][i]] = vector
    missing = [row for row in parent if row["pair_id"] not in vectors]
    batch_size = plan["batch_size"]
    for start in range(0, len(missing), batch_size):
        batch = missing[start:start + batch_size]
        key = hashlib.sha256(json_bytes([sha(ext / "training-plan.json"), [row["pair_id"] for row in batch]])).hexdigest()
        file = f"new-embeddings-{key}.npz"
        with np.load(pinned(ext / file, manifest[file]), allow_pickle=False) as pack:
            for row, vector in zip(batch, pack["vectors"], strict=True):
                vectors[row["pair_id"]] = vector
    if set(vectors) != {row["pair_id"] for row in parent}:
        raise ValueError("baseline cache roster drift")
    return vectors, old_manifest


def run(out):
    import joblib
    import numpy as np
    import torch
    from sklearn.feature_extraction.text import TfidfVectorizer
    from sklearn.linear_model import LogisticRegression
    from sklearn.pipeline import make_pipeline
    from threadpoolctl import threadpool_limits
    from operational_readiness import MemoryProbe

    torch.set_num_threads(6)
    parent_file = pinned(D03 / "expanded-train/pairs.jsonl", D03_PAIRS)
    parent = jsonl(parent_file)
    start = perf_counter()
    with MemoryProbe() as memory:
        backend = models().backend
        added, rejections = make_rows(parent, backend.tokenizer)
        rows = parent + added
        with (out / "training-pairs.jsonl").open("xb") as handle:
            handle.write(parent_file.read_bytes())
            for row in added:
                handle.write((json.dumps(row, ensure_ascii=False) + "\n").encode())
        write_jsonl(out / "training-delta.jsonl", added)
        write_new(out / "training-config.json", {
            "dataset_parent": D03_PAIRS, "training_pairs_sha256": sha(out / "training-pairs.jsonl"),
            "encoder": backend.spec.model_id, "revision": backend.spec.revision,
            "representation": "frozen_compact_v1", "batch": 6, "seed": SEED, "cap_per_scope": CAP,
            "fit": "TF-IDF/LR and frozen CLS/LR; no validation-driven stopping or tuning",
            "dependencies": {name: version(name) for name in ("torch", "numpy", "scikit-learn", "transformers")},
            "fit_sources": sorted({row["scope_id"] for row in added}),
            "split": "historical train component; restricted scopes not newly admitted incidents",
        })
        print(f"Training roster locked: {len(rows)} incl. {len(added)} added", flush=True)
        cache, _ = old_vectors(parent)
        labels = [row["label"] for row in rows]
        new = []
        feature_start = perf_counter()
        with threadpool_limits(limits=4, user_api="blas"):
            for i in range(0, len(added), 6):
                batch = features(backend, added[i:i + 6])
                new.extend(batch)
                if i % 120 == 0:
                    print(f"Computed {len(new)}/{len(added)} new frozen CLS vectors", flush=True)
            matrix = np.stack([cache[row["pair_id"]] for row in parent] + new)
            if matrix.dtype != np.float32 or not np.isfinite(matrix).all():
                raise ValueError("invalid CLS matrix")
            features_seconds = perf_counter() - feature_start
            fit_start = perf_counter()
            head = LogisticRegression(max_iter=1000, random_state=SEED).fit(matrix, labels)
            cls_seconds = perf_counter() - fit_start
            fit_start = perf_counter()
            lexical = make_pipeline(TfidfVectorizer(ngram_range=(1, 2),
                token_pattern=r"(?u)\b\w+\b"), LogisticRegression(max_iter=1000, random_state=SEED))
            lexical.fit([text_input(row) for row in rows], labels)
            lexical_seconds = perf_counter() - fit_start
        for name, estimator in (("course-cls-lr.joblib", head), ("course-tfidf-lr.joblib", lexical)):
            with (out / name).open("xb") as stream:
                joblib.dump(estimator, stream)
    result = {
        "status": "TRAINED_NOT_PROMOTED", "parent_pairs": len(parent), "new_pairs": len(added),
        "total_pairs": len(rows), "labels": Counter(labels),
        "new_labels": Counter(r["label"] for r in added), "rejections": rejections,
        "new_train_scopes": Counter(r["scope_id"] for r in added),
        "cached_parent_vectors": len(cache), "fresh_vectors": len(new),
        "feature_seconds": features_seconds, "cls_fit_seconds": cls_seconds,
        "tfidf_fit_seconds": lexical_seconds, "wall_seconds": perf_counter() - start,
        "memory": memory.record,
    }
    write_new(out / "training-receipt.json", result)
    write_new(out / "manifest.json", {"files_sha256": file_pins(out)})
    print(json.dumps(result, indent=2), flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True, type=Path)
    run(private_folder(parser.parse_args().output))
