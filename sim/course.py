"""CPU simulation, task observations and scoring for the campus courier course."""

import math
import random
from collections import deque
from pathlib import Path
from time import perf_counter

import mujoco as mj
import numpy as np

from student_policy import Parameters, act
from .observations import Observation

DT = 0.02  # student policy at 50 Hz, physics at 500 Hz
TASKS = ("welcome", "dock", "crossing", "relay")
LIMIT = dict(welcome=10, dock=15, crossing=23, relay=34)
ROOT = Path(__file__).resolve().parents[1]


def build_model():
    model = mj.MjModel.from_xml_path(str(ROOT / "model" / "scene_local.xml"))
    model.actuator_gainprm[:, 0] = 3.0
    model.actuator_biasprm[:, 1:3] = [-3.0, -0.10]
    assert abs(model.opt.timestep * 10 - DT) < 1e-9
    return model


class Mission:
    def __init__(self, task, seed):
        rng = random.Random(seed)
        self.task = task
        self.seed = seed
        self.friction = rng.uniform(0.82, 1.05)
        self.line = rng.uniform(0.10, 0.13)
        self.green_time = rng.uniform(7.2, 8.4)
        sign = rng.choice([-1, 1])
        self.angles = [sign * s * rng.uniform(0.28, 0.55) for s in (1, -1, 1)]
        if task == "relay":
            self.stations = np.cumsum(
                [rng.uniform(0.068, 0.089) for _ in range(3)]
            ).tolist()
            self.dwell = [0.5, 1.0, 0.7]
        elif task == "crossing":
            self.stations, self.dwell = [self.line + rng.uniform(0.068, 0.09)], [0.65]
        elif task == "dock":
            self.stations, self.dwell = [rng.uniform(0.115, 0.185)], [0.75]
        else:
            self.stations, self.dwell = [0.0] * 3, [0.45] * 3
        self.stage = 0
        self.held = self.wait = 0.0
        self.waited = self.crossed = self.red_violation = False
        self.fell = False
        self.events = []

    @property
    def index(self):
        return min(self.stage, len(self.stations) - 1)

    def observe(self, t, x, y, speed, yaw):
        return Observation(
            self.task,
            t,
            x,
            y,
            speed,
            yaw,
            self.angles[self.index],
            self.stations[self.index],
            self.line,
            self.task == "crossing" and t < self.green_time,
            self.index + 1,
        )

    def event(self, name, t):
        self.events.append({"event": name, "t": round(t, 2)})

    def update(self, obs, height, upright):
        if height < 0.082 or upright < 0.70:
            self.fell = True
            self.event("fall", obs.time)
            return
        if self.task == "crossing":
            in_wait_area = (
                self.line - 0.046 <= obs.x <= self.line - 0.006 and abs(obs.y) < 0.035
            )
            if obs.red and in_wait_area and abs(obs.speed) < 0.012:
                self.wait += DT
                if not self.waited and self.wait >= 0.4 - 1e-8:
                    self.waited = True
                    self.event("yielded", obs.time)
            else:
                self.wait = 0.0
            if obs.x >= self.line and not self.crossed:
                self.crossed = True
                self.red_violation = obs.red
                self.event("crossed_red" if obs.red else "crossed_green", obs.time)
        if self.task == "welcome":
            on_target = (
                abs(obs.head_yaw - obs.target_angle) <= math.radians(5)
                and math.hypot(obs.x, obs.y) < 0.018
            )
        else:
            on_target = (
                abs(obs.x - obs.station_x) <= 0.012
                and abs(obs.y) <= 0.035
                and abs(obs.speed) < 0.012
            )
        self.held = self.held + DT if on_target else 0
        if self.held >= self.dwell[self.index] - 1e-8:
            self.event("station_" + str(self.stage + 1), obs.time)
            self.stage += 1
            self.held = 0

    def points(self):
        if self.task == "crossing":
            return (
                0
                if self.fell
                else 35 * int(self.waited)
                + 30 * int(self.crossed and not self.red_violation)
                + 35 * self.stage
            )
        return 0 if self.fell else round(100 * self.stage / len(self.stations))


class Gait:
    """A bounded joint-target oscillator; the floating base moves through contact."""

    frequency = 1.85
    stride = -0.14
    knee_bend = 0.75
    lift_exponent = 2  # zero slope at lift-off and touchdown
    hip_bias = 0.05
    roll_amplitude = 0.26
    roll_phase = -1.57

    def __init__(self, model):
        self.base = model.key("STAND").ctrl.copy()
        self.power = self.phase = self.direction = self.turn = 0.0
        self.side = self.crouch = 0.0

    def apply(self, data, command, *, turn=0.0, nod=0.0, side=0.0, crouch=0.0):
        power, yaw = command
        if not all(map(math.isfinite, (power, yaw, turn, nod, side, crouch))):
            raise ValueError("Policy returned a non-finite command")
        power = min(max(power, -1.0), 1.0)
        turn = min(max(turn, -1.0), 1.0)
        side = min(max(side, -1.0), 1.0)
        amplitude = max(abs(power), abs(turn), abs(side))
        self.power += np.clip(amplitude - self.power, -DT / 0.32, DT / 0.32)
        if amplitude:
            self.direction = power / amplitude
        self.turn += np.clip(turn - self.turn, -0.12, 0.12)
        self.side += min(max(side - self.side, -0.09), 0.09)
        self.crouch += min(max(min(max(crouch, 0), 1) - self.crouch, -0.03), 0.03)
        data.ctrl[:] = self.base
        data.ctrl[7] = np.clip(yaw, -0.7, 0.7)
        data.ctrl[6] += np.clip(nod, -0.45, 0.45)
        if self.crouch:
            for offset, sign in ((0, 1), (9, -1)):
                bend = sign * 0.83 * self.crouch
                data.ctrl[offset + 2 : offset + 5] += (bend / 2, bend, bend / 2)
        if self.power <= 1e-8:
            self.phase = 0.0
            return
        a = self.phase
        for offset, side in ((0, 1), (9, -1)):
            swing = max(0, math.cos(a) * side)
            knee = self.knee_bend * swing**self.lift_exponent
            hip = (
                self.direction * self.stride * math.sin(a) * side
                + 0.5 * knee
                + self.direction * self.hip_bias
            )
            # Twist each supporting leg in opposition. Keep the smaller hip-yaw
            # excursion during translation; in-place turns can use a wider arc.
            yaw_range = 0.10 - 0.065 * abs(self.direction)
            if abs(self.side) > 0.01:
                # Both planted hips bias the trunk toward the commanded yaw;
                # without this a long lateral traverse tends to spin the body.
                yaw_range = 0.055
                data.ctrl[offset] += 0.12 * self.turn
            data.ctrl[offset] -= self.turn * yaw_range * math.sin(a) * side
            data.ctrl[offset + 1] += (
                self.power * self.roll_amplitude * math.sin(a + self.roll_phase)
            )
            data.ctrl[offset + 1] += 0.050 * self.side * math.sin(a) * side
            data.ctrl[offset + 2] += side * self.power * hip
            data.ctrl[offset + 3] += side * self.power * knee
            data.ctrl[offset + 4] += side * self.power * (knee - hip)
        self.phase += math.tau * self.frequency * DT


CampusGait = Gait  # Compatible with earlier course notebooks.


def run(
    model,
    task,
    seed,
    params=Parameters(),
    policy=act,
    recorder=None,
    mission=None,
    data=None,
):
    start = perf_counter()
    campus = mission is not None
    mission = mission if campus else Mission(task, seed)
    model.geom("floor").friction[0] = mission.friction
    if data is None:
        data = mj.MjData(model)
    mj.mj_resetDataKeyframe(model, data, model.key("STAND").id)
    mj.mj_forward(model, data)
    head = model.jnt_qposadr[model.joint("head_yaw").id]
    trunk = model.body("trunk_base").id
    gait = Gait(model)
    xs = deque([float(data.qpos[0])], maxlen=11)
    ys = deque([float(data.qpos[1])], maxlen=11)
    speed = 0.0
    path = 0.0
    minimum_height = float(data.qpos[2])
    max_tilt = 0.0
    pitch_joint = model.jnt_qposadr[model.joint("head_pitch").id]

    def observation(t, x, y, speed):
        args = (t, x, y, speed, float(data.qpos[head]))
        if not campus:
            return mission.observe(*args)
        rotation = data.xmat[trunk]
        return mission.observe(
            *args,
            planar_speed=math.hypot(
                speed, (ys[-1] - ys[0]) / (max(1, len(ys) - 1) * DT)
            ),
            heading=math.atan2(rotation[3], rotation[0]),
            head_pitch=float(data.qpos[pitch_joint] - gait.base[6]),
        )

    obs = observation(0, 0, 0, 0)
    for tick in range(round((60 if campus else LIMIT[task]) / DT)):
        if campus:
            mission.sync(model, data, obs.time)
        if recorder and tick % 2 == 0:
            recorder.frame(data, mission, obs)
        command = policy(obs, params) if obs.time >= 0.6 else (0.0, 0.0)
        if campus:
            mission.confirm = len(command) >= 3 and bool(command[2])
        power, yaw = command[:2]
        if not campus and power < 0:
            power = 0.0
        gait.apply(
            data,
            (power, yaw),
            turn=getattr(command, "turn", 0.0),
            nod=getattr(command, "nod", 0.0),
            side=getattr(command, "side", 0.0),
        )
        mj.mj_step(model, data, nstep=10)
        x, y = map(float, data.qpos[:2])
        path += math.hypot(x - obs.x, y - obs.y)
        xs.append(x)
        ys.append(y)
        speed = (xs[-1] - xs[0]) / ((len(xs) - 1) * DT)
        obs = observation((tick + 1) * DT, x, y, speed)
        upright = float(data.xmat[trunk, 8])
        minimum_height = min(minimum_height, float(data.qpos[2]))
        max_tilt = max(max_tilt, math.degrees(math.acos(np.clip(upright, -1, 1))))
        if campus and task == "dock" and mission.phase == "park":
            mission.measure_parking(model, data)
        mission.update(obs, float(data.qpos[2]), upright)
        if mission.fell or mission.stage == len(mission.stations):
            break
        # Refresh the observation if this tick advanced the task.
        obs = observation(obs.time, x, y, speed)
    warnings = int(sum(data.warning.number))
    score = mission.points()
    success = score == 100 and not warnings
    if recorder and campus:
        mission.sync(model, data, obs.time)
        recorder.finish(data, mission, obs, success)
    elif recorder:
        recorder.frame(data, mission, obs)
    return dict(
        task=task,
        seed=seed,
        success=success,
        score=score,
        sim_s=round(obs.time, 2),
        stations=mission.stage,
        total_stations=len(mission.stations),
        targets_m=mission.stations if task != "welcome" else [],
        **(
            {
                "parking_target_xy_m": [mission.stations[0], mission.station_y],
                "parking_error_mm": round(
                    1000 * math.hypot(obs.x - obs.station_x, obs.y - mission.station_y),
                    2,
                ),
            }
            if campus and task == "dock"
            else {}
        ),
        targets_deg=np.rad2deg(mission.angles).tolist() if task == "welcome" else [],
        position_m=[round(obs.x, 5), round(obs.y, 5)],
        path_m=round(path, 4),
        end_error_mm=(
            round(1000 * (obs.x - obs.station_x), 2) if task != "welcome" else None
        ),
        min_height_m=round(minimum_height, 4),
        max_tilt_deg=round(max_tilt, 2),
        red_violations=int(mission.red_violation),
        fell=mission.fell,
        warnings=warnings,
        events=mission.events,
        wall_s=round(perf_counter() - start, 3),
    )
