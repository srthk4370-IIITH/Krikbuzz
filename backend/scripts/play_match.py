"""Play one full match and print the scorecard. Needs no database.

From backend/:  uv run python -m scripts.play_match [seed]
"""

import json
import sys
from pathlib import Path
from random import Random

from app.engine.bowl import bowl
from app.engine.rules import apply_ball, start_innings
from app.engine.scorecard import scorecard
from app.engine.types import MatchState, Player


def load_state() -> MatchState:
    """Teams 1 and 2 from seed_data.json, with no innings started."""
    data = json.loads(Path(__file__).with_name("seed_data.json").read_text(encoding="utf-8"))
    team_ids = {team["short_name"]: team["id"] for team in data["teams"]}
    players = [Player(team_id=team_ids[p.pop("team")], **p) for p in data["players"]]
    return MatchState(
        loop_no=1,
        teams={team["id"]: team["name"] for team in data["teams"]},
        players={p.id: p for p in players},
    )


def play_match(rng: Random) -> MatchState:
    state = load_state()
    start_innings(state, 1, 1, 2)
    while not state.finished:
        apply_ball(state, bowl(state, rng))
    return state


def print_scorecard(state: MatchState) -> None:
    card = scorecard(state)
    for inn in card["innings"]:
        score = inn["score"]
        print(f"\n{score['battingTeam']}  {score['runs']}/{score['wickets']} ({score['overs']})")
        for b in inn["batting"]:
            print(f"  {b['name']:<20} {b['howOut']:<28} {b['runs']:>3} ({b['balls']})")
        print(f"  Extras: {inn['extras']['total']}")
        for b in inn["bowling"]:
            print(f"  {b['name']:<20} {b['overs']}-{b['runs']}-{b['wickets']}  econ {b['economy']}")
    print(f"\n{card['result']}")


if __name__ == "__main__":
    seed = int(sys.argv[1]) if len(sys.argv) > 1 else 1
    print_scorecard(play_match(Random(seed)))
