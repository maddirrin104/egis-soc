"""Bounded actual fine-tuning of final encoder normalization and NLI head on fixed train rows."""
from argparse import ArgumentParser
from collections import Counter
import math
from pathlib import Path
from random import Random
from time import perf_counter

from course_final_rq1_experiment_v1 import BASE, LOCK, LOCK_PIN, SPLIT, SPLIT_PIN, calibration, refs_from
from course_final_rq1_train_v1 import SEED, training_data
from course_semantic_bench_v1 import immutable_requests, metrics_for
from course_socbed_v1 import pinned, sha
from egis_soc.course_semantic_verifier_v1 import LABELS, NliScorer
from egis_soc.pds01.semantic_verifier_v1 import representation
from fasttrack_verifier import models
from operational_readiness import MemoryProbe, file_pins, private_folder, write_new

PER_CLASS = 8
BATCH = 6
EPOCHS = 2
THREADS = 4
LR = 2e-5


def develop_scores(backend, pairs):
    scores = NliScorer.modern(backend).scores(list(pairs.values()), batch_size=BATCH)
    return {key: {**row, "labels": LABELS,
                  "logits": [math.log(max(row["scores"][label], 1e-35)) for label in LABELS]
                  if row["scores"] is not None else None}
            for key, row in zip(pairs, scores, strict=True)}


def adaptation(out):
    import torch
    from safetensors.torch import save_file

    pinned(LOCK, LOCK_PIN)
    rows, data_pin = training_data()
    # Deterministic, balanced feasibility subset of the fixed original train rows;
    # no generated rows, evaluation rows, reference labels or new supervision.
    rng = Random(SEED)
    groups = [rng.sample([index for index, row in enumerate(rows) if row["label"] == label], PER_CLASS)
              for label in LABELS]
    indices = [i for triplet in zip(*groups, strict=True) for i in triplet]
    write_new(out / "adaptation-plan.json", {
        "training_data": data_pin, "train_indices": indices, "epochs": EPOCHS, "batch": BATCH,
        "seed": SEED, "learning_rate": LR, "trainable": "encoder final layer norm and NLI classification head",
        "development_pin": SPLIT_PIN, "source_sha256": sha(Path(__file__)),
        "scope": "bounded feasibility, not a generalization experiment",
    })
    torch.manual_seed(SEED)
    start = perf_counter()
    with MemoryProbe() as memory:
        backend = models().backend
        torch.set_num_threads(THREADS)
        model = backend.model
        model.requires_grad_(False)
        modules = (model.base_model.final_norm, model.head, model.classifier)
        for module in modules:
            module.requires_grad_(True)
        parameters = {name: parameter for name, parameter in model.named_parameters() if parameter.requires_grad}
        if not parameters or not any("final_norm" in name for name in parameters):
            raise ValueError("expected_encoder_normalization_not_trainable")
        old = {name: parameter.detach().clone() for name, parameter in parameters.items()}
        label_to_index = {label: key for key, label in backend.mapping.items()}
        optimizer = torch.optim.AdamW(parameters.values(), lr=LR, weight_decay=.01)
        requests, _ = immutable_requests(SPLIT, SPLIT_PIN, "development")
        pairs = {key: (representation(request, "compact").premise, request.pair.claim)
                 for key, request in requests.items()}
        before = develop_scores(backend, pairs)
        write_new(out / "before-development.json", before)
        losses = []
        tick = perf_counter()
        # Eval mode disables dropout for this diagnostic; autograd still updates
        # the explicitly unfrozen tensors and all upstream parameters stay frozen.
        for epoch in range(EPOCHS):
            for offset in range(0, len(indices), BATCH):
                material = [rows[i] for i in indices[offset:offset + BATCH]]
                encoded = backend.tokenizer([row["premise"] for row in material],
                                            [row["claim"] for row in material],
                                            truncation=False, padding=True, return_tensors="pt")
                if encoded["input_ids"].shape[1] > backend.spec.context_cap:
                    raise ValueError("adaptation_train_pair_exceeds_context")
                labels = torch.tensor([label_to_index[row["label"]] for row in material])
                optimizer.zero_grad(set_to_none=True)
                loss = model(**encoded, labels=labels).loss
                if not bool(torch.isfinite(loss)):
                    raise ValueError("nonfinite_adaptation_loss")
                loss.backward()
                gradient = torch.nn.utils.clip_grad_norm_(list(parameters.values()), 1., error_if_nonfinite=True)
                optimizer.step()
                losses.append({"epoch": epoch + 1, "step": len(losses) + 1, "loss": float(loss.detach()),
                               "gradient_norm": float(gradient)})
                print("Actual adaptation step", losses[-1], flush=True)
        fit_seconds = perf_counter() - tick
        changes = {name: float((parameter.detach() - old[name]).abs().max())
                   for name, parameter in parameters.items()}
        if not any(delta > 0 for name, delta in changes.items() if "final_norm" in name):
            raise ValueError("no_encoder_weights_changed")
        weights = out / "partial-encoder.safetensors"
        if weights.exists():
            raise FileExistsError(weights)
        save_file({name: value.detach().contiguous() for name, value in parameters.items()}, weights)
        after = develop_scores(backend, pairs)
        write_new(out / "after-development.json", after)
    refs = refs_from("development")
    measures = {}
    for name, raw in (("baseline_compact", before), ("adapted_compact", after)):
        predictions = {key: {"arms": {"argmax": max(row["scores"], key=row["scores"].get)
                                     if row["scores"] else "insufficient"}} for key, row in raw.items()}
        measures[name] = {"metrics": metrics_for(predictions, refs), "calibration": calibration(raw, refs, raw, 1.)}
    write_new(out / "adaptation-receipt.json", {
        "actual_training": True, "encoder_frozen": False, "trained_parameter_count": sum(t.numel() for t in parameters.values()),
        "trained_parameter_max_deltas": changes, "loss_curve": losses, "training_rows_used": len(indices),
        "label_counts": dict(Counter(rows[index]["label"] for index in indices)), "fit_seconds": fit_seconds,
        "wall_seconds": perf_counter() - start, "memory": memory.record,
        "weights_sha256": sha(weights), "dependent_development": measures,
        "selection_scope": "feasibility challenger; no deployment or retrospective tuning",
    })
    write_new(out / "manifest.json", {"files_sha256": file_pins(out)})
    print("Partial encoder adaptation measured:", len(losses), "updates", fit_seconds, "seconds", flush=True)


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    if not args.output.resolve().is_relative_to(BASE.resolve()):
        parser.error("output must be private")
    adaptation(private_folder(args.output))

