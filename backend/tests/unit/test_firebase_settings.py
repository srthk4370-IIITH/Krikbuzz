"""What the website gets for "Continue with Google"."""

from app.auth import firebase


def test_only_the_two_public_settings(monkeypatch):
    account = '{"project_id": "gully", "private_key": "never show this"}'
    monkeypatch.setattr(firebase.settings, "firebase_credentials_json", account)
    monkeypatch.setattr(firebase.settings, "firebase_web_api_key", "web-key")
    assert firebase.web_settings() == {"apiKey": "web-key", "projectId": "gully"}


def test_nothing_if_one_is_missing(monkeypatch):
    monkeypatch.setattr(firebase.settings, "firebase_credentials_json", "")
    monkeypatch.setattr(firebase.settings, "firebase_web_api_key", "web-key")
    assert firebase.web_settings() == {"apiKey": None, "projectId": None}
