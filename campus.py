"""Campus missions with measured acceptance conditions and explicit electronic receipts."""

import argparse
import json
from pathlib import Path

import mujoco as mj

from sim.campus_scene import CampusMission, LiveView, build
from sim.course import TASKS, run
from student_policy import campus_act


def main():
    p = argparse.ArgumentParser(description=__doc__)
    tasks = (*TASKS, "navigation")
    p.add_argument("--task", choices=["all", *tasks], default="all")
    p.add_argument("--seed", type=int, default=100)
    p.add_argument("--count", type=int, default=1)
    p.add_argument(
        "--video", action="store_true", help="record the first seed of each task"
    )
    p.add_argument(
        "--viewer",
        action="store_true",
        help="open an interactive MuJoCo window for one mission",
    )
    p.add_argument("--out", type=Path, default=Path("runs/campus"))
    args = p.parse_args()
    if args.count < 1:
        p.error("--count must be positive")
    if args.viewer and (args.count != 1 or args.task == "all" or args.video):
        p.error("--viewer requires one named task, one seed and no --video")
    args.out.mkdir(parents=True, exist_ok=True)
    for task in tasks if args.task == "all" else [args.task]:
        for seed in range(args.seed, args.seed + args.count):
            if task == "navigation":
                from sim.navigation import Layout, build_layout, episode

                layout = Layout.generate(seed)
                stem = args.out / f"navigation-{seed}"
                if args.viewer:
                    from sim.navigation_view import live

                    row = live(seed, once=True)
                    if row is None:
                        return
                elif args.video and seed == args.seed:
                    from sim.navigation_view import record

                    row = record(layout, build_layout(layout), stem.with_suffix(".mp4"))
                else:
                    row = episode(layout, build_layout(layout))
                (args.out / f"navigation-{row['seed']}.json").write_text(
                    json.dumps(row, indent=2), encoding="utf-8"
                )
                print(task, row["seed"], row["status"], row["sim_s"], flush=True)
                continue
            m = CampusMission(task, seed)
            model = build(m)
            stem = args.out / f"{task}-{seed}"
            if args.video and seed == args.seed:
                from sim.campus_video import CampusVideo

                with CampusVideo(model, stem.with_suffix(".mp4")) as rec:
                    row = run(
                        model, task, seed, policy=campus_act, recorder=rec, mission=m
                    )
            elif args.viewer:
                data = mj.MjData(model)
                mj.mj_resetDataKeyframe(model, data, model.key("STAND").id)
                m.sync(model, data, 0)
                live = LiveView(model, data, m)
                try:
                    row = run(
                        model,
                        task,
                        seed,
                        policy=campus_act,
                        mission=m,
                        recorder=live,
                        data=data,
                    )
                finally:
                    live.window.close()
            else:
                row = run(model, task, seed, policy=campus_act, mission=m)
            row.update(
                receipts=m.receipts, occupied_violations=int(m.unsafe), profile="campus"
            )
            stem.with_suffix(".json").write_text(
                json.dumps(row, indent=2), encoding="utf-8"
            )
            print(
                task,
                seed,
                "PASS" if row["success"] else "FAIL",
                row["stations"],
                row["sim_s"],
                flush=True,
            )


if __name__ == "__main__":
    main()
