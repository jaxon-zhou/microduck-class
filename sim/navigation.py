"""Seeded fork, physical barriers and a CPU-only overhead colour sensor."""

from dataclasses import dataclass
import math
import random
from time import perf_counter

import mujoco as mj
import numpy as np

from navigation_policy import CAMERA, Navigator, RouteUnavailable, plan_route, read_sign
from .campus_scene import campus_spec, compile_campus
from .course import DT, Gait

ROAD = (0.49, 0.52, 0.53)
ORANGE = (0.97, 0.51, 0.08)
INK = (0.12, 0.23, 0.27)
COLORS = {"blue": (0.12, 0.42, 0.96), "pink": (0.95, 0.25, 0.65)}


@dataclass(frozen=True)
class Layout:
    seed: int
    fork: float
    tips: tuple
    barriers: tuple
    colors: tuple
    request: str

    @classmethod
    def generate(cls, seed):
        r = random.Random(seed)
        fork = r.uniform(0.415, 0.460)
        tips = tuple(
            (r.uniform(0.74, 0.81), sign * r.uniform(0.17, 0.25)) for sign in (1, -1)
        )
        side = r.choice((-1, 1))
        x = r.uniform(0.195, 0.24)
        bars = (
            (x, side * r.uniform(0.049, 0.063), 0.014, r.uniform(0.072, 0.085)),
            (x + r.uniform(0.05, 0.10), side * r.uniform(0.155, 0.183), 0.013, 0.020),
        )
        colors = tuple(r.sample(list(COLORS), 2))
        return cls(seed, fork, tips, bars, colors, r.choice(list(COLORS)))

    @property
    def goal(self):
        return self.tips[self.colors.index(self.request)]


def build_layout(layout):
    spec = campus_spec()
    w = spec.worldbody

    def box(name, pos, size, color, *, yaw=0.0, physical=False, sensor=True):
        return w.add_geom(
            name=name,
            type=mj.mjtGeom.mjGEOM_BOX,
            pos=pos,
            size=size,
            quat=(math.cos(yaw / 2), 0, 0, math.sin(yaw / 2)),
            rgba=(*color, 1),
            group=int(sensor),
            contype=int(physical),
            conaffinity=int(physical),
        )

    box("court", (0.160, 0, 0.0003), (0.286, 0.278, 0.0003), ROAD)
    box("junction", (0.42, 0, 0.0006), (0.13, 0.165, 0.0003), ROAD)
    for i, ((x, y), color) in enumerate(zip(layout.tips, layout.colors)):
        dx = x - layout.fork
        theta = math.atan2(y, dx)
        box(
            f"branch{i}",
            ((layout.fork + x) / 2, y / 2, 0.0008),
            (math.hypot(dx, y) / 2 + 0.045, 0.099, 0.0003),
            ROAD,
            yaw=theta,
        )
        for j in range(1, 6):
            f = j / 6
            box(
                f"dash{i}_{j}",
                (layout.fork + dx * f, y * f, 0.0015),
                (0.011, 0.002, 0.0003),
                (0.88, 0.84, 0.66),
                yaw=theta,
                sensor=False,
            )
        box(f"plaza{i}", (x, y, 0.0012), (0.081, 0.082, 0.0004), ROAD)
        box(f"marker{i}", (x, y, 0.002), (0.039, 0.039, 0.0004), COLORS[color])
        box(
            f"counter{i}",
            (x + 0.092, y, 0.051),
            (0.017, 0.046, 0.051),
            INK,
            sensor=False,
        )
        box(f"post{i}", (x + 0.15, y, 0.125), (0.004, 0.005, 0.125), INK, sensor=False)
        box(
            f"sign{i}",
            (x + 0.145, y, 0.233),
            (0.005, 0.057, 0.038),
            COLORS[color],
            sensor=False,
        )
    for i, (x, y, hx, hy) in enumerate(layout.barriers):
        box(f"barrier{i}", (x, y, 0.038), (hx, hy, 0.038), ORANGE, physical=True)
        for side in (-1, 1):
            box(
                f"stripe{i}_{side}",
                (x - hx - 0.0006, y + side * hy * 0.5, 0.040),
                (0.001, hy * 0.12, 0.026),
                (0.99, 0.94, 0.78),
                sensor=False,
            )
            box(
                f"foot{i}_{side}",
                (x, y + side * hy * 0.76, 0.004),
                (0.020, 0.011, 0.004),
                INK,
                sensor=False,
            )
            box(
                f"beacon{i}_{side}",
                (x, y + side * hy * 0.74, 0.086),
                (0.006, 0.006, 0.010),
                (1.0, 0.79, 0.11),
                sensor=False,
            )
    for j in range(6):
        box(
            f"tile{j}",
            (-0.09 + j * 0.093, 0, 0.00095),
            (0.0007, 0.276, 0.00015),
            (0.60, 0.61, 0.58),
            sensor=False,
        )
    # Small, non-colliding campus buildings behind the lanes.
    for i, (x, y) in enumerate(((0.07, -0.31), (0.46, -0.31), (0.76, 0.36))):
        box(
            f"hall{i}",
            (x, y, 0.067),
            (0.074, 0.034, 0.067),
            (0.67, 0.63, 0.53),
            sensor=False,
        )
        box(f"roof{i}", (x, y, 0.138), (0.081, 0.039, 0.005), INK, sensor=False)
        for j in range(3):
            box(
                f"window{i}_{j}",
                (x + (j - 1) * 0.041, y + 0.035, 0.090),
                (0.014, 0.002, 0.020),
                (0.20, 0.44, 0.51),
                sensor=False,
            )
    for i, (x, y) in enumerate(((0.15, 0.31), (0.52, 0.28), (0.59, -0.29))):
        box(
            f"trunk{i}",
            (x, y, 0.045),
            (0.009, 0.009, 0.045),
            (0.44, 0.31, 0.20),
            sensor=False,
        )
        w.add_geom(
            name=f"tree{i}",
            type=mj.mjtGeom.mjGEOM_ELLIPSOID,
            pos=(x, y, 0.12),
            size=(0.035, 0.031, 0.051),
            rgba=(0.18, 0.46, 0.30, 1),
            contype=0,
            conaffinity=0,
        )
    return compile_campus(spec)


def overhead_rgb(model, data):
    """Orthographic first-hit colours of map surfaces, no OpenGL or object IDs given to the policy."""
    image = np.empty((CAMERA.height, CAMERA.width, 3), dtype=np.uint8)
    image[:] = (92, 139, 82)
    groups = np.array((0, 1, 0, 0, 0, 0), dtype=np.uint8)
    geom = np.empty(1, dtype=np.int32)
    origin = np.array([0.0, 0.0, 0.5])
    down = np.array([0.0, 0.0, -1.0])
    colors = np.rint(255 * model.geom_rgba[:, :3]).astype(np.uint8)
    for row in range(CAMERA.height):
        for col in range(CAMERA.width):
            origin[:2] = CAMERA.world((row, col))
            if mj.mj_ray(model, data, origin, down, groups, True, -1, geom) >= 0:
                image[row, col] = colors[geom[0]]
    return image


def near_field_rgb(model, data):
    # Rays start at the real head-mounted optical site; +X is forward in
    # this site's frame. Buildings/road/barriers can occlude the sign.
    site = data.site("head_camera")
    rotation = site.xmat.reshape(3, 3)
    groups = np.array((1, 1, 0, 0, 0, 0), np.uint8)
    geom = np.empty(1, np.int32)
    image = np.zeros((5, 7, 3), np.uint8)
    for r, pitch in enumerate(np.linspace(0.21, -0.21, 5)):
        for c, bearing in enumerate(np.linspace(0.34, -0.34, 7)):
            ray = rotation @ (1.0, bearing, pitch)
            ray /= np.linalg.norm(ray)
            distance = mj.mj_ray(model, data, site.xpos, ray, groups, True, -1, geom)
            if 0 <= distance <= 0.21:
                image[r, c] = np.rint(255 * model.geom_rgba[geom[0], :3])
    return image


def episode(layout, model, draw=None, planner=plan_route, driver=Navigator):
    start = perf_counter()
    data = mj.MjData(model)
    mj.mj_resetDataKeyframe(model, data, model.key("STAND").id)
    mj.mj_forward(model, data)
    rgb = overhead_rgb(model, data)
    events = []
    try:
        path = planner(rgb, layout.request)
    except RouteUnavailable as error:
        path = []
        events.append({"event": "no_route", "t": 0.0, "reason": str(error)})
    nav = driver(path) if path else None
    gait = Gait(model)
    base = model.body("trunk_base").id
    obstacles = {model.geom(f"barrier{i}").id for i in range(len(layout.barriers))}
    history = []
    trace = []
    lowered = False
    verified = False
    seen = None
    low_time = stand_time = 0.0
    max_yaw = 0.0
    status = "running" if nav is not None else "no_route"
    speed = 0.0
    xy = (0.0, 0.0)
    minimum_gap = math.inf
    max_side_command = 0.0
    stage = "start"
    cleared = False
    at_fork = False
    for tick in range(4501):
        t = tick * DT
        rot = data.xmat[base]
        yaw = math.atan2(rot[3], rot[0])
        max_yaw = max(max_yaw, abs(yaw))
        xy = tuple(map(float, data.qpos[:2]))
        height = float(data.qpos[2])
        if not cleared and xy[0] > max(b[0] + b[2] for b in layout.barriers):
            cleared = True
            events.append({"event": "passed_barriers", "t": round(t, 2), "xy": xy})
        if not at_fork and xy[0] > layout.fork + 0.09:
            at_fork = True
            events.append(
                {
                    "event": "branch_entered",
                    "t": round(t, 2),
                    "xy": xy,
                    "body_yaw_deg": round(math.degrees(yaw), 1),
                }
            )
        history.append(xy)
        if len(history) > 11:
            history.pop(0)
        if len(history) == 11:
            speed = math.dist(xy, history[0]) / 0.20
        dist = math.dist(xy, layout.goal)
        if nav is not None and nav.phase == "scan" and tick % 4 == 0:
            seen = read_sign(near_field_rgb(model, data))
            if seen == layout.request and not verified and dist <= 0.065:
                verified = True
                events.append(
                    {"event": "sign_verified", "color": seen, "t": round(t, 2)}
                )
        if dist <= 0.065 and speed < 0.022:
            low_time = low_time + DT if height < 0.099 else 0.0
            if verified and low_time >= 0.20 and not lowered:
                lowered = True
                events.append(
                    {
                        "event": "squat_verified",
                        "t": round(t, 2),
                        "height_m": round(height, 4),
                    }
                )
            stand_time = stand_time + DT if lowered and height > 0.110 else 0.0
        else:
            low_time = stand_time = 0.0
        if status == "running" and stand_time >= 0.50:
            status = "delivered"
            events.append(
                {
                    "event": "standing_receipt",
                    "t": round(t, 2),
                    "height_m": round(height, 4),
                }
            )
        if height < 0.077 or rot[8] < 0.68:
            status = "fall"
        rr, cc = CAMERA.grid(xy)
        if not (0 <= rr < CAMERA.height and 0 <= cc < CAMERA.width) or np.array_equal(
            rgb[rr, cc], (92, 139, 82)
        ):
            status = "off_road"
        if sum(data.warning.number):
            status = "physics_warning"
        for bx, by, hx, hy in layout.barriers:
            gap = math.hypot(
                max(0.0, abs(xy[0] - bx) - hx), max(0.0, abs(xy[1] - by) - hy)
            )
            minimum_gap = min(minimum_gap, gap)
        if tick % 10 == 0 or status != "running" or tick == 4500:
            trace.append(
                [
                    round(t, 2),
                    round(xy[0], 4),
                    round(xy[1], 4),
                    round(math.degrees(yaw), 1),
                    round(height, 4),
                ]
            )
        snap = dict(
            t=t,
            xy=xy,
            yaw=yaw,
            height=height,
            speed=speed,
            phase=nav.phase if nav is not None else "plan",
            index=nav.index if nav is not None else 0,
            status=status,
            dist=dist,
        )
        if status == "running" and tick == 4500:
            status = "timeout"
            snap["status"] = status
        if draw and (tick % 2 == 0 or status != "running"):
            draw(data, layout, rgb, path, trace, snap)
        if status != "running":
            break
        command = (
            nav.act(xy, yaw, height, speed, seen == layout.request)
            if t >= 0.60
            else None
        )
        if nav.phase != stage:
            stage = nav.phase
            events.append({"event": stage, "t": round(t, 2)})
        if command:
            max_side_command = max(max_side_command, abs(command.side))
            gait.apply(
                data,
                (command.forward, command.head_yaw),
                turn=command.turn,
                side=command.side,
                crouch=command.crouch,
            )
        # Inspect every physics substep near the barrier, including brief foot contacts.
        if abs(xy[0] - layout.barriers[0][0]) < 0.28:
            for _ in range(10):
                mj.mj_step(model, data)
                if any(obstacles.intersection(c.geom) for c in data.contact):
                    status = "collision"
                    break
        else:
            mj.mj_step(model, data, nstep=10)
    return dict(
        seed=layout.seed,
        success=status == "delivered",
        status=status,
        requested=layout.request,
        station_colors=layout.colors,
        stations=layout.tips,
        barriers=layout.barriers,
        fork_x=layout.fork,
        identified_xy=path[-1] if path else None,
        goal_xy=layout.goal,
        final_xy=xy,
        sim_s=round(t, 2),
        elapsed_s=round(perf_counter() - start, 3),
        max_body_turn_deg=round(math.degrees(max_yaw), 1),
        min_trunk_center_barrier_gap_m=round(minimum_gap, 4),
        max_side_command=round(max_side_command, 2),
        events=events,
        path=path,
        trace=trace,
    )
