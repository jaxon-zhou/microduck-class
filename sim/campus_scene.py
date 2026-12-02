"""Campus layout, mission events, and live MuJoCo view."""

import math
import random
from time import monotonic, sleep

import mujoco as mj
import numpy as np

from .course import DT, ROOT, Mission
from .observations import CampusObservation

TURN_BAY = (0.040, 0.050)  # half-widths in metres; includes sideways swing


PARK_HALF = (0.080, 0.084)  # along/across the angled blue bay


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
        self.scan_violation = False
        self.receipts = []
        self.visitor_times = [2.0, 8.0, 14.0]
        self.angles[2] = self.angles[0] * 0.48
        self.phase = {
            "welcome": "face",
            "dock": "pass_marker",
            "crossing": "wait",
            "relay": "approach",
        }[task]
        rng = random.Random(seed + 411)
        self.side = rng.choice((-1, 1))
        self.station_y = self.side * 0.210 if task == "dock" else 0.0
        self.marker_x = self.stations[0] + 0.145
        self.bay_heading = (
            -self.side * math.radians(36)
            if task == "dock"
            else self.side * math.radians(28)
        )
        self.walkers = 1 + rng.randrange(2)
        self.reverse_start = None
        self.last_road_pose = None
        self.soles = None
        self.foot_clearance = -math.inf

    def measure_parking(self, model, data):
        """Minimum signed distance of either foot mesh to the four painted edges."""
        if self.soles is None:
            self.soles = []
            for side in ("left", "right"):
                geom = model.geom(f"{side}_foot_collision").id
                mesh = model.geom_dataid[geom]
                start = model.mesh_vertadr[mesh]
                self.soles.append(
                    (geom, model.mesh_vert[start : start + model.mesh_vertnum[mesh]])
                )
        c, s = math.cos(self.bay_heading), math.sin(self.bay_heading)
        axes = np.array(((c, -s), (s, c)))
        center = (self.stations[0], self.station_y)
        clearance = math.inf
        for geom, vertices in self.soles:
            xy = (
                vertices @ data.geom_xmat[geom].reshape(3, 3).T[:, :2]
                + data.geom_xpos[geom, :2]
            )
            local = (xy - center) @ axes
            clearance = min(clearance, float(np.min(PARK_HALF - np.abs(local))))
        self.foot_clearance = clearance

    def pedestrian_y(self, t, index=0):
        direction = self.side if index == 0 else -self.side
        return direction * float(
            np.clip((t - self.green_time - 3.4 * index) * 0.037, -0.19, 0.19)
        )

    def observe(
        self, t, x, y, speed, yaw, *, heading=0.0, head_pitch=0.0, planar_speed=0.0
    ):
        raw = super().observe(t, x, y, speed, yaw)
        ready = self.task != "welcome" or t >= self.visitor_times[self.index]
        occupied = self.task == "crossing" and any(
            abs(self.pedestrian_y(t, i)) < 0.09 for i in range(self.walkers)
        )
        return CampusObservation(
            **vars(raw),
            ready=ready,
            occupied=occupied,
            phase=self.phase,
            marker_x=self.marker_x,
            heading=heading,
            head_pitch=head_pitch,
            station_y=self.station_y,
            planar_speed=planar_speed,
            guide_angle=-math.copysign(0.60, raw.target_angle),
            target_heading=(
                self.bay_heading
                if self.task == "dock" or (self.task == "relay" and self.index == 2)
                else 0.0
            ),
        )

    def set_phase(self, phase, obs, event):
        self.phase = phase
        self.event(event, obs.time)
        self.events[-1].update(
            x_m=round(obs.x, 4),
            y_m=round(obs.y, 4),
            heading_deg=round(math.degrees(obs.heading), 1),
            head_yaw_deg=round(math.degrees(obs.head_yaw), 1),
            head_pitch_deg=round(math.degrees(obs.head_pitch), 1),
        )

    def update(self, obs, height, upright):
        if height < 0.082 or upright < 0.70:
            self.fell = True
            self.event("fall", obs.time)
            return
        if (
            self.task == "dock"
            and self.phase == "pass_marker"
            and obs.x >= self.marker_x
            and abs(obs.y) < 0.045
        ):
            self.set_phase("brake", obs, "passed_marker")
        if self.task == "dock" and self.phase == "brake":
            self.wait = self.wait + DT if obs.planar_speed < 0.012 else 0.0
            if self.wait >= 0.40:
                self.set_phase("align", obs, "ready_to_reverse")
        if self.task == "dock":
            if self.phase == "align" and abs(
                obs.heading - self.bay_heading
            ) < math.radians(9):
                self.reverse_start = (obs.x, obs.y)
                self.set_phase("reverse", obs, "aligned_with_bay")
            if self.phase == "reverse":
                if self.side * obs.y <= 0.070:
                    self.last_road_pose = (obs.x, obs.y)
                if self.last_road_pose and self.side * obs.y >= 0.108:
                    dx, dy = (
                        obs.x - self.last_road_pose[0],
                        obs.y - self.last_road_pose[1],
                    )
                    back = -(dx * math.cos(obs.heading) + dy * math.sin(obs.heading))
                    if (
                        obs.station_x - 0.055 <= obs.x <= obs.station_x + 0.22
                        and back >= 0.027
                        and obs.x < self.reverse_start[0] - 0.028
                        and abs(obs.heading - self.bay_heading) < math.radians(23)
                    ):
                        self.set_phase("park", obs, "reversed_across_curb")
                        self.events[-1]["backward_entry_m"] = round(back, 4)
        if self.task == "relay" and self.index == 2 and self.phase == "approach":
            if abs(obs.x - obs.station_x) < 0.030 and abs(obs.speed) < 0.010:
                self.wait += DT
                if self.wait >= 0.5:
                    self.set_phase("align", obs, "entered_turn_bay")
            else:
                self.wait = 0.0
        if (
            self.task == "welcome"
            and obs.ready
            and abs(obs.head_yaw - obs.target_angle) <= math.radians(5)
        ):
            if self.phase == "face" and abs(obs.head_pitch) < 0.10:
                self.set_phase("nod", obs, "faced_visitor")
            elif self.phase == "nod" and obs.head_pitch >= 0.22:
                self.set_phase("point", obs, "nodded")
        if (
            self.task == "welcome"
            and self.phase == "point"
            and abs(obs.head_yaw - obs.guide_angle) < math.radians(5)
            and abs(obs.head_pitch) < 0.10
        ):
            self.set_phase("settle", obs, "indicated_route")
        if self.task == "crossing":
            waiting = (
                self.line - 0.046 <= obs.x <= self.line - 0.006 and abs(obs.y) < 0.035
            )
            self.wait = (
                self.wait + DT if waiting and obs.red and abs(obs.speed) < 0.012 else 0
            )
            if waiting and abs(obs.speed) < 0.012:
                if self.phase == "look_left" and obs.head_yaw > 0.29:
                    self.set_phase("look_right", obs, "checked_left")
                elif self.phase == "look_right" and obs.head_yaw < -0.29:
                    self.set_phase("clear", obs, "checked_right")
            if self.wait >= 0.4 - 1e-8 and not self.waited:
                self.waited = True
                self.event("yielded", obs.time)
                self.phase = "look_left"
            if obs.x >= self.line and not self.crossed:
                self.crossed = True
                self.red_violation = obs.red
                self.event("crossed_red" if obs.red else "crossed_green", obs.time)
                if self.phase != "clear":
                    self.scan_violation = True
                    self.event("crossed_without_scan", obs.time)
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
            valid = valid and self.phase == "settle" and abs(obs.head_pitch) <= 0.10
        else:
            valid = error <= 0.012 and abs(obs.y) <= 0.035 and abs(obs.speed) < 0.012
            if self.task == "dock":
                error = math.hypot(obs.x - obs.station_x, obs.y - obs.station_y)
                valid = (
                    self.phase == "park"
                    and self.foot_clearance >= 0
                    and error <= 0.023
                    and obs.planar_speed < 0.014
                    and abs(obs.heading - self.bay_heading) <= math.radians(18)
                )
            elif self.task == "crossing":
                valid = valid and self.phase == "clear"
            elif self.task == "relay" and self.index == 2:
                valid = (
                    self.phase == "align"
                    and error <= TURN_BAY[0]
                    and abs(obs.y) <= TURN_BAY[1]
                    and abs(obs.speed) < 0.012
                    and abs(obs.heading - obs.target_heading) <= math.radians(9)
                )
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
                heading_deg=round(math.degrees(obs.heading), 1),
                speed_m_s=obs.speed,
                planar_speed_m_s=obs.planar_speed,
                **(
                    {"foot_edge_clearance_mm": round(1000 * self.foot_clearance, 2)}
                    if self.task == "dock"
                    else {}
                ),
                error=error,
                error_unit="rad" if self.task == "welcome" else "m",
            )
        )
        self.stage += 1
        if self.task == "welcome":
            self.phase = "face"
        self.event(f"receipt_{self.stage}", obs.time)
        self.held = 0

    def points(self):
        return (
            min(65, super().points())
            if self.unsafe or self.scan_violation
            else super().points()
        )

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
        if self.task == "welcome":
            for side in (-1, 1):
                active = self.phase == "point" and side * self.angles[self.index] < 0
                model.geom(f"guide{side}").rgba[:] = (
                    (1, 0.74, 0.12, 1) if active else (0.12, 0.54, 0.53, 1)
                )
        if self.task == "crossing":
            model.geom("signal").rgba[:] = (
                (1, 0.1, 0.05, 1) if t < self.green_time else (0.1, 0.94, 0.25, 1)
            )
            for i in range(self.walkers):
                data.mocap_pos[model.body(f"walker{i}").mocapid[0], 1] = (
                    self.pedestrian_y(t, i)
                )
        mj.mj_forward(model, data)


def campus_spec():
    spec = mj.MjSpec.from_file(str(ROOT / "model/scene_local.xml"))
    collision_meshes = {g.meshname for g in spec.geoms if g.contype or g.conaffinity}
    with np.load(ROOT / "model/campus_visuals.npz", allow_pickle=False) as meshes:
        for source in list(spec.meshes):
            name = source.name
            if name in ("top_head_shell", "face_part"):
                continue  # retain the close-fitting front panel and eye socket
            # Preserve the exact foot/contact meshes and the robot's explicit
            # inertias. A shared collision mesh gets a separate display asset.
            if name in collision_meshes:
                visual = spec.add_mesh(name="display_" + name)
                for g in spec.geoms:
                    if g.meshname == name and not (g.contype or g.conaffinity):
                        g.meshname = visual.name
            else:
                visual = source
                visual.file = ""
            visual.uservert = meshes[name + "_v"].ravel()
            visual.userface = meshes[name + "_f"].ravel()
            visual.inertia = mj.mjtMeshInertia.mjMESH_INERTIA_CONVEX
    spec.visual.quality.shadowsize = 1024
    spec.visual.quality.offsamples = 2
    spec.visual.quality.numslices = 16
    spec.visual.quality.numstacks = 8
    return spec


def build(m):
    spec = campus_spec()
    w = spec.worldbody

    scenery_offset_y = 0.0

    def geom(parent, typ, pos, size, color, name="", solid=False):
        pos = (pos[0], pos[1] + scenery_offset_y, pos[2])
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
        geom(
            parent,
            "ELLIPSOID",
            (x, y, 0.143),
            (0.016, 0.016, 0.010),
            (0.20, 0.16, 0.14),
        )
        for side in (-1, 1):
            arm = geom(
                parent,
                "CAPSULE",
                (x, y + side * 0.017, 0.085),
                (0.005, 0.014, 0),
                color,
            )
            arm.quat = (math.cos(0.20), side * math.sin(0.20), 0, 0)
            geom(
                parent,
                "ELLIPSOID",
                (x + 0.004, y + side * 0.009, 0.007),
                (0.011, 0.006, 0.005),
                navy,
            )

    length = max(0.36, max(m.stations) + (0.27 if m.task == "dock" else 0.12))
    # Paved courtyard, lawn strips and a path linking the transit shelter.
    box(
        (length / 2 - 0.04, -0.224, 0),
        (length / 2 + 0.15, 0.111, 0.0006),
        (0.74, 0.68, 0.57),
    )
    for x in np.arange(-0.15, length + 0.1, 0.055):
        box((x, -0.206, 0.0010), (0.0008, 0.040, 0.0002), (0.57, 0.53, 0.47))
    for x in (-0.115, length + 0.072):
        box((x, -0.233, 0.003), (0.057, 0.032, 0.003), (0.42, 0.57, 0.36))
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
    # Distinct silhouettes keep the library, covered stop and labs readable
    # without texture downloads or extra moving bodies.
    scenery_offset_y = -0.11 if m.task == "dock" else 0.0
    for i, x in enumerate([-0.09, length * 0.48, length + 0.05]):
        face = (0.72, 0.62, 0.48) if i == 1 else (0.65, 0.71, 0.72)
        if i == 1:
            for dx in (-0.065, 0.065):
                box((x + dx, -0.30, 0.058), (0.004, 0.004, 0.058), navy)
            box((x, -0.33, 0.061), (0.069, 0.003, 0.055), teal)
            box((x, -0.311, 0.12), (0.078, 0.04, 0.005), white)
            box((x, -0.305, 0.030), (0.053, 0.012, 0.004), face)
            for dx in (-0.041, 0.041):
                box((x + dx, -0.305, 0.014), (0.003, 0.008, 0.014), navy)
            continue
        box((x, -0.32, 0.084), (0.070, 0.040, 0.084), face)
        box((x, -0.32, 0.17), (0.077, 0.047, 0.004), navy)
        box((x, -0.278, 0.044), (0.016, 0.002, 0.044), teal)
        for dx in (-0.047, 0, 0.047):
            box((x + dx, -0.278, 0.123), (0.014, 0.002, 0.018), (0.23, 0.38, 0.46))
        box((x, -0.265, 0.091), (0.054, 0.016, 0.003), (0.61, 0.39, 0.25))
        if i == 0:
            for dx in (-0.045, 0.045):
                box((x + dx, -0.255, 0.043), (0.003, 0.003, 0.043), white)
            # A second library storey sits behind the colonnaded entrance.
            box((x, -0.333, 0.215), (0.073, 0.036, 0.041), (0.61, 0.43, 0.32))
            box((x, -0.333, 0.259), (0.078, 0.041, 0.003), navy)
            box((x, -0.295, 0.219), (0.063, 0.002, 0.020), (0.25, 0.43, 0.50))
            for dx in (-0.042, -0.014, 0.014, 0.042):
                box((x + dx, -0.292, 0.219), (0.002, 0.001, 0.020), white)
        else:
            box((x + 0.048, -0.321, 0.192), (0.014, 0.016, 0.021), face)
            geom(w, "SPHERE", (x + 0.048, -0.321, 0.213), (0.017, 0, 0), teal)
    scenery_offset_y = 0.0
    for x in (-0.12, length + 0.07):
        geom(w, "CYLINDER", (x, -0.23, 0.039), (0.007, 0.039, 0), (0.45, 0.32, 0.21))
        geom(
            w, "ELLIPSOID", (x, -0.23, 0.109), (0.039, 0.030, 0.05), (0.22, 0.46, 0.31)
        )
    for x in (-0.10, length - 0.025):
        box((x, -0.192, 0.065), (0.003, 0.003, 0.065), navy)
        box((x, -0.185, 0.132), (0.004, 0.011, 0.003), navy)
        geom(w, "ELLIPSOID", (x, -0.175, 0.128), (0.008, 0.009, 0.004), white)
    if m.task == "welcome":
        box((-0.055, -0.15, 0.063), (0.052, 0.021, 0.005), white)
        for dx in (-0.040, 0.040):
            box((-0.055 + dx, -0.15, 0.032), (0.004, 0.013, 0.032), teal)
        box((-0.055, -0.15, 0.082), (0.024, 0.004, 0.014), navy)
        for x in (-0.10, -0.012):
            box((x, -0.17, 0.084), (0.0025, 0.0025, 0.084), navy)
        for i in range(5):
            box(
                (-0.10 + i * 0.022, -0.152, 0.166),
                (0.011, 0.026, 0.002),
                white if i % 2 else teal,
            )
    if m.task == "welcome":
        for side in (-1, 1):
            angle = side * 0.60
            x, y = 0.38 * math.cos(angle), 0.38 * math.sin(angle)
            box((x, y, 0.056), (0.004, 0.004, 0.056), navy)
            box(
                (x, y, 0.116),
                (0.008, 0.033, 0.017),
                teal if side > 0 else (0.72, 0.36, 0.14),
                f"guide{side}",
            )
    for side in (-1, 1):
        start, end = -0.13, length + 0.07
        segments = [(start, end)]
        if m.task == "dock" and side == m.side:
            # The roadside bay has a real opening in the painted boundary.
            x = m.stations[0]
            segments = [(start, x - 0.055), (x + 0.22, end)]
        for lo, hi in segments:
            if hi > lo:
                box(
                    ((hi + lo) / 2, side * 0.088, 0.002),
                    ((hi - lo) / 2, 0.003, 0.002),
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
            final_bay = m.task == "relay" and i == 2
            pad = TURN_BAY if final_bay else (0.012, 0.035)
            if m.task == "dock":
                # Angled blue bay beyond the road. Three white sides; the
                # forward (road-facing) end is open for reversing in.
                h = m.bay_heading
                c, s = math.cos(h), math.sin(h)

                def bay_mark(u, v, z, hx, hy, color):
                    g = box(
                        (x + c * u - s * v, m.station_y + s * u + c * v, z),
                        (hx, hy, 0.0007),
                        color,
                    )
                    g.quat = (math.cos(h / 2), 0, 0, math.sin(h / 2))

                # Grey apron connects the lane opening to the blue bay.
                bay_mark(0.13, 0, 0.0018, 0.085, 0.084, (0.41, 0.49, 0.51))
                bay_mark(0, 0, 0.0025, *PARK_HALF, (0.16, 0.47, 0.87))
                for edge in (-1, 1):
                    bay_mark(0, edge * PARK_HALF[1], 0.004, PARK_HALF[0], 0.002, white)
                bay_mark(-PARK_HALF[0], 0, 0.004, 0.002, PARK_HALF[1], white)
            else:
                box((x, 0, 0.0007), (*pad, 0.0006), (0.34, 0.73, 0.77))
            cabinet_x, cabinet_y = (
                (x + 0.11, m.side * 0.059) if final_bay else (x, -0.119)
            )
            if m.task == "dock":
                cabinet_x, cabinet_y = x - 0.115, m.station_y + m.side * 0.035
            box((cabinet_x, cabinet_y, 0.052), (0.031, 0.018, 0.052), navy, solid=True)
            face_dir = -m.side if final_bay or m.task == "dock" else 1
            face_y = cabinet_y + face_dir * 0.021
            box((cabinet_x, face_y, 0.059), (0.026, 0.002, 0.037), white)
            for k in range(i + 1):
                box(
                    (
                        cabinet_x - 0.012 + 0.009 * k,
                        face_y + 0.003 * face_dir,
                        0.062,
                    ),
                    (0.002, 0.001, 0.013),
                    teal,
                )
            box((cabinet_x, face_y, 0.093), (0.022, 0.003, 0.005), white, f"status{i}")
            if final_bay:
                # The status bar spans the top so the overview and the duck
                # can both see the terminal's receipt indicator.
                status = spec.geom(f"status{i}")
                status.pos = (cabinet_x, cabinet_y, 0.108)
                status.size = (0.022, 0.009, 0.004)
            if final_bay:
                for k in range(1, 5):
                    box(
                        (x + k * 0.013, math.tan(m.bay_heading) * k * 0.013, 0.0016),
                        (0.004, 0.003, 0.0006),
                        white,
                    )
    if m.task == "dock":
        box((m.marker_x, 0, 0.0012), (0.002, 0.076, 0.0007), (0.99, 0.67, 0.20))
        for side in (-1, 1):
            geom(
                w,
                "CYLINDER",
                (m.marker_x, side * 0.080, 0.013),
                (0.006, 0.013, 0),
                (0.89, 0.49, 0.16),
            )
    if m.task == "crossing":
        # The two blue pedestrian signs face the approaches to the crossing.
        for x, y in ((m.line - 0.047, -0.18), (m.line + 0.083, 0.12)):
            box((x, y, 0.035), (0.002, 0.002, 0.035), navy)
            box((x, y, 0.076), (0.011, 0.002, 0.013), (0.12, 0.39, 0.64))
            for dx in (-0.006, 0, 0.006):
                box((x + dx, y + 0.0026, 0.071), (0.001, 0.0006, 0.004), white)
        for side in (-1, 1):
            box(
                (m.line + 0.034, side * 0.149, 0.0014),
                (0.035, 0.062, 0.001),
                (0.84, 0.78, 0.64),
            )
            box(
                (m.line + 0.034, side * 0.095, 0.0028),
                (0.032, 0.009, 0.001),
                (0.91, 0.70, 0.27),
            )
        for x in np.linspace(m.line + 0.009, m.line + 0.06, 6):
            box((x, 0, 0.0006), (0.0025, 0.082, 0.0006), white)
        box((m.line, 0, 0.0008), (0.002, 0.084, 0.0008), (1, 0.69, 0.14))
        box((m.line, -0.119, 0.073), (0.005, 0.005, 0.073), navy, solid=True)
        box((m.line, -0.119, 0.151), (0.013, 0.011, 0.021), navy, solid=True)
        geom(w, "SPHERE", (m.line, -0.106, 0.153), (0.009, 0, 0), white, "signal")
        for i in range(m.walkers):
            walker = w.add_body(
                name=f"walker{i}",
                mocap=True,
                pos=(m.line + 0.021 + 0.029 * i, m.pedestrian_y(0, i), 0),
            )
            person(walker, 0, 0, (0.82, 0.36, 0.13) if i == 0 else teal)
    return compile_campus(spec)


def compile_campus(spec):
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
        if mission.task == "dock":
            self.window.cam.azimuth = 92 if mission.side > 0 else -88
            self.window.cam.elevation = -56
            self.window.cam.distance = 0.94
            self.window.cam.lookat[:] = (
                mission.marker_x * 0.52,
                mission.station_y * 0.35,
                0.047,
            )
        self.start = monotonic()

    def frame(self, data, mission, obs):
        if self.window.is_running():
            self.window.sync()
            sleep(max(0, self.start + obs.time - monotonic()))

    def finish(self, data, mission, obs, success):
        self.frame(data, mission, obs)
