"""Connects Tortoise to Postgres. The tables are in models.py. PRD 7.6.

Migrations, from backend/:
  uv run tortoise -c app.db.TORTOISE_ORM makemigrations   # after changing models.py
  uv run tortoise -c app.db.TORTOISE_ORM migrate          # apply them to the database
"""

from tortoise import Tortoise

from app.config import settings


def _database_url() -> str:
    """DATABASE_URL in the form Tortoise wants, with our connection limit."""
    # Supabase gives "postgresql://", but Tortoise only knows "postgres://"
    url = settings.database_url.replace("postgresql://", "postgres://", 1)
    separator = "&" if "?" in url else "?"
    return f"{url}{separator}maxsize={settings.db_pool_max}"


TORTOISE_ORM = {
    "connections": {"default": _database_url()},
    "apps": {
        "models": {
            "models": ["app.models"],  # where the tables are
            "default_connection": "default",
            "migrations": "migrations",  # the backend/migrations folder
        }
    },
}


async def init_db() -> None:
    """Open the connection pool. Call once when a process starts."""
    # Without the fallback, only this task could use the connection,
    # and FastAPI handles every request in a different task
    await Tortoise.init(config=TORTOISE_ORM, _enable_global_fallback=True)


async def close_db() -> None:
    """Close every connection. Call once when a process stops."""
    await Tortoise.close_connections()
