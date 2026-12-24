"""The tools as the AI sees them: a name, what it is good for, and its arguments. PRD 17.2.

The AI never sees the code in tools.py. It picks a tool by reading these texts, so a vague text
here means the wrong tool. To add one: a function in tools.py, its name in FUNCTIONS, and an
entry here.
"""


def tool(name: str, description: str, /, **arguments) -> dict:
    """One tool, in the form OpenAI wants."""
    # READ: strict means OpenAI only sends arguments of the right type. The price: it always sends
    # all of them, so one that may be left out has to allow null (None in Python)
    return {
        "type": "function",
        "function": {
            "name": name,
            "description": description,
            "strict": True,
            "parameters": {
                "type": "object",
                "properties": arguments,
                "required": list(arguments),
                "additionalProperties": False,
            },
        },
    }


def maybe(kind: str, description: str) -> dict:
    """An argument that may be null."""
    return {"type": [kind, "null"], "description": description}


TOOLS = [
    tool(
        "get_current_match",
        "The match that is on now: score, who is batting, what is needed, and the full scorecard "
        "of both innings with batting, bowling, extras and fall of wickets.",
    ),
    tool(
        "get_past_match",
        "The full scorecard of one finished match, and the results of the last 5 matches.",
        match_no=maybe("integer", "The number of the match. null: the previous match"),
    ),
    tool(
        "get_season",
        "A season: the points table, and the 5 players with the most runs and the most wickets.",
        season_no=maybe("integer", "The number of the season. null: this season"),
    ),
    tool(
        "get_player",
        "One player: team, style, this match, totals of this season, and the last 6 matches. "
        "Good for form and for comparing players.",
        name={"type": "string", "description": "A full name or a part of it, such as Rawat"},
    ),
    tool(
        "get_balls",
        "The real balls of an innings: bowler, batter, runs or wicket, shot and region. With "
        "their totals and the runs of every over. Good for a single over, how a player scores or "
        "gets out, one player against another, and where a match turned.",
        innings={"type": "integer", "enum": [1, 2]},
        from_over=maybe("integer", "First over, 1 to 20. null: from the start"),
        to_over=maybe("integer", "Last over, 1 to 20. null: to the end"),
        batter=maybe("string", "Only balls this batter faced. null: everybody"),
        bowler=maybe("string", "Only balls of this bowler. null: everybody"),
        match_no=maybe("integer", "The number of a past match. null: the match that is on now"),
    ),
    tool(
        "calculate",
        "A sum with two numbers from earlier tool results. Needed for every number that isn't in "
        "a tool result itself, such as a difference or an average.",
        operation={"type": "string", "enum": ["add", "subtract", "multiply", "divide"]},
        a={"type": "number"},
        b={"type": "number"},
    ),
]

# What the fan sees under the answer
SOURCES = {
    "get_current_match": "this match",
    "get_past_match": "past matches",
    "get_season": "season table",
    "get_player": "player stats",
    "get_balls": "ball by ball",
}
