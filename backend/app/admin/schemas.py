"""What an admin can ask for. Used by our backend, and by the simulator."""

from typing import Literal

from pydantic import BaseModel


class SimulateBody(BaseModel):
    # READ: Literal means "one of exactly these". Anything else gets a 400, so the simulator
    # never sees a made-up event. None is a normal random ball. The names are those in odds.py
    event: (
        Literal["dot", "one", "two", "three", "four", "six", "wicket", "wide", "noball"] | None
    ) = None
