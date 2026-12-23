"""Starts the part of the system that ROLE names. PRD 3.1.

From backend/:  uv run python -m app.run

  ROLE=api          the web server for fans, on port 8000
  ROLE=simulator    the match, with its small control server on port 8100
  ROLE=worker       stats, later points and commentary
  ROLE=all          everything in this one process: your laptop, or Render
"""

import asyncio
import logging
import os

import uvicorn

from app.config import settings
from app.db import close_db, init_db
from app.logging import setup_logging

log = logging.getLogger(__name__)

ROLES = ("api", "simulator", "worker", "all")


def make_server(app: str, host: str, port: int) -> uvicorn.Server:
    # READ: the app is given as text, so it is imported only when this server starts. The
    # worker never loads the web app. log_config=None: keep our JSON logs, not uvicorn's own
    return uvicorn.Server(uvicorn.Config(app, host=host, port=port, log_config=None))


def api_server() -> uvicorn.Server:
    # READ: 0.0.0.0 means "from any machine". In Docker, Caddy is another machine.
    # Render tells us the port in PORT
    return make_server("app.main:app", "0.0.0.0", int(os.environ.get("PORT", "8000")))


async def run_worker_role() -> None:
    from app.worker.loop import run_worker

    await init_db()
    try:
        await run_worker()
    finally:
        await close_db()


async def run_all() -> None:
    """Every part as a task in one process."""
    from app.worker.loop import run_worker

    api = api_server()
    api_task = asyncio.create_task(api.serve())
    # READ: wait until the web app is up. It opens the database, which the worker shares, and
    # the simulator sends its balls to it
    while not api.started and not api_task.done():
        await asyncio.sleep(0.1)
    if api_task.done():
        return await api_task

    control = make_server("app.simulator.control:app", "127.0.0.1", 8100)
    control_task = asyncio.create_task(control.serve())
    worker_task = asyncio.create_task(run_worker())

    # READ: none of these ends by itself, so when one does, we are stopping (Ctrl+C) or it is
    # broken. Either way, stop the rest too. The web app goes last: it closes the database
    await asyncio.wait((api_task, control_task, worker_task), return_when=asyncio.FIRST_COMPLETED)
    worker_task.cancel()
    control.should_exit = True
    await asyncio.gather(worker_task, control_task, return_exceptions=True)
    api.should_exit = True
    await api_task


async def main() -> None:
    setup_logging()
    log.info("Starting", extra={"starting_role": settings.role})
    match settings.role:
        case "api":
            await api_server().serve()
        case "simulator":
            await make_server("app.simulator.control:app", "0.0.0.0", 8100).serve()
        case "worker":
            await run_worker_role()
        case "all":
            await run_all()
        case _:
            raise SystemExit(f"ROLE must be one of {', '.join(ROLES)}, not {settings.role!r}")


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        pass
