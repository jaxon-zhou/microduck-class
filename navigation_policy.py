"""Student navigation interface: a colour map, a delivery colour and robot pose."""

import heapq
import math
from dataclasses import dataclass

import numpy as np


@dataclass(frozen=True)
class MapCamera:
    x0: float = -0.14
    y0: float = -0.41
    cell: float = 0.015
    width: int = 74
    height: int = 56

    def grid(self, xy):
        return (
            round((xy[1] - self.y0) / self.cell),
            round((xy[0] - self.x0) / self.cell),
        )

    def world(self, rc):
        return (self.x0 + rc[1] * self.cell, self.y0 + rc[0] * self.cell)


CAMERA = MapCamera()


def dilate(mask, radius):
    height, width = mask.shape
    padded = np.pad(mask, radius, constant_values=False)
    result = np.zeros_like(mask)
    for dr in range(-radius, radius + 1):
        for dc in range(-radius, radius + 1):
            if dr * dr + dc * dc <= radius * radius:
                result |= padded[
                    radius + dr : radius + dr + height,
                    radius + dc : radius + dc + width,
                ]
    return result


class RouteUnavailable(ValueError):
    """The map has no identifiable, traversable route for this request."""


def plan_route(rgb, requested, start=(0.0, 0.0)):
    """Segment a static overhead RGB map, then run 8-connected A*."""
    r, g, b = rgb.astype(int).transpose(2, 0, 1)
    blue = (b > r + 65) & (b > g + 30)
    pink = (r > g + 70) & (b > g + 45)
    cones = (r > g + 65) & (g > b + 45)
    road = ((abs(r - g) < 18) & (abs(g - b) < 18)) | blue | pink
    target = {"blue": blue, "pink": pink}[requested]
    pixels = np.argwhere(target)
    if len(pixels) < 5:
        raise RouteUnavailable("Requested marker not visible on the map")
    goal = tuple(np.rint(pixels.mean(axis=0)).astype(int))
    # Keep the feet off the verge and reserve space for body sway at a barrier.
    free = road & ~dilate(~road & ~cones, 4) & ~dilate(cones, 10)
    source = CAMERA.grid(start)
    if not free[source] or not free[goal]:
        raise RouteUnavailable("Start or goal has insufficient clearance")
    costs = {source: 0.0}
    parent = {}
    queue = [(math.dist(source, goal), 0.0, source)]
    while queue:
        _, cost, here = heapq.heappop(queue)
        if cost != costs[here]:
            continue
        if here == goal:
            path = [here]
            while path[-1] != source:
                path.append(parent[path[-1]])
            return [CAMERA.world(cell) for cell in reversed(path)]
        for dr, dc in (
            (0, 1),
            (1, 0),
            (0, -1),
            (-1, 0),
            (1, 1),
            (-1, 1),
            (1, -1),
            (-1, -1),
        ):
            rr, cc = here[0] + dr, here[1] + dc
            if not (
                0 <= rr < free.shape[0] and 0 <= cc < free.shape[1] and free[rr, cc]
            ):
                continue
            if dr and dc and not (free[here[0], cc] and free[rr, here[1]]):
                continue
            new = cost + math.hypot(dr, dc)
            if new < costs.get((rr, cc), math.inf):
                costs[rr, cc] = new
                parent[rr, cc] = here
                heapq.heappush(queue, (new + math.dist((rr, cc), goal), new, (rr, cc)))
    raise RouteUnavailable("No collision-free route to the requested marker")


@dataclass
class Drive:
    forward: float = 0.0
    side: float = 0.0
    turn: float = 0.0
    crouch: float = 0.0
    head_yaw: float = 0.0


def read_sign(pixels):
    r, g, b = pixels.astype(int).reshape(-1, 3).T
    counts = {
        "blue": int(((b > r + 65) & (b > g + 30)).sum()),
        "pink": int(((r > g + 70) & (b > g + 45)).sum()),
    }
    winner = max(counts, key=counts.get)
    return winner if counts[winner] >= 3 else None


class Navigator:
    def __init__(self, path):
        self.path = path
        self.index = 0
        self.phase = "follow"
        self.low_ticks = 0
        self.scan_ticks = 0
        self.realign = False
        self.center = np.array(path[0], dtype=float)

    def act(self, xy, heading, height, speed, sign_matches=False):
        self.center += 0.15 * (np.asarray(xy) - self.center)
        xy = self.center
        if self.phase == "follow" and math.dist(xy, self.path[-1]) < 0.040:
            self.phase = "settle"
        if self.phase == "settle" and speed < 0.012:
            self.phase = "scan"
        if self.phase == "scan":
            self.scan_ticks += 1
            if not sign_matches:
                return Drive(head_yaw=0.67 * math.sin(0.045 * self.scan_ticks))
            self.phase = "lower"
        if self.phase == "lower":
            self.low_ticks = self.low_ticks + 1 if height < 0.098 else 0
            if self.low_ticks >= 20:
                self.phase = "rise"
        if self.phase != "follow":
            return Drive(crouch=float(self.phase == "lower"))
        # Look a few cells ahead, without cutting across the ends of barriers.
        while (
            self.index < len(self.path) - 1
            and math.dist(xy, self.path[self.index]) < 0.088
        ):
            self.index += 1
        tx, ty = self.path[self.index]
        dx, dy = tx - xy[0], ty - xy[1]
        bearing = math.atan2(dy, dx)
        local = bearing - heading
        # The duck can sidestep while facing the junction; on the branch it
        # also turns its body towards the delivery station.
        desired = max(-0.55, min(0.55, bearing)) * max(
            0.0, min(1.0, (xy[0] - 0.39) / 0.18)
        )
        error = math.atan2(math.sin(desired - heading), math.cos(desired - heading))
        if abs(error) > 0.77:
            self.realign = True
        elif abs(error) < 0.22:
            self.realign = False
        if self.realign:
            return Drive(turn=math.copysign(1.0, error))
        turn = max(-1.0, min(1.0, 3.8 * math.sin(error)))
        vx, vy = math.cos(local), math.sin(local)
        scale = max(abs(vx), abs(vy), 0.001)
        return Drive(forward=vx / scale, side=vy / scale, turn=turn)
