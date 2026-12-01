"""Student entry point. Distances are metres, angles are radians."""

from dataclasses import dataclass

from sim.observations import CampusObservation, Observation


@dataclass(frozen=True)
class Parameters:
    stop_margin: float = 0.004
    approach_distance: float = 0.035
    approach_power: float = 0.80


def act(obs: Observation, params: Parameters) -> tuple[float, float]:
    """Return forward gait amplitude and target head yaw in radians."""
    if obs.task == "welcome":
        return 0.0, obs.target_angle
    target = obs.station_x
    if obs.red:
        target = min(target, obs.line_x - 0.026)
    remaining = target - obs.x
    stop_margin = params.stop_margin
    approach_distance = params.approach_distance
    if obs.task == "relay":
        # Leave room to settle between successive stops on the relay.
        approach_distance += 0.010
        stop_margin += 0.003
    if remaining <= stop_margin:
        return 0.0, 0.0
    if remaining < approach_distance:
        return params.approach_power, 0.0
    return 1.0, 0.0


def campus_act(obs: CampusObservation, params: Parameters) -> tuple[float, float, bool]:
    """Campus action: gait amplitude, head target, electronic receipt request."""
    power, yaw = act(obs, params)
    if obs.task == "welcome" and not obs.ready:
        yaw = 0.0
    if obs.task == "crossing" and obs.occupied and obs.x < obs.line_x:
        if obs.x >= obs.line_x - 0.030:
            power = 0.0
    return power, yaw, obs.ready and power == 0
