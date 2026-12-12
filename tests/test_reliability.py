import hashlib
import json

import pytest

from robogogogo.workbench.reliability import comparison


def sample():
    spec = dict(
        schema="robogogogo-evaluation-v1",
        policies=[{"id": "old"}, {"id": "new"}],
        environments=[{"id": "lift"}, {"id": "push"}],
        seeds=list(range(6)),
        steps=100,
    )
    digest = hashlib.sha256(
        json.dumps(spec, sort_keys=True, separators=(",", ":")).encode()
    ).hexdigest()
    return dict(
        id="test",
        plan=dict(specification=spec, sha256=digest),
        cells=[
            dict(
                environment="lift",
                policy="old",
                status="succeeded",
                trials=[dict(seed=i, success=i % 2 == 0) for i in range(6)],
            ),
            dict(
                environment="lift",
                policy="new",
                status="failed",
                trials=[
                    dict(seed=4, success=True, error="timeout"),
                    dict(seed=3, success=False),
                    dict(seed=2, success=True),
                    dict(seed=1, success=True),
                    dict(seed=0, success=False),
                ],
            ),
        ],
    )


def test_regression_hidden_by_equal_total_and_missing_evidence():
    data = sample()
    data["cells"][0]["trials"][0]["physics"] = {"parameters": {"mass": 1}, "grasp_losses": 0}
    data["cells"][1]["trials"][-1]["physics"] = {"parameters": {"mass": 1}, "grasp_losses": 2}
    lift, push = comparison(data, "old", "new")["results"]
    assert lift["changes_by_seed"] == dict(
        regressed=[0], improved=[1], both_failed=[3], both_passed=[2], unresolved=[4, 5]
    )
    assert push["resolved"] == 0
    assert lift["workflows"]["new"]["status"] == "failed"


def test_mismatched_inputs_and_duplicate_seeds():
    data = sample()
    trials = data["cells"][0]["trials"]
    trials[0]["initial_state_sha256"] = "different"
    assert comparison(data, "old", "new")["results"][0]["changes_by_seed"]["unresolved"] == [
        0,
        4,
        5,
    ]
    trials.append(trials[1])
    with pytest.raises(ValueError, match="Duplicate"):
        comparison(data, "old", "new")
    data["plan"]["specification"]["steps"] = 33
    with pytest.raises(ValueError, match="changed"):
        comparison(data, "old", "new")
