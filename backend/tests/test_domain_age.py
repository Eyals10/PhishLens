from datetime import datetime, timedelta, timezone

import pytest
import requests

import domain_age
from signals import check_identity, check_links


class FakeResponse:
    def __init__(self, status, registered=None):
        self.status_code, self.registered = status, registered

    def raise_for_status(self):
        if self.status_code >= 400:
            raise requests.HTTPError(response=self)

    def json(self):
        return {"events": [{"eventAction": "last changed", "eventDate": "2025-01-01T00:00:00Z"},
                           {"eventAction": "registration", "eventDate": self.registered}]}


@pytest.fixture
def rdap(monkeypatch):
    """A fake RDAP: rdap['ages'] = {domain: days old}; unknown domains get 404. Records every domain asked."""
    state = {"ages": {}, "asked": []}

    def fake_get(url, headers, timeout):
        if not url.startswith(domain_age._API):  # requests is shared with the other checks
            return FakeResponse(404)
        domain = url.removeprefix(domain_age._API)
        state["asked"].append(domain)
        if domain not in state["ages"]:
            return FakeResponse(404)
        when = datetime.now(timezone.utc) - timedelta(days=state["ages"][domain])
        return FakeResponse(200, when.isoformat().replace("+00:00", "Z"))

    monkeypatch.setattr(domain_age.requests, "get", fake_get)
    return state


def test_new_sender_domain_flagged(rdap):
    rdap["ages"]["fresh-bank.com"] = 6
    [signal] = check_identity("Bank <x@mail.fresh-bank.com>", "")
    assert (signal.points, signal.group) == (25, "identity")
    assert "fresh-bank.com" in signal.reason and "6 days ago" in signal.reason
    assert rdap["asked"] == ["fresh-bank.com"]  # the main domain, not mail.fresh-bank.com


def test_old_sender_domain_is_fine(rdap):
    rdap["ages"]["old-bank.com"] = 4000
    assert check_identity("x@old-bank.com", "") == []


def test_new_linked_site_flagged(rdap):
    rdap["ages"]["evil-shop.com"] = 0
    [signal] = check_links('<a href="https://login.evil-shop.com/pay">Pay</a>')
    assert signal.points == 25 and "registered today" in signal.reason


def test_ip_links_are_not_asked(rdap):
    check_links('<a href="http://185.23.11.4/x">x</a>')
    assert rdap["asked"] == []


def test_flagged_sites_are_asked_first_and_the_list_is_capped(rdap):
    html = "".join(f'<a href="https://site{i}.com">x</a>' for i in range(15)) + '<a href="https://bit.ly/x">x</a>'
    check_links(html)
    assert rdap["asked"][0] == "bit.ly" and len(rdap["asked"]) == domain_age.MAX_DOMAINS


def test_unknown_domain_adds_nothing(rdap):
    assert check_identity("x@no-rdap.example", "") == []


def test_answers_are_remembered(rdap):
    rdap["ages"]["fresh-bank.com"] = 6
    check_identity("x@fresh-bank.com", "")
    check_identity("x@fresh-bank.com", "")
    assert rdap["asked"] == ["fresh-bank.com"]


def test_rdap_down_skips_only_this_check(monkeypatch):
    def timeout(*a, **k):
        raise requests.Timeout()

    monkeypatch.setattr(domain_age.requests, "get", timeout)
    assert [s.points for s in check_links('<a href="https://bit.ly/x">x</a>')] == [5]  # shortener check still works
