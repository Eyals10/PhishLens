from types import SimpleNamespace

import pytest

import domain_age


@pytest.fixture(autouse=True)
def no_domain_age_network(monkeypatch):
    """The domain age check needs no key, so without this every test would call the real RDAP service.
    By default every domain is unknown (404); tests of that check replace this fake with their own."""
    monkeypatch.setattr(domain_age.requests, "get", lambda *a, **k: SimpleNamespace(status_code=404))
    monkeypatch.setattr(domain_age, "_cache", {})
