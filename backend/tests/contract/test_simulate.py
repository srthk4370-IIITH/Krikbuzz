"""POST /simulate: who may use it. PRD 13.2. No simulator runs in these tests."""

import pytest

from tests.contract.test_auth import bearer
from tests.contract.test_basics import error_code
from tests.contract.test_chat import new_fan

SIMULATE = "/api/matches/demo/simulate"
ADMIN = bearer("admin-token")


def test_guest_and_fan_may_not(api):
    guest = api.post(SIMULATE, json={"event": "wicket"})
    assert (guest.status_code, error_code(guest)) == (401, "NOT_LOGGED_IN")
    fan = api.post(SIMULATE, json={"event": "wicket"}, headers=new_fan(api, "Farhan"))
    assert (fan.status_code, error_code(fan)) == (403, "ADMIN_ONLY")


def test_made_up_event(api):
    reply = api.post(SIMULATE, json={"event": "seven"}, headers=ADMIN)
    assert (reply.status_code, error_code(reply)) == (400, "INVALID_INPUT")


@pytest.mark.parametrize("body", [{"json": {"event": "six"}}, {"json": {}}, {}])
def test_admin_may_but_there_is_no_simulator(api, body):
    reply = api.post(SIMULATE, headers=ADMIN, **body)
    assert (reply.status_code, error_code(reply)) == (503, "SIMULATOR_UNAVAILABLE")
