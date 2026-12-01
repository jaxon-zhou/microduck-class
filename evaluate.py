"""One task, ten-seed evaluation or a small grid-search experiment."""

import argparse
import csv
import json
from dataclasses import asdict
from itertools import product
from pathlib import Path
from statistics import mean
from time import perf_counter

from sim.course import TASKS, build_model, run
from student_policy import Parameters, act


def hurry(obs, params):
    """Comparison: go towards the station, ignoring the traffic light."""
    if obs.task == "welcome":
        return 0.0, obs.target_angle
    return (float(obs.station_x - obs.x > 0.004), 0.0)


def dump(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2), encoding="utf-8")


def recorded(model, task, seed, params, policy, folder):
    from sim.recording import Recording

    stem = f"{task}-{seed}"
    with Recording(model, folder / (stem + ".mp4")) as rec:
        result = run(model, task, seed, params, policy, rec)
    dump(folder / (stem + ".json"), result)
    return result


def suite(args, model, params, policy):
    rows = []
    for task in TASKS if args.task == "all" else [args.task]:
        seen_failure = False
        for seed in range(args.seed, args.seed + args.count):
            if args.video and seed == args.seed:
                row = recorded(model, task, seed, params, policy, args.out)
            else:
                row = run(model, task, seed, params, policy)
                if args.video and not row["success"] and not seen_failure:
                    replay = recorded(model, task, seed, params, policy, args.out)
                    if any(replay[k] != v for k, v in row.items() if k != "wall_s"):
                        raise RuntimeError(
                            "Replay mismatch; examine the policy randomness"
                        )
                    row = replay
            seen_failure |= not row["success"]
            rows.append(row)
        group = rows[-args.count :]
        print(
            f"{task:9s} {sum(r['success'] for r in group)}/{len(group)} passed; "
            f"mean score {mean(r['score'] for r in group):.1f}, "
            f"mean simulated time {mean(r['sim_s'] for r in group):.2f}s"
        )
    return rows


def search(args, model):
    rows = []
    for margin, approach, power in product(
        [0.002, 0.005, 0.009], [0.025, 0.045], [0.72, 0.90]
    ):
        params = Parameters(margin, approach, power)
        trials = [
            run(model, "dock", seed, params)
            for seed in range(args.seed, args.seed + args.count)
        ]
        rows.append(
            dict(
                **asdict(params),
                passes=sum(r["success"] for r in trials),
                mean_abs_mm=mean(abs(r["end_error_mm"]) for r in trials),
                mean_sim_s=mean(r["sim_s"] for r in trials),
                trials=trials,
            )
        )
    rows.sort(key=lambda row: (-row["passes"], row["mean_abs_mm"], row["mean_sim_s"]))
    winner = {k: rows[0][k] for k in asdict(Parameters())}
    dump(args.out / "params.json", winner)
    print("Best training parameters:", winner)
    return rows


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("mode", choices=["run", "search"])
    p.add_argument("--task", choices=["all", *TASKS], default="all")
    p.add_argument("--seed", type=int)
    p.add_argument("--count", type=int)
    p.add_argument("--out", type=Path, default=Path("runs/latest"))
    p.add_argument("--video", action="store_true")
    p.add_argument(
        "--policy", choices=["reference", "hurry", "qtable"], default="reference"
    )
    p.add_argument("--table", type=Path)
    p.add_argument("--params", type=Path)
    args = p.parse_args()
    if args.count is None:
        args.count = 5 if args.mode == "search" else 1
    if args.seed is None:
        args.seed = 0 if args.mode == "search" else 100
    if args.count <= 0:
        p.error("--count must be positive")
    if args.policy == "qtable" and (args.task != "welcome" or not args.table):
        p.error("qtable needs --task welcome and --table PATH")
    if args.table and args.policy != "qtable":
        p.error("--table applies to qtable only")
    if args.mode == "search" and (
        args.video
        or args.policy != "reference"
        or args.params
        or args.task not in ("dock", "all")
    ):
        p.error("search supports only the dock task and the reference parameter family")
    args.out.mkdir(parents=True, exist_ok=True)
    params = (
        Parameters(**json.loads(args.params.read_text(encoding="utf-8")))
        if args.params
        else Parameters()
    )
    model = build_model()
    start = perf_counter()
    if args.mode == "search":
        rows = search(args, model)
    else:
        policy = act if args.policy == "reference" else hurry
        if args.policy == "qtable":
            import numpy as np
            from learn_greeting import GreetingAgent

            table = np.array(
                json.loads(args.table.read_text(encoding="utf-8")), dtype=float
            )
            if table.shape != (6, 6) or not np.isfinite(table).all():
                p.error("expected a finite 6 x 6 table")
            agent = GreetingAgent(table)

            def policy(obs, params):
                if obs.time <= 0.6 + 1e-8:
                    agent.previous = None
                return agent(obs, params)

        rows = suite(args, model, params, policy)
    report = dict(
        mode=args.mode,
        task=args.task,
        policy=args.policy,
        params=asdict(params),
        seed=args.seed,
        count=args.count,
        wall_s=round(perf_counter() - start, 2),
        results=rows,
    )
    dump(args.out / "results.json", report)
    if args.mode == "run":
        keys = [
            "task",
            "seed",
            "success",
            "score",
            "sim_s",
            "end_error_mm",
            "red_violations",
            "fell",
            "warnings",
            "wall_s",
        ]
        with (args.out / "scores.csv").open("w", newline="", encoding="utf-8-sig") as f:
            writer = csv.DictWriter(f, fieldnames=keys, extrasaction="ignore")
            writer.writeheader()
            writer.writerows(rows)
    print("Results:", args.out / "results.json", f"({report['wall_s']} s wall time)")


if __name__ == "__main__":
    main()
