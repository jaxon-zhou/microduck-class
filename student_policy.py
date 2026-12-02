"""Student entry point. Distances are metres, angles are radians."""

from dataclasses import dataclass
import math

from sim.observations import CampusAction, CampusObservation, Observation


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


def campus_act(obs: CampusObservation, params: Parameters) -> CampusAction:
    """Combine signed strides, neck motion, receipts and body turns."""
    power, yaw = act(obs, params)
    turn = nod = side = 0.0
    if obs.task == "welcome":
        yaw = obs.target_angle if obs.ready else 0.0
        nod = 0.34 if obs.phase == "nod" else 0.0
        if obs.phase == "point":
            yaw = obs.guide_angle
    elif obs.task == "dock":
        if obs.phase == "pass_marker":
            power = (
                1.0
                if obs.marker_x - obs.x > params.approach_distance
                else params.approach_power
            )
        elif obs.phase == "brake":
            power = 0.0
        else:
            angle_error = obs.target_heading - obs.heading
            if obs.phase == "align":
                power = 0.0
                turn = math.copysign(1.0, angle_error)
            else:
                dx, dy = obs.station_x - obs.x, obs.station_y - obs.y
                if math.hypot(dx, dy) < (0.012 + params.stop_margin) and abs(
                    angle_error
                ) < math.radians(14):
                    power = 0.0
                else:
                    c, s = math.cos(obs.heading), math.sin(obs.heading)
                    power = max(-1, min(1, 30 * (dx * c + dy * s)))
                    side = max(-1, min(1, 27 * (-dx * s + dy * c)))
                    # Slow the diagonal reverse stride while preserving its direction.
                    scale = min(1.0, 0.90 / max(0.01, abs(power), abs(side)))
                    power *= scale
                    side *= scale
                    turn = max(-1, min(1, 2.8 * angle_error))

    elif obs.task == "relay" and obs.station_number == 3:
        if obs.phase == "align":
            power = 0.0
            error = obs.target_heading - obs.heading
            if abs(error) > math.radians(6):
                turn = math.copysign(1.0, error)
        elif obs.x >= obs.station_x - 0.023:
            power = 0.0
    if obs.task == "crossing" and obs.occupied and obs.x < obs.line_x:
        if obs.x >= obs.line_x - 0.030:
            power = 0.0
    if obs.task == "crossing" and obs.x >= obs.line_x - 0.044:
        if obs.phase in ("look_left", "look_right") and obs.x < obs.line_x:
            target_yaw = 0.39 if obs.phase == "look_left" else -0.39
            yaw = obs.head_yaw + max(-0.06, min(0.06, target_yaw - obs.head_yaw))
            if not obs.red and not obs.occupied:
                power = 0.0
    return CampusAction(
        power,
        yaw,
        obs.ready and power == 0 and turn == 0 and side == 0,
        turn,
        nod,
        side,
    )
