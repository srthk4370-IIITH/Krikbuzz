from dataclasses import dataclass, field

BALLS_PER_OVER = 6
MAX_OVERS = 20

@dataclass(frozen=True)
class Player:
    id : int
    name: str
    team_id: int
    role: str  # batter, bowler, allrounder, keeper
    batting_order: int
    bat_hand: str
    bowl_style: str | None
    bat_skill: int
    bowl_skill: int
    quirk: str

@dataclass(frozen=True)
class Ball:
    seq: int
    loop_no: int
    innings: int
    over: int
    ball: int
    batter_id: int
    non_striker_id : int
    bowler_id: int
    runs_bat: int
    extras: int
    extra_type: str | None
    wicket_type: str | None
    player_out_id: int | None
    fielder_id: int | None
    shot: int | None
    zone: int | None

@dataclass
class BatterCard:
    player_id: int
    runs: int = 0
    balls: int = 0
    fours: int = 0
    sixes: int = 0
    out: bool = False
    how_out: str = ""

@dataclass
class BowlerCard:
    player_id: int
    legal_balls: int = 0
    runs: int = 0
    wickets: int = 0
    wides: int = 0
    noballs: int = 0
    dots: int = 0

@dataclass(kw_only=True)
class InningsState:
    number: int
    batting_team: int
    bowling_team: int
    runs: int = 0
    wickets: int = 0
    legal_balls: int = 0
    wides: int = 0
    noballs: int = 0
    striker: int
    non_striker: int
    next_batter_index: int
    current_bowler: int | None = None  # None between overs
    previous_over_bowler: int | None = None
    batters: dict[int, BatterCard] = field(default_factory=dict)
    bowlers: dict[int, BowlerCard] = field(default_factory=dict)
    over_runs: dict[int, int] = field(default_factory=dict)  # over number -> runs
    fall_of_wickets: list[tuple[int, int, int]] = field(default_factory=list)  # (wicket number, score, legal balls)
    target: int | None = None
    complete: bool = False

    @property
    def current_over(self) -> int:
        """Over the next ball belongs to, 1 to 20."""
        return min(self.legal_balls // BALLS_PER_OVER + 1, MAX_OVERS)

    @property
    def overs_text(self) -> str:
        return f"{self.legal_balls // BALLS_PER_OVER}.{self.legal_balls % BALLS_PER_OVER}"

    @property
    def balls_left(self) -> int:
        return MAX_OVERS * BALLS_PER_OVER - self.legal_balls

    @property
    def run_rate(self) -> float:
        if self.legal_balls == 0:
            return 0.0
        return self.runs * BALLS_PER_OVER / self.legal_balls

    @property
    def required_rate(self) -> float | None:
        """None when there is no target or no balls are left."""
        if self.target is None or self.balls_left == 0:
            return None
        return max(self.target - self.runs, 0) * BALLS_PER_OVER / self.balls_left

@dataclass(kw_only=True)
class MatchState:
    loop_no: int
    teams: dict[int, str]  # team id -> name
    players: dict[int, Player]
    innings: list[InningsState] = field(default_factory=list)
    last_seq: int = 0
    result: str | None = None
    finished: bool = False

    @property
    def next_prediction(self) -> tuple[int, int] | None:
        """(innings, over) open for predictions, or None. PRD 15.2."""
        if self.finished or not self.innings:
            return None
        inn = self.innings[-1]
        between_overs = inn.current_bowler is None
        if inn.number == 1 and inn.legal_balls == 0 and between_overs:
            return None  # over 1 of a loop starts at once
        if between_overs and inn.balls_left > 0:
            return inn.number, inn.current_over
        if inn.current_over < MAX_OVERS:
            return inn.number, inn.current_over + 1
        return (2, 1) if inn.number == 1 else None
