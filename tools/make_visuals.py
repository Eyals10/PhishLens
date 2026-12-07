"""Draws the README pictures docs/hero.svg, docs/pipeline.svg and docs/tricks.svg.
Change the text here, then run from the repo root: backend/.venv/Scripts/python tools/make_visuals.py"""
import base64
import io
import math
import sys
from pathlib import Path
from xml.sax.saxutils import escape

from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
DOCS = ROOT / "docs"
FONT = "font-family=\"'Segoe UI', 'Helvetica Neue', Arial, sans-serif\""
MONO = "font-family=\"Consolas, 'SFMono-Regular', Menlo, monospace\""
GREEN, ORANGE, RED = "#1E9E4A", "#E37400", "#D93025"
NAVY, INK, MUTED, LINE = "#14233F", "#1F2937", "#5B6475", "#D0D7DE"


def svg(w, h, body):
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" {FONT}>\n'
            + body + "\n</svg>\n")


def text(x, y, s, size=16, fill=INK, weight="normal", anchor="start", extra=""):
    return (f'<text x="{x}" y="{y}" font-size="{size}" fill="{fill}" font-weight="{weight}" '
            f'text-anchor="{anchor}" {extra}>{escape(s)}</text>')


def point(cx, cy, r, score):
    a = math.radians(180 - 1.8 * score)
    return cx + r * math.cos(a), cy - r * math.sin(a)


def gauge(cx, cy, r, width, needle_score, bg=None):
    parts = []
    for start, end, color in ((0, 30, GREEN), (30, 70, ORANGE), (70, 100, RED)):
        (x1, y1), (x2, y2) = point(cx, cy, r, start + 0.8), point(cx, cy, r, end - 0.8)
        parts.append(f'<path d="M{x1:.1f},{y1:.1f} A{r},{r} 0 0 1 {x2:.1f},{y2:.1f}" fill="none" '
                     f'stroke="{color}" stroke-width="{width}"/>')
    nx, ny = point(cx, cy, r * 0.78, needle_score)
    needle = bg or "#E8EEF9"
    parts.append(f'<line x1="{cx}" y1="{cy}" x2="{nx:.1f}" y2="{ny:.1f}" stroke="{needle}" '
                 f'stroke-width="{max(3, width // 4)}" stroke-linecap="round"/>')
    parts.append(f'<circle cx="{cx}" cy="{cy}" r="{max(5, width // 2.6):.0f}" fill="{needle}"/>')
    return "\n".join(parts)


def pill(x, y, w, label, color, h=34, size=16):
    return (f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{h / 2}" fill="{color}"/>'
            + text(x + w / 2, y + h / 2 + size * 0.35, label, size, "#FFFFFF", "600", "middle"))


# ── Hero ──────────────────────────────────────────────────────────────────────

def hero():
    logo = Image.open(DOCS / "logo.png").convert("RGBA").resize((200, 200), Image.LANCZOS)
    buf = io.BytesIO()
    logo.save(buf, "PNG", optimize=True)
    data = base64.b64encode(buf.getvalue()).decode()
    body = f"""<defs>
  <linearGradient id="bg" x1="0" y1="0" x2="1" y2="1">
    <stop offset="0" stop-color="#0E1A33"/><stop offset="1" stop-color="#1D3461"/>
  </linearGradient>
  <radialGradient id="glow" cx="0.5" cy="0.5" r="0.5">
    <stop offset="0" stop-color="#3B6FD8" stop-opacity="0.35"/><stop offset="1" stop-color="#3B6FD8" stop-opacity="0"/>
  </radialGradient>
  <clipPath id="disc"><circle cx="170" cy="180" r="112"/></clipPath>
</defs>
<rect width="1200" height="360" rx="18" fill="url(#bg)"/>
<circle cx="170" cy="180" r="190" fill="url(#glow)"/>
<circle cx="1010" cy="200" r="200" fill="url(#glow)"/>
<circle cx="170" cy="180" r="118" fill="#FFFFFF" stroke="#3B6FD8" stroke-opacity="0.5" stroke-width="4"/>
<g clip-path="url(#disc)"><rect x="50" y="60" width="240" height="240" fill="#FFFFFF"/>
<image x="80" y="90" width="180" height="180" href="data:image/png;base64,{data}"/></g>
{text(330, 158, "PhishLens", 82, "#FFFFFF", "700")}
{text(334, 208, "See what every email is really hiding.", 28, "#C9D6F0")}
{text(334, 246, "Gmail add-on · explainable risk score · English + Hebrew", 18, "#8FA3C7")}
{pill(334, 278, 118, "Safe 0–29", GREEN)}
{pill(462, 278, 176, "Suspicious 30–69", ORANGE)}
{pill(648, 278, 176, "Malicious 70–100", RED)}
{gauge(1010, 210, 108, 26, 85)}
{text(1010, 268, "85", 40, "#FF7A6B", "700", "middle")}
{text(902, 236, "0", 14, "#8FA3C7", anchor="middle")}
{text(1118, 236, "100", 14, "#8FA3C7", anchor="middle")}"""
    return svg(1200, 360, body)


# ── Pipeline ──────────────────────────────────────────────────────────────────

def box(x, y, w, h, title, lines, accent=NAVY, title_size=18):
    out = [f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="12" fill="#FFFFFF" stroke="{LINE}" stroke-width="1.5"/>',
           f'<rect x="{x}" y="{y}" width="{w}" height="6" rx="3" fill="{accent}"/>',
           text(x + w / 2, y + 34, title, title_size, accent, "700", "middle")]
    for i, line in enumerate(lines):
        out.append(text(x + w / 2, y + 60 + i * 21, line, 14, MUTED, anchor="middle"))
    return "\n".join(out)


def arrow(x1, y1, x2, y2, dashed=False):
    dash = ' stroke-dasharray="6 5"' if dashed else ""
    return (f'<line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" stroke="#8A94A6" stroke-width="2"{dash} '
            f'marker-end="url(#arrow)"/>')


def pipeline():
    checks = [("Authentication", "SPF · DKIM · DMARC", "cap 35", "#5B6CFF"),
              ("Identity", "brand fakes · new domain", "cap 50", "#9B51E0"),
              ("Links", "where they really go", "cap 45", "#1A73E8"),
              ("Attachments", "names · zips · malware", "cap 50", "#00897B"),
              ("Wording", "pressure · EN + HE", "cap 25", "#C2185B")]
    parts = ["""<defs><marker id="arrow" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="8" markerHeight="8"
  orient="auto-start-reverse"><path d="M0,0 L10,5 L0,10 z" fill="#8A94A6"/></marker></defs>""",
             '<rect width="1200" height="600" rx="18" fill="#F6F8FA"/>',
             text(600, 44, "How PhishLens scores an email", 24, NAVY, "700", "middle"),
             text(600, 70, "Everything happens while the email is open, and nothing is stored.", 15, MUTED,
                  anchor="middle")]
    cy = 260
    parts.append(box(20, cy - 70, 150, 140, "Gmail", ["You open", "an email"], RED))
    parts.append(box(205, cy - 95, 200, 190, "Add-on", ["Apps Script", "sender · subject", "links · attachments",
                                                         "zip contents", "file hashes"], "#E37400"))
    parts.append(box(440, cy - 85, 175, 170, "Server", ["Cloud Run", "Google token", "+ allowlist",
                                                        "30 emails / min"], NAVY))
    top = 110
    for i, (name, sub, cap, color) in enumerate(checks):
        y = top + i * 62
        parts.append(f'<rect x="650" y="{y}" width="225" height="52" rx="10" fill="#FFFFFF" stroke="{LINE}" stroke-width="1.5"/>')
        parts.append(f'<rect x="650" y="{y}" width="7" height="52" rx="3" fill="{color}"/>')
        parts.append(text(670, y + 23, name, 16, INK, "700"))
        parts.append(text(670, y + 42, sub, 13, MUTED))
        parts.append(text(862, y + 23, cap, 12, color, "600", "end"))
    parts.append(box(910, cy - 70, 135, 140, "Score", ["group caps", "+ overrides", "= 0 to 100"], NAVY))
    parts.append(f'<rect x="1075" y="{cy - 70}" width="110" height="140" rx="12" fill="#FFFFFF" stroke="{LINE}" stroke-width="1.5"/>')
    parts.append(f'<rect x="1075" y="{cy - 70}" width="110" height="6" rx="3" fill="{GREEN}"/>')
    parts.append(text(1130, cy - 36, "Card", 18, GREEN, "700", "middle"))
    parts.append(gauge(1130, cy + 22, 36, 10, 60, bg=INK))
    parts.append(text(1130, cy + 52, "+ reasons", 13, MUTED, anchor="middle"))
    for x1, x2 in ((170, 205), (405, 440), (615, 650), (875, 910), (1045, 1075)):
        parts.append(arrow(x1, cy, x2 - 2, cy))
    # Outside services the checks ask live
    services = [("Google Safe Browsing", "known phishing links", 560),
                ("VirusTotal", "~70 antivirus engines", 763),
                ("RDAP", "domain registration date", 966)]
    parts.append(text(763, 566, "asked live, each with a time limit · VirusTotal and RDAP answers are kept for a day", 14, MUTED, anchor="middle"))
    for name, sub, x in services:
        parts.append(f'<rect x="{x - 95}" y="465" width="190" height="70" rx="12" fill="#EEF3FF" stroke="#B8C7F0" '
                     f'stroke-width="1.5" stroke-dasharray="6 4"/>')
        parts.append(text(x, 494, name, 16, NAVY, "700", "middle"))
        parts.append(text(x, 516, sub, 13, MUTED, anchor="middle"))
    for sx, tx in ((560, 690), (763, 762), (966, 835)):
        parts.append(arrow(sx, 465, tx, 422, dashed=True))
    return svg(1200, 600, "\n".join(parts))


# ── Tricks ────────────────────────────────────────────────────────────────────

def tricks():
    rows = [("Link text", "www.paypal.com", "Really goes to", "paypa1-secure.example", "lookalike  +25", ORANGE),
            ("Sender name", "PayPal Security", "Really sent from", "x123@gmail.com", "fake brand  +25", ORANGE),
            ("Sender domain", "аpple.com", "Cyrillic “а”, really", "xn--pple-43d.com", "lookalike  +30", ORANGE),
            ("Attachment", "invoice.pdf", "Real full name", "invoice.pdf          .exe", "Malicious", RED),
            ("Attachment", "invoice.zip", "Inside the zip", "invoice.pdf.html", "Malicious", RED)]
    parts = ['<rect width="1200" height="560" rx="18" fill="#F6F8FA"/>',
             text(600, 46, "What you see vs. what PhishLens sees", 24, NAVY, "700", "middle"),
             text(300, 96, "WHAT YOU SEE", 14, MUTED, "700", "middle", 'letter-spacing="2"'),
             text(820, 96, "WHAT PHISHLENS SEES", 14, MUTED, "700", "middle", 'letter-spacing="2"'),
             """<defs><marker id="arrow" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="8" markerHeight="8"
  orient="auto-start-reverse"><path d="M0,0 L10,5 L0,10 z" fill="#8A94A6"/></marker></defs>"""]
    for i, (lcap, left, rcap, right, tag, color) in enumerate(rows):
        y = 114 + i * 86
        parts.append(f'<rect x="60" y="{y}" width="480" height="70" rx="12" fill="#FFFFFF" stroke="{LINE}" stroke-width="1.5"/>')
        parts.append(text(84, y + 26, lcap, 13, MUTED, "600"))
        parts.append(text(84, y + 52, left, 20, "#1A7F37", "600", extra=MONO))
        parts.append(f'<line x1="556" y1="{y + 35}" x2="592" y2="{y + 35}" stroke="#8A94A6" stroke-width="2" '
                     f'marker-end="url(#arrow)"/>')
        parts.append(f'<rect x="608" y="{y}" width="532" height="70" rx="12" fill="#FFFFFF" stroke="{color}" '
                     f'stroke-width="1.5"/>')
        parts.append(f'<rect x="608" y="{y}" width="7" height="70" rx="3" fill="{color}"/>')
        parts.append(text(632, y + 26, rcap, 13, MUTED, "600"))
        parts.append(text(632, y + 52, right, 20, color, "600", extra=MONO + ' xml:space="preserve"'))
        w = 22 + 8.6 * len(tag)
        parts.append(pill(1122 - w, y + 18, w, tag, color, h=32, size=14))
    return svg(1200, 560, "\n".join(parts))


for name, make in (("hero", hero), ("pipeline", pipeline), ("tricks", tricks)):
    path = DOCS / f"{name}.svg"
    path.write_text(make(), encoding="utf-8")
    print(f"{path.name}: {path.stat().st_size // 1024} KB")
