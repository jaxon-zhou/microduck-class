"""Read-only inputs supplied to the student policy at each decision step."""

from dataclasses import dataclass
from typing import NamedTuple


@dataclass(frozen=True)
class Observation:
    task: str
    time: float
    x: float
    y: float
    speed: float
    head_yaw: float
    target_angle: float
    station_x: float
    line_x: float
    red: bool
    station_number: int


@dataclass(frozen=True)
class CampusObservation(Observation):
    ready: bool
    occupied: bool
    phase: str = "approach"
    marker_x: float = 0.0
    heading: float = 0.0
    target_heading: float = 0.0
    station_y: float = 0.0
    guide_angle: float = 0.0
    planar_speed: float = 0.0
    head_pitch: float = 0.0  # displacement from the standing pose


class CampusAction(NamedTuple):
    power: float  # signed stride: negative walks backwards
    yaw: float  # neck yaw, radians
    confirm: bool
    turn: float = 0.0  # signed turning effort, positive turns left
    nod: float = 0.0  # head-pitch displacement, radians
    side: float = 0.0  # positive steps to the robot's left
