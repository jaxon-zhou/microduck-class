"""Read-only inputs supplied to the student policy at each decision step."""

from dataclasses import dataclass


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
