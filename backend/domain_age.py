"""Domain age: asks RDAP (the modern WHOIS: free, no key) when a domain was registered.
Phishing sites are usually days old; real companies' domains are years old."""
import logging
import time
from datetime import datetime, timezone

import requests

_API = "https://rdap.org/domain/"  # forwards each question to the registry that runs the domain's ending
TIMEOUT = 3          # seconds for one request
TOTAL_BUDGET = 4     # seconds for all lookups of one check: the add-on must answer well within Gmail's 30 s
MAX_DOMAINS = 10     # real emails link to a few sites; the rest of a long list is skipped
CACHE_SECONDS = 86400
# shortcut: lives in this server's memory, so a restart forgets it and it never shrinks;
# fine for one user, move to a shared store with a size limit if many people use the server.
_cache: dict[str, tuple[float, datetime | None]] = {}  # domain -> (when asked, registration date or None)


def ages_in_days(domains: list[str]) -> dict[str, int]:
    """{domain: days since it was registered} for the first MAX_DOMAINS domains whose registry answers.
    Domains it can't learn about are left out: unknown is not bad."""
    ages: dict[str, int] = {}
    deadline = time.monotonic() + TOTAL_BUDGET
    for domain in list(dict.fromkeys(domains))[:MAX_DOMAINS]:  # drop repeats, keep order
        cached = _cache.get(domain)
        if cached and time.monotonic() - cached[0] < CACHE_SECONDS:
            registered = cached[1]
        else:
            left = deadline - time.monotonic()
            if left <= 0:
                logging.warning("Domain age check stopped: time budget used up")
                break
            try:
                r = requests.get(_API + domain, headers={"Accept": "application/rdap+json"},
                                 timeout=min(TIMEOUT, left))
                registered = None if r.status_code == 404 else _registration_date(r)
            except (requests.RequestException, ValueError, KeyError, TypeError) as e:
                status = getattr(getattr(e, "response", None), "status_code", None)
                logging.warning("Domain age lookup skipped: %s", status or type(e).__name__)
                continue  # not cached: a passing failure shouldn't hide the domain for a day
            _cache[domain] = (time.monotonic(), registered)
        if registered:
            ages[domain] = (datetime.now(timezone.utc) - registered).days
    return ages


def _registration_date(r: requests.Response) -> datetime | None:
    r.raise_for_status()
    for event in r.json().get("events", []):
        if event.get("eventAction") == "registration":
            date = datetime.fromisoformat(event["eventDate"])
            return date if date.tzinfo else date.replace(tzinfo=timezone.utc)
    return None
