"""Student entry point. Distances are metres, angles are radians."""

from dataclasses import dataclass


@dataclass(frozen=True)
class Parameters:
    stop_margin: float = 0.004
    approach_distance: float = 0.035
    approach_power: float = 0.80


def act(obs, params):
    if obs.task == "welcome":
        return 0.0, obs.target_angle
    target = obs.station_x
    if obs.red:
        target = min(target, obs.line_x - 0.026)
    remaining = target - obs.x
    if remaining <= params.stop_margin:
        return 0.0, 0.0
    if remaining < params.approach_distance:
        return params.approach_power, 0.0
    return 1.0, 0.0


def campus_act(obs, params):
    """Campus action: gait amplitude, head target, electronic receipt request."""
    power, yaw = act(obs, params)
    if obs.task == "welcome" and not obs.ready:
        yaw = 0.0
    if obs.task == "crossing" and obs.occupied and obs.x < obs.line_x:
        if obs.x >= obs.line_x - 0.030:
            power = 0.0
    return power, yaw, obs.ready and power == 0
