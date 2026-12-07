import pytest
import requests

import virustotal
from scoring import score_signals
from signals import check_attachments, check_links

BAD_FILE = "a" * 64


class FakeResponse:
    def __init__(self, status, malicious=0):
        self.status_code, self.malicious = status, malicious

    def raise_for_status(self):
        if self.status_code >= 400:
            raise requests.HTTPError(response=self)

    def json(self):
        return {"data": {"attributes": {"last_analysis_stats": {"malicious": self.malicious}}}}


@pytest.fixture
def vt(monkeypatch):
    """Pretend a key is set. A fake VirusTotal answers from vt['known'] ({path: engines}), 404 for the rest,
    429 once vt['limit'] lookups were made, and records every path asked."""
    monkeypatch.setenv("VIRUSTOTAL_KEY", "test-key")
    monkeypatch.setattr(virustotal, "_cache", {})
    state = {"known": {}, "asked": [], "limit": 99}

    def fake_get(url, headers, timeout):
        if not url.startswith(virustotal._API):  # requests is shared: the domain age check lands here too
            return FakeResponse(404)
        path = url.removeprefix(virustotal._API + "/")
        if len(state["asked"]) >= state["limit"]:
            return FakeResponse(429)
        state["asked"].append(path)
        return FakeResponse(200, state["known"][path]) if path in state["known"] else FakeResponse(404)

    monkeypatch.setattr(virustotal.requests, "get", fake_get)
    return state


def test_no_key_means_no_request(monkeypatch):
    monkeypatch.delenv("VIRUSTOTAL_KEY", raising=False)
    monkeypatch.setattr(virustotal.requests, "get", lambda *a, **k: pytest.fail("must not call VirusTotal"))
    assert check_attachments(["a.pdf"], [BAD_FILE]) == []


def test_confirmed_attachment_forces_malicious(vt):
    vt["known"][f"files/{BAD_FILE}"] = 12
    [signal] = check_attachments(["invoice.pdf"], [BAD_FILE])
    assert signal.override and "12 antivirus engines" in signal.reason


def test_one_engine_makes_it_suspicious_not_malicious(vt):
    vt["known"][f"files/{BAD_FILE}"] = 1
    [signal] = check_attachments(["invoice.pdf"], [BAD_FILE])
    assert (signal.points, signal.override) == (30, False) and "1 antivirus engine " in signal.reason
    assert score_signals([signal])["verdict"] == "Suspicious"


def test_two_engines_on_a_site_make_it_suspicious(vt):
    vt["known"]["domains/freemoney.example"] = 2
    result = score_signals(check_links('<a href="https://freemoney.example/payroll/verify">x</a>'))
    assert (result["score"], result["verdict"]) == (30, "Suspicious")


def test_unknown_file_is_not_bad(vt):
    assert check_attachments(["invoice.pdf"], [BAD_FILE]) == []


def test_confirmed_site_forces_malicious_and_sends_only_the_host(vt):
    vt["known"]["domains/evil.example"] = 5
    [signal] = check_links('<a href="https://evil.example/login?token=secret">Log in</a>')
    assert signal.override and "evil.example" in signal.reason
    assert vt["asked"] == ["domains/evil.example"]


def test_ip_address_uses_the_ip_lookup(vt):
    check_links('<a href="http://185.23.11.4/x">x</a>')
    assert vt["asked"] == ["ip_addresses/185.23.11.4"]


def test_flagged_sites_are_asked_first(vt):
    html = ('<a href="https://fine.example">a</a>'
            '<a href="https://bit.ly/x">b</a>')  # the shortener is flagged, so it goes first
    check_links(html)
    assert vt["asked"] == ["domains/bit.ly", "domains/fine.example"]


def test_limit_reached_stops_asking(vt):
    vt["limit"] = 1
    html = "".join(f'<a href="https://site{i}.example">x</a>' for i in range(5))
    check_links(html)
    assert vt["asked"] == ["domains/site0.example"]  # the 429 on the second ends the check


def test_answers_are_remembered(vt):
    vt["known"][f"files/{BAD_FILE}"] = 12
    check_attachments([], [BAD_FILE])
    check_attachments([], [BAD_FILE])
    assert vt["asked"] == [f"files/{BAD_FILE}"]


def test_virustotal_down_skips_only_this_check(vt, monkeypatch):
    def timeout(*a, **k):
        raise requests.Timeout()

    monkeypatch.setattr(virustotal.requests, "get", timeout)
    assert [s.points for s in check_attachments(["setup.exe"], [BAD_FILE])] == [30]  # name check still works
