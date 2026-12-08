
"""Bounded, train-only residual adaptation on verified compact NLI logits."""
from argparse import ArgumentParser
from pathlib import Path
from time import perf_counter

from course_final_rq1_experiment_v1 import BASE, LOCK, LOCK_PIN, refs_from
from course_final_rq1_train_v1 import SEED, training_data
from course_prehomelab_train_v1 import CHUNK_SIZE, WIDTH, load_chunk
from course_semantic_bench_v1 import file_from, metrics_for
from course_socbed_v1 import pinned, read, sha
from operational_readiness import MemoryProbe, file_pins, private_folder, write_new
from egis_soc.course_semantic_verifier_v1 import LABELS

PREVIOUS = BASE / "course-comprehensive-prehomelab-v1-20261207-01"
TRAIN_PIN = "3df323baf0046c45b3943950ef02e51c30b21d6960bc95e727f6d5241af51e1e"
ADAPT_PIN = "b8e8352f7fbe439d4f2465856a8e4d8fe81fdc5348cb3f3976d59cbdc8493ccc"
BOUND = .5
BATCH = 96
EPOCHS = 5


def adapt(out):
    import numpy as np
    import torch
    from torch.nn import functional as F

    pinned(LOCK, LOCK_PIN)
    rows, contract = training_data()
    archive = PREVIOUS / "training-paired"
    receipt = read(file_from(archive, TRAIN_PIN, "training-receipt.json"))
    plan = file_from(archive, TRAIN_PIN, "plan.json")
    plan_pin = sha(plan)
    if read(plan)["dataset_sha256"] != contract["pairs_sha256"] or receipt["plan_sha256"] != plan_pin:
        raise ValueError("residual_training_input_contract_changed")
    feature_plan = read(plan)
    if feature_plan["revision"] != "de4ab7e77845098b7fab7f6ab9d370ddff27b19c" or feature_plan["label_order"] != list(LABELS):
        raise ValueError("residual_feature_mapping_changed")
    lengths = feature_plan["token_lengths"]
    if len(lengths) != len(rows):
        raise ValueError("residual_feature_roster_changed")
    order = sorted(range(len(lengths)), key=lengths.__getitem__)
    matrix = np.empty((len(rows), len(LABELS)), dtype=np.float32)
    for offset in range(0, len(order), CHUNK_SIZE):
        indices = order[offset:offset + CHUNK_SIZE]
        chunk = file_from(archive, TRAIN_PIN, f"features-{offset:04d}.npz")
        matrix[indices] = load_chunk(chunk, plan_pin, indices)[:, 2 * WIDTH:]
    before_file = file_from(PREVIOUS / "adaptation-01", ADAPT_PIN, "before-development.json")
    dev = read(before_file)
    write_new(out / "plan.json", {"training": contract, "feature_manifest": TRAIN_PIN, "train_plan": plan_pin,
              "dev_input_sha256": sha(before_file), "epochs": EPOCHS, "batch": BATCH, "seed": SEED,
              "learning_rate": .03, "residual_bound_per_logit": BOUND, "parameters": 12,
              "target_weight": [1., 1.25, 1.], "teacher_kl_weight": 1., "l2": .05,
              "method": "3x3 residual and bias, identity initialization; compact logits only",
              "eligible_for_relation_graph_freeze": False, "source_sha256": sha(Path(__file__))})
    start = perf_counter()
    with MemoryProbe() as memory:
        torch.set_num_threads(2)
        generator = torch.Generator().manual_seed(SEED)
        features = torch.from_numpy(matrix.copy())
        targets = torch.tensor([LABELS.index(row["label"]) for row in rows])
        teacher = features.softmax(dim=-1)
        weight = torch.tensor([1., 1.25, 1.])
        correction = torch.nn.Linear(3, 3)
        torch.nn.init.zeros_(correction.weight)
        torch.nn.init.zeros_(correction.bias)
        optimizer = torch.optim.Adam(correction.parameters(), lr=.03)

        def adjusted(logits):
            return logits + BOUND * torch.tanh(correction(logits.log_softmax(dim=-1)))

        def objective(indices):
            prediction = adjusted(features[indices])
            return (F.cross_entropy(prediction, targets[indices], weight=weight)
                    + F.kl_div(prediction.log_softmax(dim=-1), teacher[indices], reduction="batchmean")
                    + .05 * sum(parameter.square().sum() for parameter in correction.parameters()))

        curve, steps = [], 0
        whole = torch.arange(len(rows))
        with torch.no_grad():
            best = float(objective(whole))
        no_progress = 0
        best_state = {name: tensor.detach().clone() for name, tensor in correction.state_dict().items()}
        for epoch in range(1, EPOCHS + 1):
            for indices in torch.randperm(len(rows), generator=generator).split(BATCH):
                optimizer.zero_grad()
                objective(indices).backward()
                optimizer.step()
                steps += 1
            with torch.no_grad():
                value = float(objective(whole))
            curve.append({"epoch": epoch, "optimizer_steps": steps, "train_objective": value})
            if value < best - 1e-5:
                best, no_progress = value, 0
                best_state = {name: tensor.detach().clone() for name, tensor in correction.state_dict().items()}
            else:
                no_progress += 1
            write_new(out / f"epoch-{epoch}.json", {
                "training": curve[-1], "parameters": {name: tensor.tolist() for name, tensor in best_state.items()},
            })
            if no_progress == 2:
                break
        correction.load_state_dict(best_state)
        scores = {}
        with torch.no_grad():
            for key, record in dev.items():
                values = record["logits"]
                if values is None:
                    raw = adapted = "insufficient"
                else:
                    logits = torch.tensor(values)
                    raw = LABELS[int(logits.argmax())]
                    adapted = LABELS[int(adjusted(logits).argmax())]
                scores[key] = {"arms": {"compact-pretrained": raw, "compact-residual": adapted}}
    write_new(out / "weights.json", {name: tensor.tolist() for name, tensor in best_state.items()})
    metrics = metrics_for(scores, refs_from("development"))
    write_new(out / "adaptation-results.json", {
        "metrics": metrics, "train_rows_per_epoch": len(rows), "train_rows_processed": len(rows) * len(curve),
        "optimizer_steps": steps, "epochs": len(curve), "trainable_parameters": 12, "curve": curve,
        "wall_seconds": perf_counter() - start, "memory": memory.record,
        "weights_sha256": sha(out / "weights.json"),
        "reason_not_promoted": "Compact-mode feasibility only; no matched evidence for the relation/graph contract.",
        "independent_validation": False, "new_training_examples": 0,
    })
    write_new(out / "manifest.json", {"files_sha256": file_pins(out)})


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    adapt(private_folder(parser.parse_args().output))
