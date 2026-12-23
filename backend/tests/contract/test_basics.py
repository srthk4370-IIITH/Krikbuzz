"""Rules that hold for every address. PRD 13.1."""


def error_code(reply) -> str:
    """Also checks that the error has our one shape."""
    assert set(reply.json()) == {"error"}
    assert set(reply.json()["error"]) == {"code", "message"}
    return reply.json()["error"]["code"]


def test_health(api):
    reply = api.get("/api/health")
    assert reply.status_code == 200
    assert reply.json() == {"status": "ok"}


def test_every_reply_has_a_request_id(api):
    assert api.get("/api/health").headers["X-Request-Id"]
    assert api.get("/nowhere").headers["X-Request-Id"]


def test_unknown_address(api):
    reply = api.get("/nowhere")
    assert reply.status_code == 404
    assert error_code(reply) == "NOT_FOUND"


def test_any_website_may_call_us(api):
    reply = api.get("/api/health", headers={"Origin": "https://example.com"})
    assert reply.headers["Access-Control-Allow-Origin"] == "*"
