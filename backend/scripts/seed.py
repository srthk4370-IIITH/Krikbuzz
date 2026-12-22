"""Creates the teams, players and the demo match. Safe to run twice. PRD 7.7.

From backend/, after migrating:  uv run python -m scripts.seed
"""

import asyncio
import json
from pathlib import Path

from tortoise.transactions import in_transaction

from app.db import close_db, init_db
from app.models import Match, Player, Team

DATA = Path(__file__).with_name("seed_data.json")


async def seed() -> None:
    data = json.loads(DATA.read_text(encoding="utf-8"))
    team_ids = {team["short_name"]: team["id"] for team in data["teams"]}

    async with in_transaction():  # all of it is saved, or none of it
        for team in data["teams"]:
            await Team.get_or_create(id=team["id"], defaults=team)
        for player in data["players"]:
            player["team_id"] = team_ids[player.pop("team")]
            await Player.get_or_create(id=player["id"], defaults=player)
        await Match.get_or_create(id="demo", defaults={"name": "Krikbuzz Gully League"})

    print(await Team.all().count(), "teams,", await Player.all().count(), "players,",
          await Match.all().count(), "match")


async def main() -> None:
    await init_db()
    try:
        await seed()
    finally:
        await close_db()


if __name__ == "__main__":
    asyncio.run(main())
