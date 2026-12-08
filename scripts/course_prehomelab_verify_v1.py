"""Recheck all sealed outputs without rerunning expensive jobs or opening protected data."""
from argparse import ArgumentParser
from csv import DictReader
from pathlib import Path

from course_final_rq1_closeout_v1 import verify_folder
from course_prehomelab_evaluate_v1 import BASE, EXPECTED, LOCK, LOCK_PIN, compare, fixed_roster, validate_selection
from course_prehomelab_train_v1 import CHUNK_SIZE, load_chunk
from course_socbed_v1 import pinned, read, sha
from egis_soc.course_final_rq1_model_v1 import LinearHead


def model_cache(training):
    plan_file = training / "plan.json"
    plan = read(plan_file)
    plan_pin = sha(plan_file)
    lengths = plan["token_lengths"]
    order = sorted(range(len(lengths)), key=lengths.__getitem__)
    cached = 0
    for offset in range(0, len(order), CHUNK_SIZE):
        rows = order[offset:offset + CHUNK_SIZE]
        cached += len(load_chunk(training / f"features-{offset:04d}.npz", plan_pin, rows))
    receipt = read(training / "training-receipt.json")
    if cached != 1335 or receipt["fresh_features"] != cached or receipt["plan_sha256"] != plan_pin:
        raise ValueError("incomplete_training_coverage")
    for name, head in receipt["actual_heads_fitted"].items():
        path = pinned(training / f"{name}.npz", head["sha256"])
        LinearHead.load(path, head["features"])
    return cached, len(receipt["actual_heads_fitted"])


def exact_fork(root):
    for member, checksum in read(root / "pre-scoring-seal.json")["files_sha256"].items():
        pinned(root / member, checksum)
    forks = read(root / "exact-forks.json")
    for stem, form in forks.items():
        s2 = read(pinned(root / f"{stem}-s2.json", form["s2_sha256"]))
        s3 = read(root / f"{stem}-s3-novel4.json")
        if s3[:len(s2)] != s2:
            raise ValueError("historical_fork_drift")
    return len(forks)


def rq2_counts(folder, report):
    with (folder / "rq2-metrics.csv").open(encoding="utf-8", newline="") as stream:
        rows = list(DictReader(stream))
    for arm, totals in report["totals"].items():
        stage = [row for row in rows if row["arm"] == arm]
        for key in ("facts", "covered", "claims", "supported", "unsupported",
                    "valid_citations", "introduced_unsupported", "selected_repairs", "accepted_repairs"):
            if sum(int(row[key]) for row in stage) != totals[key]:
                raise ValueError("rq2_receipt_recount_mismatch")
        if arm != "s0":
            for name, numerator, denominator in (
                ("cfr", "covered", "facts"), ("ucr", "unsupported", "claims"),
                ("csa", "supported", "claims"), ("citation_validity", "valid_citations", "claims"),
            ):
                observed = totals[numerator] / totals[denominator] if totals[denominator] else None
                if observed != totals[name]:
                    raise ValueError("rq2_derived_metric_mismatch")


def verify(root):
    lock = read(pinned(LOCK, LOCK_PIN))
    if lock["activation_default"] != "disabled" or lock["provisional_model"]["mode"] != "d03-r2":
        raise ValueError("active_deployment_default_changed")
    for member, digest in lock["files_sha256"].items():
        pinned(Path(member), digest)
    for folder in ("baseline", "d03-control", "screen-01", "retrieval-01", "data-audit-01", "adaptation-01", "actual-probe-01",
                   "training-paired", "development", "development-stage-audit",
                   "retrospective", "runtime-profile", "offline-smoke"):
        print(folder, verify_folder(root / folder), flush=True)
    selected = root / "development/selected.json"
    pin = sha(selected)
    validate_selection(selected, pin)
    rows, heads = model_cache(root / "training-paired")
    retrospective = root / "retrospective"
    for member, digest in read(retrospective / "rq1-prediction-seal.json")["files_sha256"].items():
        pinned(retrospective / member, digest)
    receipt = read(retrospective / "retrospective-results.json")
    roster, hard, _, _ = fixed_roster()
    for scope, requests, refs in roster:
        actual = read(retrospective / f"{scope}-predictions.json")
        if len(actual) != EXPECTED[scope] or actual.keys() != requests.keys():
            raise ValueError("retrospective_prediction_roster_drift")
        labels = refs()
        if compare(actual, labels) != receipt["populations"][scope]:
            raise ValueError("retrospective_metric_recomputation_drift")
        if scope == "challenge":
            scores = compare({k: v for k, v in actual.items() if k in hard},
                             {k: v for k, v in labels.items() if k in hard})
            if scores != receipt["populations"]["semantic_hard"]:
                raise ValueError("semantic_hard_metric_recomputation_drift")
    if (exact_fork(retrospective / "rq2-latest"), exact_fork(retrospective / "rq2-historical")) != (10, 4):
        raise ValueError("unexpected_exact_fork_count")
    for cohort in ("latest", "historical"):
        rq2_counts(retrospective / f"rq2-{cohort}", receipt["rq2"][cohort])
    smoke = read(root / "offline-smoke/candidate-smoke.json")
    if smoke["selection_sha256"] != pin or not smoke["actual_semantic_forwards"]:
        raise ValueError("smoke_selection_pin_drift")
    for member, digest in smoke["files_sha256"].items():
        pinned(root / "offline-smoke" / member, digest)
    print(f"Verified {rows} features, {heads} fit artifacts, 9 RQ1 rosters and metrics, 14 exact RQ2 forks, offline smoke")


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--sprint", type=Path, required=True)
    args = parser.parse_args()
    if not args.sprint.resolve().is_relative_to(BASE.resolve()):
        parser.error("sprint receipts must remain private")
    verify(args.sprint)

