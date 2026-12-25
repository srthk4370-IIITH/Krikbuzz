"""How likely each outcome of a ball is. PRD 8.4.

Weights don't need to add up to 100: rng.choices only compares them.
"""

from app.engine.types import Player

BASE_WEIGHTS = {
    "dot": 33, "one": 36, "two": 7, "three": 0.5, "four": 10.5, "six": 5,
    "wicket": 4.5, "wide": 3, "noball": 0.5,
}
NO_BALL_RUNS = {0: 50, 1: 30, 4: 12, 6: 8}  # runs off the bat: weight
MIN_WEIGHT = 0.1


def outcome_weights(
    batter: Player, bowler: Player, over: int, required_rate: float | None
) -> dict[str, float]:
    """The weight of each outcome for this ball. required_rate is None in innings 1."""
    weights = dict(BASE_WEIGHTS)  # a copy, so the base numbers never change
    _adjust_for_skill(weights, batter, bowler)
    _adjust_for_phase(weights, over)
    if required_rate is not None:
        _adjust_for_chase(weights, required_rate)
    return {outcome: max(weight, MIN_WEIGHT) for outcome, weight in weights.items()}


def _adjust_for_skill(weights: dict[str, float], batter: Player, bowler: Player) -> None:
    """A better batter hits more boundaries and gets out less."""
    edge = (batter.bat_skill - bowler.bowl_skill) / 100
    weights["four"] = weights["four"] * (1 + 0.6*edge)
    weights["six"] = weights["six"] * (1 + 0.6*edge)
    weights["wicket"] *= 1 - 0.6 * edge
    weights["dot"] *= 1 - 0.25 * edge


def _adjust_for_phase(weights: dict[str, float], over: int) -> None:
    """Powerplay, middle overs and death overs."""
    if over >= 1 and over <= 6:
        weights["four"] *= 1.2
        weights["six"] *= 0.9
    elif over <= 15:
        weights["one"] *= 1.1
        weights["four"] *= 0.8
    else:
        weights["six"] *= 1.8
        weights["four"] *= 1.2
        weights["wicket"] *= 1.5
        weights["dot"] *= 0.85


def _adjust_for_chase(weights: dict[str, float], required_rate: float) -> None:
    """A steep chase means more risk: more boundaries and more wickets."""
    pressure = min(max(0.6, required_rate / 8), 1.8)
    weights["four"] *= pressure
    weights["six"] *= pressure
    # In proportion to the runs needed per over. 1.15 is tuned: the chase then wins 50%. With the
    # softer 1 + 0.7 * (pressure - 1) from before, it won 56%
    weights["wicket"] *= 1.15 * pressure
