"""Adapt the versioned gate field name without changing the frozen evaluator."""
from argparse import ArgumentParser
from pathlib import Path
from unittest.mock import patch

import temporal_frozen_evaluation as frozen


def closeout(output, candidate, pin, replay, profile, tests):
    score = frozen.quality_matrix

    def score_original_matrix(original, populations, engineering, replay_pin, model_profile_pin, tests_pin):
        # The older source matrix uses target_historical_v2. Path C's
        # published output uses historical_v2_target for that same value.
        # The frozen scorer consumes the latter; preserve both when adapting.
        for row in original.values():
            if "historical_v2_target" in row and row["historical_v2_target"] != row["target_historical_v2"]:
                raise ValueError("conflicting_original_target")
        adapted = {key: row | {"historical_v2_target": row["target_historical_v2"]}
                   for key, row in original.items()}
        return score(adapted, populations, engineering, replay_pin, model_profile_pin, tests_pin)

    with patch.object(frozen, "quality_matrix", score_original_matrix):
        frozen.closeout(output, candidate, pin, replay, profile, tests)


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--candidate", type=Path, required=True)
    parser.add_argument("--pin", required=True)
    parser.add_argument("--replay", type=Path, required=True)
    parser.add_argument("--profile", type=Path, required=True)
    parser.add_argument("--tests", type=Path, required=True)
    options = parser.parse_args()
    closeout(options.output, options.candidate, options.pin, options.replay, options.profile, options.tests)
