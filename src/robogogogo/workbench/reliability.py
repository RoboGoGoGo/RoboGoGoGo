"""Summarize native outcomes and flag paired changes in saved evaluation results."""

import argparse
import hashlib
import json
from pathlib import Path


def _index(items, key):
    result = {}
    for item in items:
        identity = item[key]
        if identity in result:
            raise ValueError(f"Duplicate {key} {identity}")
        result[identity] = item
    return result


def comparison(evaluation, baseline, candidate):
    """Compare by environment and scheduled seed, retaining incomplete pairs."""
    plan = evaluation["plan"]
    spec = plan["specification"]
    digest = hashlib.sha256(
        json.dumps(spec, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()
    ).hexdigest()
    if spec["schema"] != "robogogogo-evaluation-v1" or digest != plan["sha256"]:
        raise ValueError("Unrecognized or changed evaluation plan")
    policies = _index(spec["policies"], "id")
    if baseline == candidate or not {baseline, candidate} <= policies.keys():
        raise ValueError("Choose two distinct policy IDs from the same evaluation")
    environments = _index(spec["environments"], "id")
    seeds = spec["seeds"]
    if not seeds or any(type(s) is not int for s in seeds) or len(set(seeds)) != len(seeds):
        raise ValueError("Expected distinct scheduled seeds")
    trials = {}
    jobs = {}
    for cell in evaluation["cells"]:
        policy, env = cell["policy"], cell["environment"]
        if policy not in (baseline, candidate):
            continue
        key = (env, policy)
        if env not in environments or key in trials:
            raise ValueError("Unexpected or duplicate evaluation cell")
        rows = _index(cell.get("trials", []), "seed")
        if any(type(s) is not int or s not in seeds for s in rows):
            raise ValueError("Unexpected trial seed")
        trials[key] = rows
        jobs[key] = dict(job=cell.get("job"), status=cell["status"])

    results = []
    for env in environments:
        groups = {
            k: [] for k in ("regressed", "improved", "both_failed", "both_passed", "unresolved")
        }
        for seed in seeds:
            a, b = (trials.get((env, p), {}).get(seed, {}) for p in (baseline, candidate))
            if any(
                t.get("error") is not None
                or type(t.get("success")) is not bool
                or t.get("status") in ("failed", "error", "cancelled")
                for t in (a, b)
            ):
                outcome = "unresolved"
            elif any(
                a.get(k) != b.get(k)
                for k in ("initial_state_sha256", "task", "backend", "robots", "native_task")
            ) or (a.get("physics") or {}).get("parameters") != (b.get("physics") or {}).get(
                "parameters"
            ):
                outcome = "unresolved"
            elif a["success"]:
                outcome = "both_passed" if b["success"] else "regressed"
            else:
                outcome = "improved" if b["success"] else "both_failed"
            groups[outcome].append(seed)
        results.append(
            dict(
                environment=env,
                scheduled=len(seeds),
                resolved=len(seeds) - len(groups["unresolved"]),
                changes_by_seed=groups,
                workflows={p: jobs.get((env, p)) for p in (baseline, candidate)},
            )
        )
    return dict(
        evaluation_id=evaluation["id"],
        specification_sha256=digest,
        baseline=baseline,
        candidate=candidate,
        step_cap=spec["steps"],
        results=results,
        scope="Native outcomes paired by scheduled seed. Verify reset state and custom goals separately.",
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("results", type=Path)
    parser.add_argument("baseline")
    parser.add_argument("candidate")
    args = parser.parse_args()
    try:
        report = comparison(json.loads(args.results.read_text()), args.baseline, args.candidate)
    except (ValueError, KeyError, OSError, TypeError) as error:
        parser.error(str(error))
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
