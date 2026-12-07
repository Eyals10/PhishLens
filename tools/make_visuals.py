"""Draws the animated README pictures docs/hero.svg, docs/pipeline.svg and docs/tricks.svg.
Change the text here, then run from the repo root: backend/.venv/Scripts/python tools/make_visuals.py
The motion is CSS inside each SVG (GitHub shows SVGs as images, so scripts wouldn't run). Each element's
plain style is its still, finished look, which is what people who turn on "reduce motion" see."""
import math
from pathlib import Path
from xml.sax.saxutils import escape

ROOT = Path(__file__).resolve().parent.parent
DOCS = ROOT / "docs"
FONT = "font-family=\"'Segoe UI', 'Helvetica Neue', Arial, sans-serif\""
MONO = "font-family=\"Consolas, 'SFMono-Regular', Menlo, monospace\""
GREEN, ORANGE, RED = "#1E9E4A", "#E37400", "#D93025"
NAVY, INK, MUTED, LINE = "#14233F", "#1F2937", "#5B6475", "#D0D7DE"
VIOLET = "#6C5CE7"
STILL = "@media (prefers-reduced-motion: reduce) { * { animation: none !important; } }"


def svg(w, h, css, body):
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" {FONT}>\n'
            f"<style>\n{css}\n{STILL}\n</style>\n{body}\n</svg>\n")


def text(x, y, s, size=16, fill=INK, weight="normal", anchor="start", extra=""):
    return (f'<text x="{x}" y="{y}" font-size="{size}" fill="{fill}" font-weight="{weight}" '
            f'text-anchor="{anchor}" {extra}>{escape(s)}</text>')


def point(cx, cy, r, score):
    a = math.radians(180 - 1.8 * score)
    return cx + r * math.cos(a), cy - r * math.sin(a)


def arcs(cx, cy, r, width, extra=""):
    parts = []
    for start, end, color in ((0, 30, GREEN), (30, 70, ORANGE), (70, 100, RED)):
        (x1, y1), (x2, y2) = point(cx, cy, r, start + 0.8), point(cx, cy, r, end - 0.8)
        parts.append(f'<path d="M{x1:.1f},{y1:.1f} A{r},{r} 0 0 1 {x2:.1f},{y2:.1f}" fill="none" '
                     f'stroke="{color}" stroke-width="{width}" {extra}/>')
    return parts


def needle(cx, cy, r, width, color, cls):
    """A needle pointing at 0; CSS turns it 1.8 degrees per point around the gauge's center."""
    x, y = point(cx, cy, r * 0.78, 0)
    return (f'<line class="{cls}" x1="{cx}" y1="{cy}" x2="{x:.1f}" y2="{y:.1f}" stroke="{color}" '
            f'stroke-width="{max(3, width // 4)}" stroke-linecap="round"/>'
            f'<circle cx="{cx}" cy="{cy}" r="{max(5, width // 2.6):.0f}" fill="{color}"/>')


def pill(x, y, w, label, color, h=34, size=16, cls=""):
    return (f'<g class="{cls}"><rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{h / 2}" fill="{color}"/>'
            + text(x + w / 2, y + h / 2 + size * 0.35, label, size, "#FFFFFF", "600", "middle") + "</g>")


ARROW_DEF = """<marker id="arrow" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="8" markerHeight="8"
  orient="auto-start-reverse"><path d="M0,0 L10,5 L0,10 z" fill="#8A94A6"/></marker>"""


# ── Hero: a magnifying glass scans an email, finds the bad link, the needle scores it ──

SCAN_LINES = (74, 120, 144, 168)  # y of the lines the glass passes as fine: header and three text lines
LINK_Y, GLASS_LEFT, GLASS_RIGHT, GLASS_STOP = 206, 85, 255, 150


def email_card():
    """The email being scanned: sender, text lines, the bad link and the badge it earns."""
    out = ['<rect x="40" y="40" width="262" height="280" rx="14" fill="#FFFFFF" stroke="#3B6FD8" '
           'stroke-opacity="0.5" stroke-width="3"/>']
    for i, y in enumerate(SCAN_LINES):
        out.append(f'<rect class="ok ok{i}" x="50" y="{y - 13}" width="242" height="26" rx="6" fill="{GREEN}" '
                   f'fill-opacity="0.14"/>')
    out.append(f'<rect class="bad" x="50" y="{LINK_Y - 14}" width="242" height="28" rx="6" fill="{RED}" '
               f'fill-opacity="0.14" stroke="{RED}" stroke-width="1.5"/>')
    out.append('<circle cx="68" cy="74" r="14" fill="#9B51E0"/>')
    out.append(text(68, 79, "S", 14, "#FFFFFF", "700", "middle"))
    out.append(text(92, 70, "Support Team", 14, INK, "700"))
    out.append(text(92, 87, "Your account is locked", 12, MUTED))
    for y, w in zip(SCAN_LINES[1:], (200, 178, 150)):
        out.append(f'<rect x="60" y="{y - 4}" width="{w}" height="9" rx="4.5" fill="#E3E8F0"/>')
    out.append(f'<g class="shake">{text(60, LINK_Y + 5, "paypa1-secure.example", 15, "#1A73E8", "600", extra=MONO + " text-decoration=\"underline\"")}</g>')
    out.append(f'<rect x="60" y="{LINK_Y + 26}" width="120" height="9" rx="4.5" fill="#E3E8F0"/>')
    out.append(pill(60, 262, 150, "Malicious 85", RED, h=34, size=15, cls="badge"))
    return "\n".join(out)


def glass():
    """A magnifying glass drawn around 0,0; CSS moves it over the card."""
    return ('<g class="glass"><line x1="15" y1="15" x2="32" y2="32" stroke="#14233F" stroke-width="8" stroke-linecap="round"/>'
            '<circle r="21" fill="#DCE8FF" fill-opacity="0.35" stroke="#14233F" stroke-width="5"/>'
            '<path d="M-11,-8 A13,13 0 0 1 -2,-13" fill="none" stroke="#FFFFFF" stroke-width="3" stroke-linecap="round"/></g>')


def hero():
    turn = 1.8 * 85  # degrees for a score of 85
    loop = 8
    # The glass sweeps each line left to right (6% of the loop), then drops to the next (3%), then stops on the link.
    keys, t = [f"0% {{ transform: translate({GLASS_LEFT}px,{SCAN_LINES[0]}px); opacity: 0; }}"], 4
    for i, y in enumerate(SCAN_LINES):
        keys.append(f"{t}% {{ transform: translate({GLASS_LEFT}px,{y}px); opacity: 1; }}")
        keys.append(f"{t + 6}% {{ transform: translate({GLASS_RIGHT}px,{y}px); }}")
        t += 9
    keys.append(f"{t}% {{ transform: translate({GLASS_LEFT}px,{LINK_Y}px); }}")
    keys.append(f"{t + 6}%, 88% {{ transform: translate({GLASS_STOP}px,{LINK_Y}px); opacity: 1; }}")
    keys.append(f"95%, 100% {{ transform: translate({GLASS_STOP}px,{LINK_Y}px); opacity: 0; }}")
    found = t + 6  # % of the loop when the glass lands on the link
    css = [f"""
.glass {{ transform: translate({GLASS_STOP}px,{LINK_Y}px); animation: scan {loop}s ease-in-out infinite; }}
@keyframes scan {{ {' '.join(keys)} }}
.bad {{ animation: bad {loop}s ease-out infinite; }}
@keyframes bad {{ 0%, {found}% {{ opacity: 0; }} {found + 2}%, 88% {{ opacity: 1; }} 95%, 100% {{ opacity: 0; }} }}
.shake {{ animation: shake {loop}s linear infinite; }}
@keyframes shake {{ 0%, {found + 1}% {{ transform: translateX(0); }} {found + 2}% {{ transform: translateX(-4px); }}
  {found + 3}% {{ transform: translateX(4px); }} {found + 4}% {{ transform: translateX(-3px); }}
  {found + 5}% {{ transform: translateX(3px); }} {found + 6}%, 100% {{ transform: translateX(0); }} }}
.badge {{ transform-box: fill-box; transform-origin: center; animation: badge {loop}s ease-out infinite; }}
@keyframes badge {{ 0%, {found + 4}% {{ transform: scale(0); }} {found + 8}% {{ transform: scale(1.2); }}
  {found + 10}%, 88% {{ transform: scale(1); opacity: 1; }} 95%, 100% {{ transform: scale(1); opacity: 0; }} }}
.needle {{ transform-origin: 1010px 210px; transform: rotate({turn}deg); animation: score {loop}s ease-in-out infinite; }}
@keyframes score {{
  0%, {found + 2}% {{ transform: rotate(0deg); }}
  {found + 12}% {{ transform: rotate({turn + 14}deg); }}
  {found + 17}% {{ transform: rotate({turn - 6}deg); }}
  {found + 21}%, 88% {{ transform: rotate({turn}deg); }}
  100% {{ transform: rotate(0deg); }}
}}
.number {{ animation: number {loop}s ease-in-out infinite; }}
@keyframes number {{ 0%, {found + 15}% {{ opacity: 0; }} {found + 21}%, 88% {{ opacity: 1; }} 95%, 100% {{ opacity: 0; }} }}
.glow {{ opacity: 0.9; animation: glow {loop}s ease-in-out infinite; }}
@keyframes glow {{ 0%, {found + 15}% {{ opacity: 0; }} {found + 23}% {{ opacity: 1; }} 80% {{ opacity: 0.45; }} 88% {{ opacity: 1; }} 95%, 100% {{ opacity: 0; }} }}
.pop {{ transform-box: fill-box; transform-origin: center; animation: pop 0.6s cubic-bezier(.3,1.6,.6,1) both; }}"""]
    for i in range(len(SCAN_LINES)):
        on = 10 + i * 9  # % of the loop when the glass finishes line i
        css.append(f".ok{i} {{ animation: ok{i} {loop}s ease-out infinite; }}\n"
                   f"@keyframes ok{i} {{ 0%, {on}% {{ opacity: 0; }} {on + 2}%, 88% {{ opacity: 1; }} 95%, 100% {{ opacity: 0; }} }}")
    css.append(".p2 { animation-delay: 0.25s; } .p3 { animation-delay: 0.5s; }\n"
               "@keyframes pop { from { opacity: 0; transform: scale(0.5); } to { opacity: 1; transform: scale(1); } }")
    css = "\n".join(css)
    red_x1, red_y1 = point(1010, 210, 108, 70.8)
    red_x2, red_y2 = point(1010, 210, 108, 99.2)
    body = f"""<defs>
  <linearGradient id="bg" x1="0" y1="0" x2="1" y2="1">
    <stop offset="0" stop-color="#0E1A33"/><stop offset="1" stop-color="#1D3461"/>
  </linearGradient>
  <radialGradient id="halo" cx="0.5" cy="0.5" r="0.5">
    <stop offset="0" stop-color="#3B6FD8" stop-opacity="0.35"/><stop offset="1" stop-color="#3B6FD8" stop-opacity="0"/>
  </radialGradient>
  <filter id="blur" x="-50%" y="-50%" width="200%" height="200%"><feGaussianBlur stdDeviation="9"/></filter>
</defs>
<rect width="1200" height="360" rx="18" fill="url(#bg)"/>
<circle cx="170" cy="180" r="190" fill="url(#halo)"/>
<circle cx="1010" cy="200" r="200" fill="url(#halo)"/>
{email_card()}
{glass()}
{text(330, 158, "PhishLens", 82, "#FFFFFF", "700")}
{text(334, 208, "See what every email is really hiding.", 28, "#C9D6F0")}
{text(334, 246, "Gmail add-on · explainable risk score · English + Hebrew", 18, "#8FA3C7")}
{pill(334, 278, 118, "Safe 0–29", GREEN, cls="pop")}
{pill(462, 278, 176, "Suspicious 30–69", ORANGE, cls="pop p2")}
{pill(648, 278, 176, "Malicious 70–100", RED, cls="pop p3")}
<path class="glow" d="M{red_x1:.1f},{red_y1:.1f} A108,108 0 0 1 {red_x2:.1f},{red_y2:.1f}" fill="none"
  stroke="#FF5A47" stroke-width="34" filter="url(#blur)"/>
{chr(10).join(arcs(1010, 210, 108, 26))}
{needle(1010, 210, 108, 26, "#E8EEF9", "needle")}
<g class="number">{text(1010, 268, "85", 40, "#FF7A6B", "700", "middle")}</g>
{text(902, 236, "0", 14, "#8FA3C7", anchor="middle")}
{text(1118, 236, "100", 14, "#8FA3C7", anchor="middle")}"""
    return svg(1200, 360, css, body)


# ── Pipeline: an email travels through, the checks light up ───────────────────

def box(x, y, w, h, title, lines, accent=NAVY):
    out = [f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="12" fill="#FFFFFF" stroke="{LINE}" stroke-width="1.5"/>',
           f'<rect x="{x}" y="{y}" width="{w}" height="6" rx="3" fill="{accent}"/>',
           text(x + w / 2, y + 34, title, 18, accent, "700", "middle")]
    for i, line in enumerate(lines):
        out.append(text(x + w / 2, y + 60 + i * 21, line, 14, MUTED, anchor="middle"))
    return "\n".join(out)


def arrow(x1, y1, x2, y2, cls=""):
    return (f'<line class="{cls}" x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" stroke="#8A94A6" stroke-width="2" '
            f'marker-end="url(#arrow)"/>')


def pipeline():
    checks = [("Authentication", "SPF · DKIM · DMARC", "cap 35", "#5B6CFF"),
              ("Identity", "brand fakes · new domain", "cap 50", "#9B51E0"),
              ("Links", "where they really go", "cap 45", "#1A73E8"),
              ("Attachments", "names · zips · malware", "cap 50", "#00897B"),
              ("Wording", "pressure · EN + HE", "cap 25", "#C2185B")]
    cy, loop = 260, 8
    arrows = ((170, 205), (405, 440), (615, 650), (875, 910), (1045, 1075))
    stops = [(x1 + x2) / 2 for x1, x2 in arrows]
    # The dot waits on each arrow, never on a box: (% it arrives, % it leaves). It waits longest before the checks.
    times = ((3, 10), (18, 26), (32, 56), (62, 70), (76, 84))
    keys = [f"0% {{ transform: translateX(0); opacity: 0; }}"]
    for (arrive, leave), x in zip(times, stops):
        keys.append(f"{arrive}%, {leave}% {{ transform: translateX({x - stops[0]}px); opacity: 1; }}")
    keys.append(f"92%, 100% {{ transform: translateX({stops[-1] - stops[0]}px); opacity: 0; }}")
    css = [f"""
.email {{ opacity: 0; animation: travel {loop}s ease-in-out infinite; }}
.t1 {{ animation-delay: 0.06s; }} .t2 {{ animation-delay: 0.12s; }} .t3 {{ animation-delay: 0.18s; }}
@keyframes travel {{ {' '.join(keys)} }}
.ants {{ stroke-dasharray: 6 5; animation: ants 0.9s linear infinite; }}
@keyframes ants {{ to {{ stroke-dashoffset: -22; }} }}
.svc {{ opacity: 0; stroke-dasharray: 6 5; animation: ants 0.9s linear infinite, svc {loop}s ease-in-out infinite; }}
@keyframes svc {{ 0%, 32% {{ opacity: 0; }} 36%, 54% {{ opacity: 1; }} 60%, 100% {{ opacity: 0; }} }}
.cardneedle {{ transform-origin: 1130px {cy + 22}px; transform: rotate(108deg); animation: card {loop}s ease-in-out infinite; }}
@keyframes card {{ 0%, 76% {{ transform: rotate(0deg); }} 81% {{ transform: rotate(124deg); }} 85%, 100% {{ transform: rotate(108deg); }} }}
.lit {{ opacity: 0; }}
.pulse {{ opacity: 0; }}"""]
    for i, ((arrive, leave), (x1, x2)) in enumerate(zip(times, arrows)):
        n = x2 - 2 - x1  # the arrow's length: the violet line draws itself in as the dot lands, then fades out after it
        css.append(f".pulse{i} {{ stroke-dasharray: {n} {n}; animation: pulse{i} {loop}s ease-out infinite; }}\n"
                   f"@keyframes pulse{i} {{ 0%, {max(arrive - 3, 0)}% {{ opacity: 0; stroke-dashoffset: {n}; }} "
                   f"{max(arrive - 2.9, 0.1)}% {{ opacity: 1; stroke-dashoffset: {n}; }} "
                   f"{arrive}%, {leave}% {{ opacity: 1; stroke-dashoffset: 0; }} "
                   f"{leave + 10}%, 100% {{ opacity: 0; stroke-dashoffset: 0; }} }}")
    for i in range(len(checks)):
        on = 34 + i * 4  # % of the loop when box i lights up, while the dot waits on the arrow before the checks
        css.append(f".lit{i} {{ animation: lit{i} {loop}s ease-out infinite; }}\n"
                   f"@keyframes lit{i} {{ 0%, {on - 1}% {{ opacity: 0; }} {on + 1}% {{ opacity: 1; }} "
                   f"66% {{ opacity: 1; }} 74%, 100% {{ opacity: 0; }} }}")
    parts = [f"<defs>{ARROW_DEF}", f"""<radialGradient id="spark" cx="0.5" cy="0.5" r="0.5">
  <stop offset="0" stop-color="#FFFFFF"/><stop offset="0.35" stop-color="#8B7BFF"/><stop offset="1" stop-color="{VIOLET}" stop-opacity="0"/>
</radialGradient>
<filter id="soft" x="-50%" y="-200%" width="200%" height="500%"><feGaussianBlur stdDeviation="3"/></filter></defs>""",
             '<rect width="1200" height="600" rx="18" fill="#F6F8FA"/>',
             text(600, 44, "How PhishLens scores an email", 24, NAVY, "700", "middle"),
             text(600, 70, "Everything happens while the email is open, and nothing is stored.", 15, MUTED,
                  anchor="middle")]
    parts.append(box(20, cy - 70, 150, 140, "Gmail", ["You open", "an email"], RED))
    parts.append(box(205, cy - 95, 200, 190, "Add-on", ["Apps Script", "sender · subject", "links · attachments",
                                                         "zip contents", "file hashes"], ORANGE))
    parts.append(box(440, cy - 85, 175, 170, "Server", ["Cloud Run", "Google token", "+ allowlist",
                                                        "30 emails / min"], NAVY))
    for i, (name, sub, cap, color) in enumerate(checks):
        y = 110 + i * 62
        parts.append(f'<rect x="650" y="{y}" width="225" height="52" rx="10" fill="#FFFFFF" stroke="{LINE}" stroke-width="1.5"/>')
        parts.append(f'<rect class="lit lit{i}" x="650" y="{y}" width="225" height="52" rx="10" fill="{color}" '
                     f'fill-opacity="0.12" stroke="{color}" stroke-width="2.5"/>')
        parts.append(f'<rect x="650" y="{y}" width="7" height="52" rx="3" fill="{color}"/>')
        parts.append(text(670, y + 23, name, 16, INK, "700"))
        parts.append(text(670, y + 42, sub, 13, MUTED))
        parts.append(text(862, y + 23, cap, 12, color, "600", "end"))
    parts.append(box(910, cy - 70, 135, 140, "Score", ["group caps", "+ overrides", "= 0 to 100"], NAVY))
    parts.append(f'<rect x="1075" y="{cy - 70}" width="110" height="140" rx="12" fill="#FFFFFF" stroke="{LINE}" stroke-width="1.5"/>')
    parts.append(f'<rect x="1075" y="{cy - 70}" width="110" height="6" rx="3" fill="{GREEN}"/>')
    parts.append(text(1130, cy - 36, "Card", 18, GREEN, "700", "middle"))
    parts += arcs(1130, cy + 22, 36, 10)
    parts.append(needle(1130, cy + 22, 36, 10, INK, "cardneedle"))
    parts.append(text(1130, cy + 52, "+ reasons", 13, MUTED, anchor="middle"))
    for i, (x1, x2) in enumerate(arrows):
        parts.append(arrow(x1, cy, x2 - 2, cy))
        parts.append(f'<g class="pulse pulse{i}" stroke="{VIOLET}" stroke-linecap="round">'
                     f'<line x1="{x1}" y1="{cy}" x2="{x2 - 2}" y2="{cy}" stroke-width="9" stroke-opacity="0.55" filter="url(#soft)"/>'
                     f'<line x1="{x1}" y1="{cy}" x2="{x2 - 2}" y2="{cy}" stroke-width="3.5"/></g>')
    services = [("Google Safe Browsing", "known phishing links", 560),
                ("VirusTotal", "~70 antivirus engines", 763),
                ("RDAP", "domain registration date", 966)]
    for name, sub, x in services:
        parts.append(f'<rect x="{x - 95}" y="465" width="190" height="70" rx="12" fill="#EEF3FF" stroke="#B8C7F0" '
                     f'stroke-width="1.5" stroke-dasharray="6 4"/>')
        parts.append(text(x, 494, name, 16, NAVY, "700", "middle"))
        parts.append(text(x, 516, sub, 13, MUTED, anchor="middle"))
    for sx, tx in ((560, 690), (763, 762), (966, 835)):
        parts.append(arrow(sx, 465, tx, 422, cls="ants"))
        parts.append(f'<line class="svc" x1="{sx}" y1="465" x2="{tx}" y2="422" stroke="{VIOLET}" stroke-width="3"/>')
    parts.append(text(763, 566, "asked live, each with a time limit · VirusTotal and RDAP answers are kept for a day",
                      14, MUTED, anchor="middle"))
    x0 = stops[0]
    for k, (r, alpha) in ((3, (3, 0.25)), (2, (4, 0.4)), (1, (5, 0.6))):  # the fading tail, a moment behind the dot
        parts.append(f'<g opacity="{alpha}"><circle class="email t{k}" cx="{x0}" cy="{cy}" r="{r}" fill="{VIOLET}"/></g>')
    parts.append(f'<g class="email"><circle cx="{x0}" cy="{cy}" r="22" fill="url(#spark)"/>'
                 f'<circle cx="{x0}" cy="{cy}" r="6" fill="#FFFFFF" stroke="{VIOLET}" stroke-width="2.5"/></g>')
    return svg(1200, 600, "\n".join(css), "\n".join(parts))


# ── Tricks: each disguise is uncovered, one row after another ──────────────────

def tricks():
    rows = [("Link text", "www.paypal.com", "Really goes to", "paypa1-secure.example", "lookalike  +25", ORANGE),
            ("Sender name", "PayPal Security", "Really sent from", "x123@gmail.com", "fake brand  +25", ORANGE),
            ("Sender domain", "аpple.com", "Cyrillic “а”, really", "xn--pple-43d.com", "lookalike  +30", ORANGE),
            ("Attachment", "invoice.pdf", "Real full name", "invoice.pdf          .exe", "Malicious", RED),
            ("Attachment", "invoice.zip", "Inside the zip", "invoice.pdf.html", "Malicious", RED)]
    loop = 12
    css = []
    for i in range(len(rows)):
        start = 4 + i * 14  # % of the loop when row i is uncovered; all rows fade out together at the end
        css.append(f".row{i} {{ animation: row{i} {loop}s ease-out infinite; }}\n"
                   f"@keyframes row{i} {{ 0%, {start}% {{ opacity: 0; transform: translateX(-24px); }} "
                   f"{start + 5}%, 88% {{ opacity: 1; transform: translateX(0); }} 96%, 100% {{ opacity: 0; }} }}\n"
                   f".tag{i} {{ transform-box: fill-box; transform-origin: center; animation: tag{i} {loop}s ease-out infinite; }}\n"
                   f"@keyframes tag{i} {{ 0%, {start + 4}% {{ transform: scale(0); }} {start + 7}% {{ transform: scale(1.25); }} "
                   f"{start + 9}%, 100% {{ transform: scale(1); }} }}\n"
                   f".peek{i} {{ animation: peek{i} {loop}s ease-out infinite; }}\n"
                   f"@keyframes peek{i} {{ 0%, {start - 3}% {{ stroke: {LINE}; }} {start}% {{ stroke: #1A73E8; }} "
                   f"{start + 6}%, 100% {{ stroke: {LINE}; }} }}")
    parts = ['<rect width="1200" height="560" rx="18" fill="#F6F8FA"/>',
             text(600, 46, "What you see vs. what PhishLens sees", 24, NAVY, "700", "middle"),
             text(300, 96, "WHAT YOU SEE", 14, MUTED, "700", "middle", 'letter-spacing="2"'),
             text(820, 96, "WHAT PHISHLENS SEES", 14, MUTED, "700", "middle", 'letter-spacing="2"'),
             f"<defs>{ARROW_DEF}</defs>"]
    for i, (lcap, left, rcap, right, tag, color) in enumerate(rows):
        y = 114 + i * 86
        parts.append(f'<rect class="peek{i}" x="60" y="{y}" width="480" height="70" rx="12" fill="#FFFFFF" '
                     f'stroke="{LINE}" stroke-width="2"/>')
        parts.append(text(84, y + 26, lcap, 13, MUTED, "600"))
        parts.append(text(84, y + 52, left, 20, "#1A7F37", "600", extra=MONO))
        parts.append(f'<g class="row{i}">')
        parts.append(f'<line x1="556" y1="{y + 35}" x2="592" y2="{y + 35}" stroke="#8A94A6" stroke-width="2" '
                     f'marker-end="url(#arrow)"/>')
        parts.append(f'<rect x="608" y="{y}" width="532" height="70" rx="12" fill="#FFFFFF" stroke="{color}" '
                     f'stroke-width="1.5"/>')
        parts.append(f'<rect x="608" y="{y}" width="7" height="70" rx="3" fill="{color}"/>')
        parts.append(text(632, y + 26, rcap, 13, MUTED, "600"))
        parts.append(text(632, y + 52, right, 20, color, "600", extra=MONO + ' xml:space="preserve"'))
        w = 22 + 8.6 * len(tag)
        parts.append(pill(1122 - w, y + 18, w, tag, color, h=32, size=14, cls=f"tag{i}"))
        parts.append("</g>")
    return svg(1200, 560, "\n".join(css), "\n".join(parts))


if __name__ == "__main__":
    for name, make in (("hero", hero), ("pipeline", pipeline), ("tricks", tricks)):
        path = DOCS / f"{name}.svg"
        path.write_text(make(), encoding="utf-8")
        print(f"{path.name}: {path.stat().st_size // 1024} KB")
