"""Ends this process if its loop freezes. PRD 9.6.

    watchdog = Watchdog("simulator")
    watchdog.start()     # once
    watchdog.beat()      # in every round of the loop: "I'm still alive"

If beat() isn't called for 10 seconds, the process exits and Docker starts a new one.
The simulator and the worker each make their own.
"""

import logging
import os
import threading
import time

log = logging.getLogger(__name__)

FROZEN_AFTER = 10  # seconds
CHECK_EVERY = 2


class Watchdog:
    def __init__(self, name: str) -> None:
        self.name = name
        self._last_beat = time.monotonic()

    def start(self) -> None:
        # READ: a thread, not an asyncio task. If the loop is stuck, every asyncio task in
        # the process is stuck with it, so a task could never notice. A thread runs on its own.
        # daemon=True: this thread doesn't keep the process alive when we stop it normally
        self.beat()
        threading.Thread(target=self._watch, name=f"watchdog-{self.name}", daemon=True).start()

    def beat(self) -> None:
        # READ: monotonic, not the wall clock. The wall clock can be corrected and jump
        # forward, and that would look like a freeze
        self._last_beat = time.monotonic()

    def _watch(self) -> None:
        while True:
            time.sleep(CHECK_EVERY)
            silent_for = time.monotonic() - self._last_beat
            if silent_for > FROZEN_AFTER:
                log.critical(
                    "Frozen, exiting", extra={"loop": self.name, "seconds": round(silent_for)}
                )
                # READ: sys.exit() here would only end this thread. os._exit ends the whole
                # process at once, without waiting for the loop that is stuck
                os._exit(1)
