"""Interactive campus replay, adapted from the teaching assistant's classroom demo."""

import argparse
import json
import math
from copy import copy
from dataclasses import replace
from pathlib import Path
from queue import Empty, SimpleQueue
from tempfile import mkdtemp
from time import monotonic, sleep

import glfw
import mujoco as mj
import mujoco.viewer
import numpy as np

from sim.campus_scene import CampusMission, build
from sim.course import TASKS, run
from student_policy import Parameters, campus_act


class RestartTrial(Exception):
    """Discard the current trial and start from the same seed."""


class WindowClosed(Exception):
    """Stop advancing physics when the viewer is closed."""


class ClassroomView:
    def __init__(
        self, window, display_model, display_data, model, task, seed, keys, center_x
    ):
        self.window = window
        self.display_model = display_model
        self.display_data = display_data
        self.model = model
        self.task = task
        self.seed = seed
        self.keys = keys
        self.center_x = center_x
        self.next_margin_mm = round(1000 * Parameters().stop_margin)
        self.trial = 0
        self.state_spec = mj.mjtState.mjSTATE_INTEGRATION
        self.state = None

    def overview(self):
        with self.window.lock():
            cam = self.window.cam
            cam.type = mj.mjtCamera.mjCAMERA_FREE
            cam.fixedcamid = cam.trackbodyid = -1
            cam.azimuth, cam.elevation, cam.distance = 228, -26, 0.72
            cam.lookat[:] = (self.center_x, 0, 0.08)
            if self.task == "dock":
                m = CampusMission("dock", self.seed)
                cam.azimuth, cam.elevation, cam.distance = (
                    (92 if m.side > 0 else -88),
                    -56,
                    0.94,
                )
                cam.lookat[:] = (m.marker_x * 0.52, m.station_y * 0.35, 0.047)

    def begin(self):
        self.trial += 1
        self.margin_mm = self.next_margin_mm
        self.paused_at = None
        self.start_wall = monotonic()
        self.last_draw = float("-inf")
        print(
            f"Trial {self.trial}: {self.task}, seed {self.seed}, "
            f"stop margin {self.margin_mm} mm",
            flush=True,
        )
        return replace(Parameters(), stop_margin=self.margin_mm / 1000)

    def poll(self, *, allow_pause):
        if not self.window.is_running():
            raise WindowClosed
        restart = False
        changed = False
        while True:
            try:
                key = self.keys.get_nowait()
            except Empty:
                break
            if key == glfw.KEY_R:
                restart = True
            elif key == glfw.KEY_HOME:
                self.overview()
                changed = True
            elif key == glfw.KEY_P and allow_pause:
                now = monotonic()
                if self.paused_at is None:
                    self.paused_at = now
                else:
                    self.start_wall += now - self.paused_at
                    self.paused_at = None
                changed = True
            elif key in (glfw.KEY_LEFT_BRACKET, glfw.KEY_RIGHT_BRACKET):
                delta = 2 if key == glfw.KEY_RIGHT_BRACKET else -2
                self.next_margin_mm = max(0, min(40, self.next_margin_mm + delta))
                # Brackets are also native viewer camera shortcuts.
                self.overview()
                changed = True
        if restart:
            raise RestartTrial
        return changed

    def show_status(self, mission, obs, result=None):
        if result is None:
            status = "Paused" if self.paused_at is not None else "Running"
        else:
            status = "PASS" if result["success"] else "FAIL"
        signal = ""
        if self.task == "crossing":
            light = "red" if obs.red else "green"
            occupancy = "occupied" if obs.occupied else "clear"
            signal = f"\nLight: {light} | Crossing: {occupancy}"
        if self.task == "dock":
            signal = f"\nBay: {'left' if mission.side>0 else 'right'} | center error: {100*math.hypot(obs.x-obs.station_x,obs.y-obs.station_y):.1f} cm"
        hud = (
            f"{self.task} | seed {self.seed} | trial {self.trial}\n"
            f"{status} | {obs.time:.2f} s | {mission.points()}/100\n"
            f"Receipts: {mission.stage}/{len(mission.stations)}{signal}\n"
            f"Action: {obs.phase} | body: {math.degrees(obs.heading):+.0f} deg\n"
            f"Stop margin: {self.margin_mm} mm | next: {self.next_margin_mm} mm\n"
            "P: pause/resume | R: replay | Home: overview\n"
            "[ / ]: next stop margin -/+ 2 mm"
        )
        if result is not None and result["end_error_mm"] is not None:
            hud += f"\nFinal position error: {result['end_error_mm']:+.2f} mm"
        self.window.set_texts((None, None, hud, None))

    def frame(self, data, mission, obs, *, force=False):
        self.poll(allow_pause=True)
        self.last_obs = obs
        now = monotonic()
        # On software renderers let physics catch up between expensive redraws.
        # Continue polling keys on every frame and always present pauses and results.
        if (
            not force
            and self.paused_at is None
            and now - self.start_wall - obs.time > 0.08
            and now - self.last_draw < 0.16
        ):
            return
        self.last_draw = now
        # Keep native viewer edits out of the scored simulation state.
        with self.window.lock():
            self.display_model.geom_rgba[:] = self.model.geom_rgba
            if self.state is None:
                self.state = np.empty(mj.mj_stateSize(self.model, self.state_spec))
            mj.mj_getState(self.model, data, self.state, self.state_spec)
            mj.mj_setState(
                self.display_model, self.display_data, self.state, self.state_spec
            )
            mj.mj_forward(self.display_model, self.display_data)
        self.show_status(mission, obs)
        self.window.sync()
        while True:
            if self.poll(allow_pause=True):
                self.show_status(mission, obs)
            remaining = self.start_wall + obs.time - monotonic()
            if self.paused_at is None and remaining <= 0:
                return
            if self.paused_at is not None:
                self.window.sync()
            sleep(0.02 if self.paused_at is not None else min(0.02, remaining))

    def finish(self, data, mission, obs, success):
        self.frame(data, mission, obs, force=True)

    def wait_for_replay(self, mission, result):
        self.show_status(mission, self.last_obs, result)
        while True:
            if self.poll(allow_pause=False):
                self.show_status(mission, self.last_obs, result)
            self.window.sync()
            sleep(0.04)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--task", choices=(*TASKS, "navigation"), default="crossing")
    parser.add_argument("--seed", type=int, default=100)
    parser.add_argument(
        "--once",
        action="store_true",
        help="close after the first completed trial (class demo or platform check)",
    )
    parser.add_argument(
        "--out", type=Path, help="save completed trials in a new session folder"
    )
    args = parser.parse_args()
    session = None
    if args.out:
        args.out.mkdir(exist_ok=True, parents=True)
        session = Path(mkdtemp(prefix=f"{args.task}-{args.seed}-", dir=args.out))
        print(f"Trial records: {session}", flush=True)
    if args.task == "navigation":
        from sim.navigation_view import live

        trial = 0

        def save(row):
            nonlocal trial
            trial += 1
            if session:
                (session / f"trial-{trial:03d}.json").write_text(
                    json.dumps(row, indent=2), encoding="utf-8"
                )

        row = live(args.seed, once=args.once, save=save)
        if args.once and row is not None and not row["success"]:
            raise SystemExit(1)
        return
    model = build(CampusMission(args.task, args.seed))
    display_model = copy(model)
    display_data = mj.MjData(display_model)
    mj.mj_resetDataKeyframe(display_model, display_data, display_model.key("STAND").id)
    mj.mj_forward(display_model, display_data)
    keys = SimpleQueue()
    shortcuts = {
        glfw.KEY_P,
        glfw.KEY_R,
        glfw.KEY_HOME,
        glfw.KEY_LEFT_BRACKET,
        glfw.KEY_RIGHT_BRACKET,
    }

    def on_key(key):
        if key in shortcuts:
            keys.put(key)

    with mujoco.viewer.launch_passive(
        display_model,
        display_data,
        key_callback=on_key,
        show_left_ui=True,
        show_right_ui=True,
    ) as window:
        mission = CampusMission(args.task, args.seed)
        center_x = 0.12 if args.task == "welcome" else max(mission.stations) * 0.48
        view = ClassroomView(
            window,
            display_model,
            display_data,
            model,
            args.task,
            args.seed,
            keys,
            center_x,
        )
        while window.is_running():
            view.overview()
            params = view.begin()
            try:
                row = run(
                    model,
                    args.task,
                    args.seed,
                    params=params,
                    policy=campus_act,
                    mission=mission,
                    recorder=view,
                )
                if session:
                    row.update(
                        profile="campus",
                        trial=view.trial,
                        stop_margin_mm=view.margin_mm,
                        receipts=mission.receipts,
                        occupied_violations=int(mission.unsafe),
                    )
                    (session / f"trial-{view.trial:03d}.json").write_text(
                        json.dumps(row, indent=2), encoding="utf-8"
                    )
                print(
                    f"{'PASS' if row['success'] else 'FAIL'}: {row['score']}/100, "
                    f"{row['sim_s']:.2f} simulated seconds, "
                    f"{row['stations']}/{row['total_stations']} receipts",
                    flush=True,
                )
                if args.once:
                    if not row["success"]:
                        raise SystemExit(1)
                    break
                view.wait_for_replay(mission, row)
            except RestartTrial:
                mission = CampusMission(args.task, args.seed)
            except WindowClosed:
                break


if __name__ == "__main__":
    main()
