"""Scoring rules: what each ball does to the score. PRD 8.2, 8.3 and 8.9.

Pure Python: no database, network, clock or randomness.
"""

from app.engine.types import (
    BALLS_PER_OVER,
    Ball,
    BatterCard,
    BowlerCard,
    InningsState,
    MatchState,
    Player,
)

MAX_WICKETS = 10


# ---------- Part 1: starting an innings ----------


def batting_order(state: MatchState, team_id: int) -> list[Player]:
    """This team's players, first to bat first."""
    players = [p for p in state.players.values() if p.team_id == team_id]
    return sorted(players, key=lambda p: p.batting_order)


def start_innings(
    state: MatchState,
    number: int,
    batting_team: int,
    bowling_team: int,
    target: int | None = None,
) -> None:
    """Add a new innings to the match, with its two openers at the crease."""
    order = batting_order(state, batting_team)
    striker, non_striker = order[0].id, order[1].id
    inn = InningsState(
        number=number,
        batting_team=batting_team,
        bowling_team=bowling_team,
        striker=striker,
        non_striker=non_striker,
        next_batter_index=2,
        target=target,
    )
    for player_id in (striker, non_striker):
        inn.batters[player_id] = BatterCard(player_id=player_id)
    state.innings.append(inn)


# ---------- One ball ----------


def apply_ball(state: MatchState, ball: Ball) -> MatchState:
    """Update the score with one ball. Changes state in place and returns it."""
    inn = state.innings[ball.innings - 1]
    inn.current_bowler = ball.bowler_id

    _add_runs(inn, ball)
    if ball.wicket_type is not None:
        _add_wicket(state, inn, ball)
    _move_strike(inn, ball)
    _finish(state, inn)

    state.last_seq = ball.seq
    return state


def is_legal(ball: Ball) -> bool:
    """Counts towards the six balls of the over. Wides and no-balls don't."""
    return ball.extra_type is None


# ---------- Part 2: runs ----------


def _add_runs(inn: InningsState, ball: Ball) -> None:
    """Steps 0 to 4: runs, extras and balls for the team, batter and bowler."""
    batter = inn.batters[ball.batter_id]
    bowler = inn.bowlers.setdefault(ball.bowler_id, BowlerCard(player_id=ball.bowler_id))
    team_runs = ball.runs_bat + ball.extras

    inn.runs += team_runs
    inn.over_runs[ball.over] = inn.over_runs.get(ball.over, 0) + team_runs
    bowler.runs += team_runs

    batter.runs += ball.runs_bat
    if ball.runs_bat == 4:
        batter.fours += 1
    elif ball.runs_bat == 6:
        batter.sixes += 1

    if ball.extra_type != "wide":  # a no-ball isn't legal, but the batter faced it
        batter.balls += 1

    if is_legal(ball):
        inn.legal_balls += 1
        bowler.legal_balls += 1
        if team_runs == 0:
            bowler.dots += 1
    elif ball.extra_type == "wide":
        inn.wides += 1
        bowler.wides += 1
    else:
        inn.noballs += 1
        bowler.noballs += 1


# ---------- Part 3: wickets ----------


def _add_wicket(state: MatchState, inn: InningsState, ball: Ball) -> None:
    """Step 5: mark the batter out and bring in the next one."""
    out_card = inn.batters[ball.player_out_id]
    out_card.out = True
    out_card.how_out = _how_out(state, ball)

    inn.wickets += 1
    if ball.wicket_type != "runout":
        inn.bowlers[ball.bowler_id].wickets += 1
    inn.fall_of_wickets.append((inn.wickets, inn.runs, inn.legal_balls))

    if inn.wickets == MAX_WICKETS:
        return  # all out: nobody comes in

    new_batter = batting_order(state, inn.batting_team)[inn.next_batter_index].id
    inn.next_batter_index += 1
    inn.batters[new_batter] = BatterCard(player_id=new_batter)
    if ball.player_out_id == inn.striker:
        inn.striker = new_batter
    else:
        inn.non_striker = new_batter


def _how_out(state: MatchState, ball: Ball) -> str:
    """Scorecard text, such as 'c Menon b Rawat'."""

    def surname(player_id: int | None) -> str:
        return state.players[player_id].name.split()[-1] if player_id is not None else "?"

    bowler, fielder = surname(ball.bowler_id), surname(ball.fielder_id)
    match ball.wicket_type:
        case "bowled":
            return f"b {bowler}"
        case "lbw":
            return f"lbw b {bowler}"
        case "caught":
            return f"c {fielder} b {bowler}"
        case "stumped":
            return f"st {fielder} b {bowler}"
        case "runout":
            return f"run out ({fielder})"
    raise ValueError(f"Unknown wicket type: {ball.wicket_type}")


# ---------- Part 4: strike and end of over ----------


def _move_strike(inn: InningsState, ball: Ball) -> None:
    """Steps 6 and 7. Two separate ifs: both can happen on the same ball."""
    if ball.runs_bat % 2 == 1:
        _swap_strike(inn)
    if _over_ended(inn, ball):
        _swap_strike(inn)
        inn.previous_over_bowler = inn.current_bowler
        inn.current_bowler = None


def _over_ended(inn: InningsState, ball: Ball) -> bool:
    """True if this ball was the sixth legal one. Call it after _add_runs."""
    return is_legal(ball) and inn.legal_balls % BALLS_PER_OVER == 0


def _swap_strike(inn: InningsState) -> None:
    inn.striker, inn.non_striker = inn.non_striker, inn.striker


# ---------- Part 5: end of innings and match ----------


def _finish(state: MatchState, inn: InningsState) -> None:
    """Steps 8 and 9. Runs after every ball: even a wide can win the match."""
    target_reached = inn.target is not None and inn.runs >= inn.target
    if inn.wickets < MAX_WICKETS and inn.balls_left > 0 and not target_reached:
        return

    inn.complete = True
    if inn.number == 1:
        start_innings(state, 2, inn.bowling_team, inn.batting_team, target=inn.runs + 1)
    else:
        state.result = _result(state, inn)
        state.finished = True


def _result(state: MatchState, inn: InningsState) -> str:
    """Result text. inn is innings 2. Team names are in state.teams."""
    if inn.runs >= inn.target:
        wickets_left = MAX_WICKETS - inn.wickets
        unit = "wicket" if wickets_left == 1 else "wickets"
        return f"{state.teams[inn.batting_team]} won by {wickets_left} {unit}"
    if inn.runs == inn.target - 1:
        return "Match tied"
    margin = inn.target - 1 - inn.runs
    unit = "run" if margin == 1 else "runs"
    return f"{state.teams[inn.bowling_team]} won by {margin} {unit}"


# ---------- Part 6: events ----------


def events_for(state: MatchState, ball: Ball) -> list[str]:
    """What happened on this ball, for the website. Call it after apply_ball."""
    inn = state.innings[ball.innings - 1]  # not the latest innings: see the trap in PRD 8.3
    batter = inn.batters[ball.batter_id]
    events: list[str] = []

    if inn.number == 1 and inn.legal_balls + inn.wides + inn.noballs == 1:
        events.append("new_loop")

    if ball.runs_bat == 4:
        events.append("four")
    elif ball.runs_bat == 6:
        events.append("six")
    if ball.wicket_type is not None:
        events.append("wicket")

    runs_before = batter.runs - ball.runs_bat
    if runs_before < 50 <= batter.runs:
        events.append("fifty")
    if runs_before < 100 <= batter.runs:
        events.append("hundred")

    if _over_ended(inn, ball):
        events.append("over_end")
    if inn.complete:
        events.append("innings_end")
    if state.finished:
        events.append("match_end")
    return events
