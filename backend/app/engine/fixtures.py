"""Who plays in each loop, and the season's points table. PRD 8.8."""

from dataclasses import dataclass
from random import Random

from app.engine.rules import MAX_WICKETS
from app.engine.types import BALLS_PER_OVER, MAX_OVERS

TEAM_IDS = (1, 2, 3)
ORDER = [(1, 2), (2, 3), (3, 1), (2, 1), (3, 2), (1, 3)]  # team ids for each match of a season
MATCHES_PER_SEASON = len(ORDER)


# ---------- Part 1: fixtures ----------


@dataclass(frozen=True)
class Fixture:
    season_no: int  # 1, 2, 3...
    match_no: int  # 1 to 6 within the season
    team_a: int
    team_b: int


def fixture(loop_no: int) -> Fixture:
    """Which match this loop is. Loops start at 1."""
    loop = loop_no - 1
    m_po = loop % MATCHES_PER_SEASON
    ta, tb = ORDER[m_po]
    return Fixture(
        season_no=loop // MATCHES_PER_SEASON + 1, match_no=m_po + 1, team_a=ta, team_b=tb
    )


def toss(match: Fixture, rng: Random) -> tuple[int, int]:
    """(team batting first, team bowling first). 50/50."""
    a = rng.random()
    if a < 0.5:
        return match.team_a, match.team_b
    else:
        return match.team_b, match.team_a


# ---------- Part 2: points table ----------


@dataclass(frozen=True)
class InningsTotal:
    """The end of one innings. All the points table needs."""

    batting_team: int
    bowling_team: int
    runs: int
    wickets: int
    legal_balls: int


@dataclass
class TableRow:
    team_id: int
    played: int = 0
    won: int = 0
    lost: int = 0
    tied: int = 0
    points: int = 0
    runs_scored: int = 0
    balls_faced: int = 0
    runs_conceded: int = 0
    balls_bowled: int = 0

    @property
    def net_run_rate(self) -> float:
        """Runs per over scored, minus runs per over conceded."""
        if self.balls_faced == 0 or self.balls_bowled == 0:
            return 0.0
        scored = self.runs_scored * BALLS_PER_OVER / self.balls_faced
        conceded = self.runs_conceded * BALLS_PER_OVER / self.balls_bowled
        return scored - conceded


def points_table(matches: list[tuple[InningsTotal, InningsTotal]]) -> list[TableRow]:
    """The table for these finished matches, best team first."""
    rows = {team_id: TableRow(team_id) for team_id in TEAM_IDS}
    for first, second in matches:
        _add_innings(rows, first)
        _add_innings(rows, second)
        _add_result(rows[first.batting_team], rows[second.batting_team], first.runs, second.runs)
    return sorted(rows.values(), key=lambda row: (row.points, row.net_run_rate), reverse=True)


def _balls_counted(inn: InningsTotal) -> int:
    """Balls used for net run rate. A team that is all out counts as facing all 20 overs."""
    if inn.wickets == MAX_WICKETS:
        return MAX_OVERS * BALLS_PER_OVER
    return inn.legal_balls


def _add_innings(rows: dict[int, TableRow], inn: InningsTotal) -> None:
    """Add one innings to both teams' run rate totals."""
    batting, bowling = rows[inn.batting_team], rows[inn.bowling_team]
    balls = _balls_counted(inn)
    batting.runs_scored += inn.runs
    batting.balls_faced += balls
    bowling.runs_conceded += inn.runs
    bowling.balls_bowled += balls


def _add_result(a: TableRow, b: TableRow, a_runs: int, b_runs: int) -> None:
    """Add one match to both teams: 2 points for a win, 1 each for a tie."""
    a.played += 1
    b.played += 1
    if a_runs == b_runs:
        for team in (a, b):
            team.tied += 1
            team.points += 1
        return
    winner, loser = (a, b) if a_runs > b_runs else (b, a)
    winner.won += 1
    winner.points += 2
    loser.lost += 1
