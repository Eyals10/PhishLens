import io

import pytest
from fastapi.testclient import TestClient
from PIL import Image

import main

client = TestClient(main.app)


@pytest.fixture(autouse=True)
def configured_server(monkeypatch):
    """Every test starts with an audience set, like the real deployed server."""
    monkeypatch.setattr(main, "TOKEN_AUDIENCE", "test-audience")
    main._recent.clear()  # each test starts with no requests counted
    yield
    main.app.dependency_overrides.clear()


@pytest.fixture
def logged_in():
    """Skip the real token check, pretending a valid user is logged in."""
    main.app.dependency_overrides[main.verify_user] = lambda: "user@example.com"


def test_health():
    assert client.get("/health").json() == {"status": "ok"}


def test_missing_token_rejected():
    assert client.post("/analyze", json={}).status_code == 401


def test_fake_token_rejected():
    r = client.post("/analyze", json={}, headers={"Authorization": "Bearer not-a-real-token"})
    assert r.status_code == 401


def test_unconfigured_server_fails_closed(monkeypatch):
    monkeypatch.setattr(main, "TOKEN_AUDIENCE", "")
    r = client.post("/analyze", json={}, headers={"Authorization": "Bearer anything"})
    assert r.status_code == 503


def test_logged_in_user_gets_a_score(logged_in):
    r = client.post("/analyze", json={"sender": "a@b.com", "subject": "hi"})
    assert r.status_code == 200
    assert set(r.json()) == {"score", "verdict", "reasons", "signals"}


def test_oversized_sender_rejected(logged_in):
    r = client.post("/analyze", json={"sender": "x" * 501})
    assert r.status_code == 422


def send_as(user, times):
    """Send `times` requests as `user`; returns the status codes."""
    main.app.dependency_overrides[main.verify_user] = lambda: user
    return [client.post("/analyze", json={}).status_code for _ in range(times)]


def test_flood_is_stopped_after_the_limit():
    assert send_as("attacker", main.RATE_LIMIT + 1) == [200] * main.RATE_LIMIT + [429]


def test_one_users_flood_does_not_block_others():
    send_as("attacker", main.RATE_LIMIT + 1)
    assert send_as("someone-else", 1) == [200]


def test_limit_resets_after_the_window(monkeypatch):
    clock = [1000.0]
    monkeypatch.setattr(main, "monotonic", lambda: clock[0])  # a fake clock, so the test doesn't wait
    assert send_as("user", main.RATE_LIMIT + 1)[-1] == 429
    clock[0] += main.RATE_WINDOW
    assert send_as("user", 1) == [200]


def test_gauge_is_public_animated_gif():
    r = client.get("/gauge/85.gif")  # no token: Gmail's image fetch can't send one
    assert r.status_code == 200 and r.headers["content-type"] == "image/gif"
    assert Image.open(io.BytesIO(r.content)).is_animated


def test_gauge_served_from_ready_file(monkeypatch, tmp_path):
    (tmp_path / "42.gif").write_bytes(b"GIF89a ready-made")  # what the Docker build leaves behind
    monkeypatch.setattr(main, "GAUGES", tmp_path)
    assert client.get("/gauge/42.gif").content == b"GIF89a ready-made"


def test_gauge_rejects_out_of_range_scores():
    assert client.get("/gauge/101.gif").status_code == 422
