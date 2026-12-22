"""Decides what happens on one ball. PRD 8.5. Changes nothing: apply_ball does that."""

from random import Random

from app.engine.odds import NO_BALL_RUNS, outcome_weights
from app.engine.rules import batting_order
from app.engine.selection import next_bowler
from app.engine.types import Ball, InningsState, MatchState, Player

RUNS = {"one": 1, "two": 2, "three": 3, "four": 4, "six": 6}

WICKET_TYPES = {"caught": 60, "bowled": 18, "lbw": 10, "runout": 8, "stumped": 4}
SPIN = {"offspin", "legspin", "leftspin"}

DRIVE, CUT, PULL, SWEEP, FLICK, LOFT, DEFEND, EDGE = range(1, 9)
SHOT_ZONES = {  # shot: the zones it can go to, for a right-hander
    DRIVE: (3, 4, 5),
    CUT: (2, 1),
    PULL: (6, 7),
    SWEEP: (7, 8, 6),
    FLICK: (6, 7, 8),
    LOFT: (4, 5, 6),
    EDGE: (1, 8),
}


def bowl(state: MatchState, rng: Random, forced: str | None = None) -> Ball:
    """The next ball. forced is an outcome from /simulate, such as "six"."""
    if state.finished:
        raise ValueError("The match is finished")

    inn = state.innings[-1]
    batter = state.players[inn.striker]
    # Between overs current_bowler is None, so choose the next one
    bowler = state.players[inn.current_bowler or next_bowler(state, rng)]
    outcome = forced or _choose_outcome(inn, batter, bowler, rng)

    runs_bat = RUNS.get(outcome, 0)
    extras, extra_type = 0, None
    wicket_type = player_out_id = fielder_id = None

    if outcome == "wide":
        extras, extra_type = 1, "wide"
    elif outcome == "noball":
        extras, extra_type = 1, "noball"
        runs_bat = _no_ball_runs(rng)
    elif outcome == "wicket":
        wicket_type = _choose_wicket_type(bowler, rng)
        fielder_id = _choose_fielder(state, inn, bowler, wicket_type, rng)
        player_out_id = inn.striker
        if wicket_type == "runout":
            runs_bat, player_out_id = _run_out(inn, rng)

    shot, zone = _choose_shot(outcome, runs_bat, wicket_type, rng)

    return Ball(
        seq=state.last_seq + 1,
        loop_no=state.loop_no,
        innings=inn.number,
        over=inn.current_over,
        ball=inn.legal_balls % 6 + 1,
        batter_id=inn.striker,
        non_striker_id=inn.non_striker,
        bowler_id=bowler.id,
        runs_bat=runs_bat,
        extras=extras,
        extra_type=extra_type,
        wicket_type=wicket_type,
        player_out_id=player_out_id,
        fielder_id=fielder_id,
        shot=shot,
        zone=zone,
    )


def _pick(weights: dict, rng: Random):
    """One key from a {key: weight} dict. A bigger weight is picked more often."""
    return rng.choices(list(weights), weights=list(weights.values()))[0]


def _choose_outcome(inn: InningsState, batter: Player, bowler: Player, rng: Random) -> str:
    # TODO: get the weights from outcome_weights (over is inn.current_over)
    # TODO: return one of them with _pick
    raise NotImplementedError


def _no_ball_runs(rng: Random) -> int:
    """Runs off the bat on a no-ball."""
    # TODO: one line, with _pick and NO_BALL_RUNS
    raise NotImplementedError


def _choose_wicket_type(bowler: Player, rng: Random) -> str:
    # TODO: copy WICKET_TYPES (never change the constant itself)
    # TODO: if the bowler's bowl_style is not in SPIN, remove "stumped"
    # TODO: return one with _pick
    raise NotImplementedError


def _choose_fielder(
    state: MatchState, inn: InningsState, bowler: Player, wicket_type: str, rng: Random
) -> int | None:
    """Player id of the fielder, or None for bowled and lbw."""
    team = batting_order(state, inn.bowling_team)
    keeper = next(p for p in team if p.role == "keeper")

    # TODO: bowled or lbw:  return None
    # TODO: stumped:        return the keeper's id
    # TODO: caught:         1 time in 4 (rng.random() < 0.25) return the keeper's id
    # TODO: otherwise:      rng.choice of the team without the keeper and the bowler,
    #                       so we never print "c Menon b Menon"
    raise NotImplementedError


def _run_out(inn: InningsState, rng: Random) -> tuple[int, int]:
    """(runs completed, id of the batter who is out)."""
    # TODO: runs are 0 or 1; the batter is the striker or non-striker. Both 50/50
    raise NotImplementedError


def _choose_shot(
    outcome: str, runs_bat: int, wicket_type: str | None, rng: Random
) -> tuple[int | None, int | None]:
    """(shot, zone) for the drawing of the field. A zone needs the ball to be hit."""
    # TODO: wide, bowled, lbw or stumped:  return None, None
    # TODO: no runs and no wicket:         return DEFEND, None
    # TODO: otherwise: rng.choice a shot from SHOT_ZONES, then a zone for that shot.
    #       For a six, choose only from PULL, SWEEP, FLICK and LOFT
    return None, None
