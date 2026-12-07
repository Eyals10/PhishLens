"""VirusTotal: asks ~70 antivirus engines what they think of an attachment (by its SHA-256 hash) or a website.
Files are never uploaded: VirusTotal shares uploads with its paying customers."""
import logging
import os
import time

import requests

from links import is_ip

_API = "https://www.virustotal.com/api/v3"
TIMEOUT = 3             # seconds for one request
TOTAL_BUDGET = 5        # seconds for all lookups of one email: the add-on must answer well within Gmail's 30 s
CACHE_SECONDS = 86400   # reopening an email, or the same site in another email, costs no lookup for a day
# shortcut: lives in this server's memory, so a restart forgets it and it never shrinks;
# fine for one user, move to a shared store with a size limit if many people use the server.
_cache: dict[str, tuple[float, int]] = {}  # "files/<hash>" -> (when asked, engines that said malicious)


def file_path(sha256: str) -> str:
    return f"files/{sha256}"


def site_path(host: str) -> str:
    return f"ip_addresses/{host}" if is_ip(host) else f"domains/{host}"


def engine_counts(paths: list[str]) -> dict[str, int]:
    """{path: engines calling it malicious} for every path VirusTotal knows. Asks in the given order and
    stops at the first 429: the free key allows 4 lookups a minute and 500 a day."""
    key = os.environ.get("VIRUSTOTAL_KEY", "").strip()  # a key pasted into Secret Manager may carry a newline
    if not key:
        return {}
    counts: dict[str, int] = {}
    deadline = time.monotonic() + TOTAL_BUDGET
    for path in dict.fromkeys(paths):  # drop repeats, keep order
        cached = _cache.get(path)
        if cached and time.monotonic() - cached[0] < CACHE_SECONDS:
            counts[path] = cached[1]
            continue
        left = deadline - time.monotonic()
        if left <= 0:
            logging.warning("VirusTotal check stopped: time budget used up")
            break
        try:
            r = requests.get(f"{_API}/{path}", headers={"x-apikey": key}, timeout=min(TIMEOUT, left))
            if r.status_code == 429:
                logging.warning("VirusTotal check stopped: lookup limit reached")
                break
            if r.status_code == 404:  # never seen: unknown is not bad
                count = 0
            else:
                r.raise_for_status()
                count = int(r.json()["data"]["attributes"]["last_analysis_stats"].get("malicious", 0))
        except (requests.RequestException, ValueError, KeyError, TypeError) as e:
            # Log only the kind of failure: the full error text contains the key.
            status = getattr(getattr(e, "response", None), "status_code", None)
            logging.warning("VirusTotal lookup skipped: %s", status or type(e).__name__)
            continue
        _cache[path] = (time.monotonic(), count)
        counts[path] = count
    return counts
