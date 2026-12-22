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
    # TODO: edge = (bat_skill - bowl_skill) / 100
    # TODO: four and six:  multiply by (1 + 0.6 * edge)
    # TODO: wicket:        multiply by (1 - 0.6 * edge)
    # TODO: dot:           multiply by (1 - 0.25 * edge)


def _adjust_for_phase(weights: dict[str, float], over: int) -> None:
    """Powerplay, middle overs and death overs."""
    # TODO: overs 1 to 6:    four * 1.2, six * 0.9
    # TODO: overs 7 to 15:   one * 1.1, four * 0.8
    # TODO: overs 16 to 20:  six * 1.8, four * 1.2, wicket * 1.5, dot * 0.85


def _adjust_for_chase(weights: dict[str, float], required_rate: float) -> None:
    """A steep chase means more risk: more boundaries and more wickets."""
    # TODO: pressure = required_rate / 8, kept between 0.6 and 1.8 (use min and max)
    # TODO: four and six:  multiply by pressure
    # TODO: wicket:        multiply by (1 + 0.7 * (pressure - 1))
