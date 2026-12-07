"""Wording: the phrases phishing emails use to rush you, in English and Hebrew, and the email's plain text."""
import re
from html.parser import HTMLParser

# shortcut: hand-picked phrases; a trained text model would catch rewordings these lists miss.
PHRASES = {
    # Asks for login or payment details
    "credentials": [
        "verify your account", "verify your identity", "verify your payment", "confirm your account",
        "confirm your identity", "confirm your password", "update your password", "update your payment",
        "update your billing", "enter your password", "reactivate your account", "validate your account",
        "log in to restore", "login to restore", "sign in to restore", "credit card details",
        "social security number",
        "אמת את פרטיך", "אמתו את פרטיכם", "אמת את החשבון", "אמתו את החשבון", "אימות החשבון", "אמת את זהותך",
        "אשר את פרטיך", "אשרו את פרטיכם", "עדכן את פרטי התשלום", "עדכנו את פרטי התשלום",
        "עדכן את פרטי האשראי", "עדכנו את פרטי האשראי", "פרטי כרטיס האשראי", "הזן את הסיסמה",
        "הזינו את הסיסמה", "עדכן את הסיסמה", "התחבר כדי לשחזר", "מספר תעודת הזהות",
    ],
    # Money bait
    "money": [
        "gift card", "wire transfer", "bitcoin", "cryptocurrency", "you have won", "you've won",
        "claim your prize", "claim your reward", "unclaimed funds", "inheritance",
        "כרטיס מתנה", "גיפט קארד", "העברה בנקאית", "ביטקוין", "זכית בפרס", "קבל את הפרס", "קבלו את הפרס",
        "פרס כספי", "ירושה",
    ],
    # Pressure or threat
    "pressure": [
        "within 24 hours", "within 48 hours", "within 12 hours", "urgent action", "action required",
        "final notice", "final warning", "account will be suspended", "account will be closed",
        "account has been suspended", "account has been locked", "account has been limited",
        "unusual activity", "suspicious activity", "unauthorized access", "failure to comply",
        "avoid suspension",
        "תוך 24 שעות", "תוך 48 שעות", "החשבון שלך ייחסם", "החשבון שלך ייסגר", "החשבון שלך נחסם",
        "החשבון שלך הושעה", "חשבונך ייחסם", "חשבונך הושעה", "פעילות חריגה", "פעילות חשודה",
        "התראה אחרונה", "פעולה נדרשת", "נדרשת פעולה",
    ],
}

# Invisible characters an attacker can put inside a word ("ver​ify") to slip past the lists.
_INVISIBLE = re.compile("[­​-‏‪-‮⁠-⁩﻿]")


class _TextParser(HTMLParser):
    """Collects the text a reader sees, skipping <style> and <script>."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.parts: list[str] = []
        self._skip = 0

    def handle_starttag(self, tag, attrs):
        if tag in ("style", "script"):
            self._skip += 1

    def handle_endtag(self, tag):
        if tag in ("style", "script") and self._skip:
            self._skip -= 1

    def handle_data(self, data):
        if not self._skip:
            self.parts.append(data)


def plain_text(html: str) -> str:
    """'<p>Verify   your<br>account</p>' -> 'verify your account': lowercase, one space between words."""
    parser = _TextParser()
    parser.feed(html)
    parser.close()
    return " ".join(_INVISIBLE.sub("", " ".join(parser.parts)).lower().split())


def phrases_in(text: str) -> dict[str, list[str]]:
    """{kind: phrases found} in text already passed through plain_text."""
    found = {kind: [p for p in phrases if p in text] for kind, phrases in PHRASES.items()}
    return {kind: hits for kind, hits in found.items() if hits}
