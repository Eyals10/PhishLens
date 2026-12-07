"""The checks. Each one looks at one part of the email and returns signals:
small findings with points and a plain-language reason for the user."""
import re
from dataclasses import dataclass

from brands import brand_in_text, lookalike_of
from domains import decode_punycode, display_name_of, domain_of, registrable_domain
from links import MAX_HOSTS, SHORTENERS, TRACKERS, domain_in_text, extract_links, host_of, is_ip
from safe_browsing import known_bad, without_private_parts
from virustotal import engine_counts, file_path, site_path
from domain_age import ages_in_days
from wording import phrases_in, plain_text

# Phishing domains are usually bought days before the attack; real companies' domains are years old.
NEW_DOMAIN_DAYS = 30

# One antivirus engine alone is often a false alarm; three agreeing is treated as confirmed.
# Fewer still adds 30 points (the Suspicious line), so a flagged site or file never shows "Looks safe".
VT_CONFIRMED = 3


@dataclass(frozen=True)
class Signal:
    group: str              # "auth", "identity", "links", "attachments" or "wording"
    points: int
    reason: str             # plain-language sentence shown to the user
    override: bool = False  # True = Malicious no matter what the total is


# ── Authentication: SPF / DKIM / DMARC ─────────────────────────────────────────

_AUTH_RESULT = re.compile(r"\b(spf|dkim|dmarc)=([a-z]+)", re.IGNORECASE)


def check_auth(auth_results: str) -> list[Signal]:
    """Read Gmail's SPF / DKIM / DMARC verdicts from the Authentication-Results header."""
    if not auth_results.strip():  # no header (e.g. your own sent mail): nothing to judge
        return []

    results: dict[str, set[str]] = {}  # e.g. {"dkim": {"fail", "pass"}}: an email can carry several signatures
    for method, result in _AUTH_RESULT.findall(auth_results):
        results.setdefault(method.lower(), set()).add(result.lower())
    spf, dkim, dmarc = (results.get(m, set()) for m in ("spf", "dkim", "dmarc"))

    signals = []
    if "fail" in spf:
        signals.append(Signal("auth", 15,
                              "The sending server isn't authorized to send email for this domain (SPF failed)."))
    elif "softfail" in spf:
        signals.append(Signal("auth", 5,
                              "The sending server isn't on the domain's approved list (SPF soft fail)."))
    if "pass" not in dkim:  # one valid signature is enough
        if "fail" in dkim:
            signals.append(Signal("auth", 10,
                                  "The email's digital signature is broken, so it may be forged or altered (DKIM failed)."))
        else:
            signals.append(Signal("auth", 10, "The email has no digital signature (DKIM missing)."))
    if "fail" in dmarc:
        signals.append(Signal("auth", 20,
                              "The sender's domain says this email isn't really from them (DMARC failed)."))
    return signals


# ── Identity: who the sender pretends to be ───────────────────────────────────

def check_identity(sender: str, reply_to: str) -> list[Signal]:
    """Is the sender pretending to be someone else?"""
    domain = domain_of(sender)
    if not domain:
        return []
    signals = []

    # 1. The address itself imitates a brand: paypa1.com, rnicrosoft.com
    brand = lookalike_of(domain)
    if brand:
        reason = f"The sender's domain ({domain}) imitates {brand}."
        if decode_punycode(domain) != domain:
            reason += " It uses look-alike foreign letters to hide this."
        signals.append(Signal("identity", 30, reason))

    # 2. The display name claims a brand the address doesn't belong to: "PayPal Security" <x@gmail.com>
    claimed = brand_in_text(display_name_of(sender))
    if claimed:
        name, domains = claimed
        if registrable_domain(domain) not in domains:
            signals.append(Signal("identity", 25, f"The sender's name says {name}, but the email comes from "
                                                  f"{domain}, which isn't {name}'s domain."))

    # 3. Replies go to a different company than the sender's
    reply_domain = domain_of(reply_to)
    if reply_domain and registrable_domain(reply_domain) != registrable_domain(domain):
        signals.append(Signal("identity", 15,
                              f"Replies would go to {reply_domain}, not to the sender's domain ({domain})."))

    # 4. The sender's domain is brand new
    reg = registrable_domain(domain)
    days = ages_in_days([reg]).get(reg)
    if days is not None and days < NEW_DOMAIN_DAYS:
        signals.append(Signal("identity", 25, f"The sender's domain ({reg}) was registered {_ago(days)}."))
    return signals


# ── Links: where they really go ───────────────────────────────────────────────

# "known_bad" is Google confirming the site, so it also forces Malicious (see the override below).
# "too_many" equals "lookalike", the check it replaces, so padding with harmless links never lowers the score.
_LINK_POINTS = {"known_bad": 45, "vt_confirmed": 45, "mismatch": 25, "lookalike": 25, "too_many": 25, "ip": 20,
                "vt_flagged": 30, "new_site": 25, "punycode": 15, "shortener": 5}


def check_links(html_body: str) -> list[Signal]:
    """Where do the links really go? One signal per kind of problem, however many links have it."""
    found: dict[str, list[str]] = {}
    seen_hosts: dict[str, str | None] = {}  # host -> brand it imitates; the costly check runs once per host
    checked: dict[str, None] = {}           # unique links for Google, private parts removed (keeps order)
    suspect: dict[str, None] = {}           # hosts another check flagged: VirusTotal asks about these first
    for href, text in extract_links(html_body):
        host = host_of(href)
        if not host:  # mailto:, javascript:, broken links
            continue
        checked[without_private_parts(href)] = None
        findings_before = sum(map(len, found.values()))
        if host not in seen_hosts:
            if len(seen_hosts) < MAX_HOSTS:
                seen_hosts[host] = lookalike_of(host)
            else:  # skip only the slow check; the cheap checks below still run on every link
                found["too_many"] = ["This email links to an unusual number of different websites."]

        reg = registrable_domain(host)
        shown = domain_in_text(text)
        if shown and registrable_domain(shown) != reg and reg not in TRACKERS:
            found.setdefault("mismatch", []).append(f"A link says {shown} but really goes to {host}.")
        brand = seen_hosts.get(host)
        if brand:
            found.setdefault("lookalike", []).append(f"A link goes to {host}, which imitates {brand}.")
        if is_ip(host):
            found.setdefault("ip", []).append(
                f"A link goes to a bare IP address ({host}) instead of a named website.")
        if "xn--" in host:
            found.setdefault("punycode", []).append(f"A link's address ({host}) uses look-alike foreign letters.")
        if reg in SHORTENERS:
            found.setdefault("shortener", []).append(f"A link uses a shortener ({host}) that hides where it leads.")
        if sum(map(len, found.values())) > findings_before:
            suspect[host] = None

    # One request to Google for all the links together.
    for url, threat in known_bad(list(checked)).items():
        found.setdefault("known_bad", []).append(f"A link goes to a site Google lists as {threat} ({host_of(url)}).")

    # VirusTotal by website, not by link (only the host is sent). Flagged sites first: the free key allows few lookups.
    sites = {site_path(h): h for h in [*suspect, *seen_hosts]}
    for path, engines in engine_counts(list(sites)).items():
        if engines:
            kind = "vt_confirmed" if engines >= VT_CONFIRMED else "vt_flagged"
            found.setdefault(kind, []).append(
                f"{_engines(engines)} on VirusTotal flag a linked site ({sites[path]}).")

    # Brand-new sites, flagged ones asked about first (an IP address has no registration date).
    site_domains = [registrable_domain(h) for h in [*suspect, *seen_hosts] if not is_ip(h)]
    for reg, days in ages_in_days(site_domains).items():
        if days < NEW_DOMAIN_DAYS:
            found.setdefault("new_site", []).append(f"A link goes to {reg}, a site registered {_ago(days)}.")
    return _one_per_kind("links", _LINK_POINTS, found, overrides=("known_bad", "vt_confirmed"))


# ── Attachments: is a file hiding what it is? ─────────────────────────────────

_BIDI = re.compile("[\u202A-\u202E\u2066-\u2069]")  # invisible characters that flip how text is displayed

RUNS_CODE = {"exe", "scr", "com", "bat", "cmd", "pif", "msi", "js", "jse", "vbs", "vbe", "wsf",
             "hta", "ps1", "jar", "lnk", "iso", "img", "html", "htm"}
DECOYS = {"pdf", "doc", "docx", "xls", "xlsx", "ppt", "pptx", "txt", "jpg", "jpeg", "png", "gif", "zip"}
MACROS = {"docm", "xlsm", "pptm", "dotm", "xlam"}

_ATTACHMENT_POINTS = {"vt_confirmed": 50, "disguised": 35, "runs_code": 30, "vt_flagged": 30, "macro": 20,
                      "locked": 20}


def check_attachments(names: list[str], hashes: list[str] = (), locked: list[str] = ()) -> list[Signal]:
    """Judge attachments by file name (hidden real types, programs, macro files), by hash on VirusTotal,
    and by password-protected zips. Files inside zips arrive in names as 'archive.zip/inner.exe'."""
    found: dict[str, list[str]] = {}
    for name in locked:
        # Attackers lock zips so antivirus can't look inside; real senders do it too, so this alone stays Safe.
        found.setdefault("locked", []).append(
            f"The attachment {_BIDI.sub('', name).strip()} is password-protected, so its contents can't be scanned.")
    for engines in engine_counts([file_path(h) for h in hashes]).values():
        if engines:
            kind = "vt_confirmed" if engines >= VT_CONFIRMED else "vt_flagged"
            found.setdefault(kind, []).append(f"{_engines(engines)} on VirusTotal flag an attachment as malware.")
    for name in names:
        shown = _BIDI.sub("", name).strip()  # never put the flipping characters in our own card
        # Windows drops trailing dots and spaces when saving, so "setup.exe. " lands on disk as "setup.exe".
        parts = [p.strip() for p in shown.lower().rstrip(". ").split(".")]
        ext = parts[-1] if len(parts) > 1 else ""
        if _BIDI.search(name) or (len(parts) > 2 and ext in RUNS_CODE and parts[-2] in DECOYS):
            found.setdefault("disguised", []).append(f"The attachment {shown} hides its real file type (.{ext}).")
        elif ext in RUNS_CODE:
            found.setdefault("runs_code", []).append(
                f"The attachment {shown} is a file type that can run code or show a fake login page (.{ext}).")
        elif ext in MACROS:
            found.setdefault("macro", []).append(
                f"The attachment {shown} is an Office file with macros, which can run code.")
    return _one_per_kind("attachments", _ATTACHMENT_POINTS, found, overrides=("disguised", "vt_confirmed"))


# ── Wording: is the email rushing you? ────────────────────────────────────────

_WORDING_POINTS = {"credentials": 15, "money": 15, "pressure": 10}
_WORDING_REASONS = {"credentials": "The email asks for login or payment details",
                    "money": "The email dangles money or asks for it",
                    "pressure": "The email pressures or threatens you"}


def check_wording(subject: str, html_body: str) -> list[Signal]:
    """Phrases phishing uses to rush you, in the subject and the text, in English and Hebrew."""
    found = {kind: [f'{_WORDING_REASONS[kind]} ("{p}").' for p in phrases]
             for kind, phrases in phrases_in(plain_text(subject + "\n" + html_body)).items()}
    return _one_per_kind("wording", _WORDING_POINTS, found)


# ── Shared ─────────────────────────────────────────────────────────────────────

def _engines(n: int) -> str:
    return f"{n} antivirus engine{'' if n == 1 else 's'}"


def _ago(days: int) -> str:
    return "today" if days <= 0 else f"{days} day{'' if days == 1 else 's'} ago"


def _one_per_kind(group: str, points_by_kind: dict[str, int], found: dict[str, list[str]],
                  overrides: tuple[str, ...] = ()) -> list[Signal]:
    """One signal per kind of problem; extra cases become '(and N more)'."""
    signals = []
    for kind, points in points_by_kind.items():
        if kind in found:
            reasons = found[kind]
            more = f" (and {len(reasons) - 1} more)" if len(reasons) > 1 else ""
            signals.append(Signal(group, points, reasons[0] + more, kind in overrides))
    return signals
