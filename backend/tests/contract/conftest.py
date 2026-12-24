"""Starts the real app with its own empty database, once for all contract tests. PRD 22.2.

From backend/, with the Postgres of docker-compose.dev.yml running:
    uv run pytest tests/contract -q

pytest reads this file by itself. A test that names a fixture as a parameter gets it:
    def test_health(api): ...      # api is what the function api() below yields

Your own database is safe: everything happens in a separate one, krikbuzz_test, which is
created at the start and dropped at the end.
"""

import asyncio
import os
import socket
import subprocess
import sys
import time
from pathlib import Path
from random import Random

import asyncpg
import httpx
import pytest

BACKEND = Path(__file__).resolve().parents[2]
SERVER = os.environ.get("TEST_POSTGRES", "postgres://postgres:dev@127.0.0.1:5432")
DATABASE = "krikbuzz_test"
KEY = {"X-Internal-Key": "test-key"}

# Before anything imports app.config. These win over .env, so a test can never use your real
# database. An empty REDIS_URL means the in-memory bus: a match you are running at the same
# time doesn't get our test balls
os.environ |= {
    "DATABASE_URL": f"{SERVER}/{DATABASE}",
    "REDIS_URL": "",
    "INTERNAL_KEY": KEY["X-Internal-Key"],
    "ROLE": "api",
    # Without keys, no test can reach your real Firebase or OpenAI. See fake_app.py
    "FIREBASE_CREDENTIALS_JSON": "",
    "FIREBASE_WEB_API_KEY": "",
    "OPENAI_API_KEY": "",
}


def sql(command: str, database: str = DATABASE) -> list:
    """Run one SQL command."""

    async def run() -> list:
        connection = await asyncpg.connect(f"{SERVER}/{database}", timeout=5)
        try:
            return await connection.fetch(command)
        finally:
            await connection.close()

    return asyncio.run(run())


def free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))  # port 0: the system picks a free one
        return s.getsockname()[1]


@pytest.fixture(scope="session")  # session: started once, shared by all tests
def address(tmp_path_factory):
    """The running app's address, such as 127.0.0.1:51234."""
    drop = f"DROP DATABASE IF EXISTS {DATABASE} WITH (FORCE)"
    sql(drop, "postgres")
    sql(f"CREATE DATABASE {DATABASE}", "postgres")
    python = Path(sys.executable)
    tortoise = python.with_name("tortoise" + python.suffix)
    for command in (
        [tortoise, "-c", "app.db.TORTOISE_ORM", "migrate"],
        [python, "-m", "scripts.seed"],
    ):
        subprocess.run(command, cwd=BACKEND, check=True, capture_output=True)

    port = free_port()
    log_path = tmp_path_factory.mktemp("app") / "log.txt"
    with log_path.open("w") as log:
        app = subprocess.Popen(
            [python, "-m", "uvicorn", "tests.contract.fake_app:app", "--port", str(port)],
            cwd=BACKEND,
            # Without this, Windows leaves out the empty ones, and the app reads your .env instead
            env=dict(os.environ),
            stdout=log,
            stderr=log,
        )
        try:
            wait_until_up(app, port, log_path)
            yield f"127.0.0.1:{port}"
        finally:
            app.kill()
            app.wait()
            sql(drop, "postgres")


@pytest.fixture(scope="session")
def worker(address):
    """The real worker, on the test database. Call it to wait until it has done every ball."""
    process = subprocess.Popen(
        [sys.executable, "-m", "app.run"],
        cwd=BACKEND,
        env=os.environ | {"ROLE": "worker"},
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )

    def catch_up() -> None:
        for _ in range(150):
            assert process.poll() is None, "The worker stopped"
            if sql(
                "SELECT 1 FROM worker_state w, matches m "
                "WHERE m.id = 'demo' AND w.last_seq = m.last_seq"
            ):
                return
            time.sleep(0.1)
        pytest.fail("The worker didn't catch up in 15 seconds")

    try:
        yield catch_up
    finally:
        process.kill()
        process.wait()


def wait_until_up(app: subprocess.Popen, port: int, log_path: Path) -> None:
    for _ in range(150):
        if app.poll() is not None:
            break
        try:
            httpx.get(f"http://127.0.0.1:{port}/api/health", timeout=1)
            return
        except httpx.HTTPError:
            time.sleep(0.1)
    pytest.exit(f"The app didn't start:\n{log_path.read_text()}", 1)


@pytest.fixture(scope="session")
def api(address):
    """Sends requests to the app: api.get("/api/health")."""
    with httpx.Client(base_url=f"http://{address}", timeout=10) as client:
        yield client


@pytest.fixture(scope="session")
def before_first_ball(api):
    """What GET /api/matches said when no ball had ever been bowled."""
    for _ in range(50):  # the app may still be loading the match
        reply = api.get("/api/matches")
        if reply.status_code != 503:
            break
        time.sleep(0.1)
    return reply


class Game:
    """Plays the simulator: bowls balls and sends them to the app."""

    def __init__(self, api: httpx.Client) -> None:
        from app.simulator.loop import build_state

        self.api = api
        loop = api.post("/internal/loops", json={"matchId": "demo", "loopNo": 1}, headers=KEY)
        data = api.get("/internal/state", headers=KEY).json()
        self.state = build_state(data | {"loop": loop.json()})
        self.random = Random(1)  # the same match in every run
        self.finished = {}  # loop_no -> its state at the end

    def next_body(self, event: str | None = None) -> dict:
        """Bowl a ball, and return what the simulator would send for it."""
        from app.engine.bowl import bowl
        from app.engine.rules import apply_ball
        from app.simulator.client import ball_body

        ball = bowl(self.state, self.random, event)
        apply_ball(self.state, ball)
        return ball_body(ball, self.state)

    def send(self, body: dict) -> httpx.Response:
        return self.api.post("/internal/balls", json=body, headers=KEY)

    def next_loop(self) -> None:
        """Start the next T20, as the simulator does when one has ended."""
        from app.simulator.loop import build_state

        self.finished[self.state.loop_no] = self.state
        number = self.state.loop_no + 1
        body = {"matchId": "demo", "loopNo": number}
        loop = self.api.post("/internal/loops", json=body, headers=KEY)
        data = self.api.get("/internal/state", headers=KEY).json()
        self.state = build_state(data | {"loop": loop.json()})

    def bowl(self, event: str | None = None) -> dict:
        body = self.next_body(event)
        reply = self.send(body)
        assert reply.status_code == 200, reply.text
        return body


@pytest.fixture(scope="session")
def game(api, before_first_ball):
    """A match with 10 balls bowled already."""
    game = Game(api)
    for _ in range(10):
        game.bowl()
    return game
