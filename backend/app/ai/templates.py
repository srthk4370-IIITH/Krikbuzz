"""Ready-made commentary lines. PRD 8.10. No AI here: every ball gets a line at once."""

from app.engine.types import Ball, MatchState

# READ: zones are relative to the batter, so "point" is right for left-handers too
REGIONS = {
    1: "third man", 2: "point", 3: "cover", 4: "long-off",
    5: "long-on", 6: "midwicket", 7: "square leg", 8: "fine leg",
}

LINES = {
    "dot": [
        "{bowler} keeps it tight. No run.",
        "{batter} defends it back up the pitch.",
        "Good ball from {bowler}. {batter} can't get it away.",
        "Straight to the fielder. No run.",
    ],
    "one": [
        "{batter} works it to {region} for a single.",
        "Pushed towards {region}, and they take one.",
        "Quick single to {region}.",
    ],
    "two": [
        "{batter} places it near {region} and they come back for two.",
        "Good running. Two more to {region}.",
    ],
    "three": [
        "Chased down near {region}, but they run three.",
        "{batter} finds the space at {region}. Three runs.",
    ],
    "four": [
        "Four! {batter} finds the gap at {region}.",
        "{batter} sends it racing to {region} for four.",
        "{bowler} misses the length and {batter} punishes it: four.",
    ],
    "six": [
        "Six! {batter} launches it over {region}.",
        "That's gone all the way over {region}. Six for {batter}!",
        "{batter} takes on {bowler} and wins: six over {region}.",
    ],
    "wide": ["Wide from {bowler}. One extra.", "Down the wrong line from {bowler}. Wide."],
    "noball": ["No-ball from {bowler}.", "{bowler} oversteps. No-ball."],
    "bowled": ["Bowled! {bowler} knocks over {out}.", "{out} misses, {bowler} hits. Bowled!"],
    "caught": ["Caught! {fielder} holds on, and {out} has to go.",
               "In the air, and {fielder} takes it. {bowler} gets {out}!"],
    "lbw": ["LBW! {out} is trapped in front by {bowler}.", "Up goes the finger. {out} is lbw."],
    "stumped": ["Stumped! {fielder} is too quick for {out}.",
                "{bowler} draws {out} out, and {fielder} does the rest. Stumped!"],
    "runout": ["Run out! {fielder} catches {out} short.",
               "Mix-up in the middle, and {out} is run out by {fielder}."],
}
RUN_NAMES = {0: "dot", 1: "one", 2: "two", 3: "three", 4: "four", 6: "six"}


def template_line(state: MatchState, ball: Ball) -> str:
    """The line for this ball."""
    kind = ball.wicket_type or ball.extra_type or RUN_NAMES[ball.runs_bat]
    variants = LINES[kind]
    # READ: seq picks the variant, not a random number. The same ball then gets the same
    # line on every backend and after every restart, so we never need to save it
    line = variants[ball.seq % len(variants)]
    text = line.format(
        batter=state.players[ball.batter_id].name,
        bowler=state.players[ball.bowler_id].name,
        out=state.players[ball.player_out_id].name if ball.player_out_id else "",
        fielder=state.players[ball.fielder_id].name if ball.fielder_id else "",
        region=REGIONS.get(ball.zone, "the leg side"),
    )
    if ball.extra_type == "noball" and ball.runs_bat:
        unit = "run" if ball.runs_bat == 1 else "runs"
        text += f" And {ball.runs_bat} {unit} off the bat."
    return text
