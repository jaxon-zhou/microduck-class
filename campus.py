"""Campus missions with measured acceptance conditions and explicit electronic receipts."""

import argparse
import json
import math
from dataclasses import dataclass
from pathlib import Path
from time import monotonic, sleep

import mujoco as mj
import numpy as np

from course import DT, ROOT, TASKS, Mission, Observation, run
from student_policy import campus_act


@dataclass(frozen=True)
class CampusObservation(Observation):
    ready: bool
    occupied: bool


class CampusMission(Mission):
    def __init__(self, task, seed):
        super().__init__(task, seed)
        if task != "welcome":
            self.stations = [float(x * 1.55) for x in self.stations]
        self.green_time += 3
        self.dwell = dict(
            welcome=[1.3] * 3, dock=[2.5], crossing=[2.0], relay=[1.4, 2.6, 1.8]
        )[task]
        self.confirm = False
        self.unsafe = False
        self.receipts = []
        self.visitor_times = [2.0, 8.0, 14.0]
        self.angles[2] = self.angles[0] * 0.48

    def pedestrian_y(self, t):
        return float(np.clip((t - self.green_time) * 0.037, -0.19, 0.19))

    def observe(self, t, x, y, speed, yaw):
        raw = super().observe(t, x, y, speed, yaw)
        ready = self.task != "welcome" or t >= self.visitor_times[self.index]
        occupied = self.task == "crossing" and abs(self.pedestrian_y(t)) < 0.09
        return CampusObservation(**vars(raw), ready=ready, occupied=occupied)

    def update(self, obs, height, upright):
        if height < 0.082 or upright < 0.70:
            self.fell = True
            self.event("fall", obs.time)
            return
        if self.task == "crossing":
            waiting = (
                self.line - 0.046 <= obs.x <= self.line - 0.006 and abs(obs.y) < 0.035
            )
            self.wait = (
                self.wait + DT if waiting and obs.red and abs(obs.speed) < 0.012 else 0
            )
            if self.wait >= 0.4 - 1e-8 and not self.waited:
                self.waited = True
                self.event("yielded", obs.time)
            if obs.x >= self.line and not self.crossed:
                self.crossed = True
                self.red_violation = obs.red
                self.event("crossed_red" if obs.red else "crossed_green", obs.time)
            if (
                self.line <= obs.x <= self.line + 0.065
                and obs.occupied
                and not self.unsafe
            ):
                self.unsafe = True
                self.event("occupied_crosswalk", obs.time)
        error = (
            abs(obs.head_yaw - obs.target_angle)
            if self.task == "welcome"
            else abs(obs.x - obs.station_x)
        )
        if self.task == "welcome":
            valid = error <= math.radians(5) and math.hypot(obs.x, obs.y) < 0.018
        else:
            valid = error <= 0.012 and abs(obs.y) <= 0.035 and abs(obs.speed) < 0.012
        if not (valid and obs.ready and self.confirm):
            self.held = 0
            return
        self.held += DT
        if self.held + 1e-8 < self.dwell[self.index]:
            return
        self.receipts.append(
            dict(
                station=self.stage + 1,
                t=obs.time,
                held_s=round(self.held, 2),
                required_s=self.dwell[self.index],
                x_m=obs.x,
                y_m=obs.y,
                speed_m_s=obs.speed,
                error=error,
                error_unit="rad" if self.task == "welcome" else "m",
            )
        )
        self.stage += 1
        self.event(f"receipt_{self.stage}", obs.time)
        self.held = 0

    def points(self):
        return min(65, super().points()) if self.unsafe else super().points()

    def sync(self, model, data, t):
        for i in range(len(self.stations)):
            active = i == self.stage and (
                self.task != "welcome" or t >= self.visitor_times[i]
            )
            model.geom(f"status{i}").rgba[:] = (
                (0.12, 0.88, 0.43, 1)
                if i < self.stage
                else (1, 0.65, 0.05, 1) if active else (0.32, 0.35, 0.38, 1)
            )
        if self.task == "crossing":
            model.geom("signal").rgba[:] = (
                (1, 0.1, 0.05, 1) if t < self.green_time else (0.1, 0.94, 0.25, 1)
            )
            data.mocap_pos[model.body("walker").mocapid[0], 1] = self.pedestrian_y(t)
        mj.mj_forward(model, data)


def build(m):
    spec = mj.MjSpec.from_file(str(ROOT / "model/scene_local.xml"))
    w = spec.worldbody

    def geom(parent, typ, pos, size, color, name="", solid=False):
        return parent.add_geom(
            name=name,
            type=getattr(mj.mjtGeom, "mjGEOM_" + typ),
            pos=pos,
            size=size,
            rgba=(*color, 1),
            contype=int(solid),
            conaffinity=int(solid),
        )

    def box(pos, size, color, name="", solid=False):
        return geom(w, "BOX", pos, size, color, name, solid)

    navy = (0.10, 0.24, 0.33)
    white = (0.94, 0.92, 0.81)
    teal = (0.12, 0.54, 0.53)

    def person(parent, x, y, color):
        for dy in [-0.009, 0.009]:
            geom(parent, "CAPSULE", (x, y + dy, 0.029), (0.006, 0.021, 0), navy)
        geom(parent, "CAPSULE", (x, y, 0.079), (0.017, 0.021, 0), color)
        geom(parent, "SPHERE", (x, y, 0.135), (0.016, 0, 0), (0.89, 0.68, 0.48))

    length = max(0.36, max(m.stations) + 0.12)
    box(
        (length / 2 - 0.05, 0, -0.0018),
        (length / 2 + 0.10, 0.085, 0.002),
        (0.41, 0.49, 0.51),
    )
    box(
        (length / 2 - 0.04, -0.135, 0),
        (length / 2 + 0.13, 0.047, 0.001),
        (0.76, 0.72, 0.63),
    )
    # Campus frontage behind the path, leaving the route and crossing visible.
    for i, x in enumerate([-0.09, length * 0.48, length + 0.05]):
        face = (0.72, 0.62, 0.48) if i == 1 else (0.65, 0.71, 0.72)
        box((x, -0.32, 0.084), (0.070, 0.040, 0.084), face, solid=True)
        box((x, -0.32, 0.17), (0.077, 0.047, 0.004), navy)
        box((x, -0.278, 0.044), (0.016, 0.002, 0.044), teal)
        for dx in (-0.047, 0, 0.047):
            box((x + dx, -0.278, 0.123), (0.014, 0.002, 0.018), (0.23, 0.38, 0.46))
    for side in [-1, 1]:
        box(
            (length / 2 - 0.03, side * 0.088, 0.002),
            (length / 2 + 0.1, 0.003, 0.002),
            white,
        )
    for x in [-0.12, length + 0.04]:
        box((x, -0.135, 0.018), (0.029, 0.021, 0.018), (0.53, 0.32, 0.21), solid=True)
        geom(
            w, "ELLIPSOID", (x, -0.135, 0.058), (0.03, 0.024, 0.036), (0.20, 0.49, 0.29)
        )
    for i, x in enumerate(m.stations):
        if m.task == "welcome":
            a = m.angles[i]
            radius = [0.22, 0.22, 0.33][i]
            px, py = radius * math.cos(a), radius * math.sin(a)
            person(w, px, py, [teal, (0.65, 0.34, 0.16), (0.55, 0.34, 0.63)][i])
            geom(w, "SPHERE", (px, py, 0.167), (0.008, 0, 0), white, f"status{i}")
        else:
            box((x, 0, 0.0006), (0.012, 0.036, 0.0006), (0.34, 0.73, 0.77))
            box((x, -0.119, 0.052), (0.031, 0.018, 0.052), navy, solid=True)
            box((x, -0.098, 0.059), (0.026, 0.002, 0.037), white)
            for k in range(i + 1):
                box((x - 0.012 + 0.009 * k, -0.095, 0.062), (0.002, 0.001, 0.013), teal)
            box((x, -0.096, 0.093), (0.022, 0.003, 0.005), white, f"status{i}")
    if m.task == "crossing":
        for x in np.linspace(m.line + 0.009, m.line + 0.06, 6):
            box((x, 0, 0.0006), (0.0025, 0.082, 0.0006), white)
        box((m.line, 0, 0.0008), (0.002, 0.084, 0.0008), (1, 0.69, 0.14))
        box((m.line, -0.119, 0.073), (0.005, 0.005, 0.073), navy, solid=True)
        box((m.line, -0.119, 0.151), (0.013, 0.011, 0.021), navy, solid=True)
        geom(w, "SPHERE", (m.line, -0.106, 0.153), (0.009, 0, 0), white, "signal")
        walker = w.add_body(name="walker", mocap=True, pos=(m.line + 0.034, -0.19, 0))
        person(walker, 0, 0, (0.82, 0.36, 0.13))
    model = spec.compile()
    floor = model.geom("floor")
    floor.matid[0] = -1
    floor.rgba[:] = (0.51, 0.61, 0.49, 1)
    model.actuator_gainprm[:, 0] = 3
    model.actuator_biasprm[:, 1:3] = [-3, -0.1]
    return model


class LiveView:
    def __init__(self, model, data, mission):
        import mujoco.viewer

        self.window = mujoco.viewer.launch_passive(model, data)
        self.window.cam.azimuth = 228
        self.window.cam.elevation = -26
        self.window.cam.distance = 0.72
        self.window.cam.lookat[:] = [
            0.12 if mission.task == "welcome" else max(mission.stations) * 0.48,
            0,
            0.08,
        ]
        self.start = monotonic()

    def frame(self, data, mission, obs):
        if self.window.is_running():
            self.window.sync()
            sleep(max(0, self.start + obs.time - monotonic()))

    def finish(self, data, mission, obs, success):
        self.frame(data, mission, obs)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--task", choices=["all", *TASKS], default="all")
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
    for task in TASKS if args.task == "all" else [args.task]:
        for seed in range(args.seed, args.seed + args.count):
            m = CampusMission(task, seed)
            model = build(m)
            stem = args.out / f"{task}-{seed}"
            if args.video and seed == args.seed:
                from campus_video import CampusVideo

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
