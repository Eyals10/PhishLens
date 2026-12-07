"""PhishLens web server: the token check, the rate limit and the three addresses (/health, /gauge, /analyze)."""
import os
import pathlib
import threading
from collections import defaultdict, deque
from time import monotonic
from typing import Annotated

from fastapi import Depends, FastAPI, Header, HTTPException, Path, Response
from google.auth.transport import requests as google_requests
from google.oauth2 import id_token
from pydantic import BaseModel, Field

from gauge import gauge_gif
from scoring import score_email

# The add-on's OAuth client ID. Tokens issued for any other app are rejected.
TOKEN_AUDIENCE = os.environ.get("TOKEN_AUDIENCE", "")
# Only these Google accounts may use the server (comma-separated). Anyone else gets 403, even with a valid token.
ALLOWED_EMAILS = {e.strip().lower() for e in os.environ.get("ALLOWED_EMAILS", "").split(",") if e.strip()}

# The 21 possible gauge animations (0, 5 ... 100), drawn while the Docker image is built (see Dockerfile).
GAUGES = pathlib.Path(__file__).parent / "gauges"

app = FastAPI(title="PhishLens")
_google_request = google_requests.Request()  # used to fetch Google's public keys when checking a token


def verify_user(authorization: str | None = Header(default=None)) -> str:
    """Accept only a valid Google ID token issued to our add-on, for an allowed account. Returns the user's ID."""
    if not TOKEN_AUDIENCE or not ALLOWED_EMAILS:
        # Fail closed: an unconfigured server must not serve anyone.
        raise HTTPException(503, "Server not configured")
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(401, "Missing token")
    try:
        claims = id_token.verify_oauth2_token(authorization.removeprefix("Bearer "), _google_request,
                                              TOKEN_AUDIENCE)
    except ValueError:
        raise HTTPException(401, "Invalid token")
    # Unverified emails could be claimed by anyone, so they never count as a match.
    if not claims.get("email_verified") or claims.get("email", "").lower() not in ALLOWED_EMAILS:
        raise HTTPException(403, "This account may not use PhishLens")
    return claims["sub"]  # the Google account's permanent ID


# Even a valid user may send at most RATE_LIMIT emails per RATE_WINDOW seconds.
RATE_LIMIT = 30
RATE_WINDOW = 60
# shortcut: counts live in this server's memory, so with 2 instances a user gets up to 2x the limit
# and a restart resets them; move them to a shared store (e.g. Redis) if that ever matters.
_recent: dict[str, deque[float]] = defaultdict(deque)  # user -> times of their recent requests
_recent_lock = threading.Lock()  # FastAPI runs requests in parallel threads


def limit_rate(user: str = Depends(verify_user)) -> None:
    """Refuse a user who already sent RATE_LIMIT requests in the last RATE_WINDOW seconds."""
    now = monotonic()
    with _recent_lock:
        times = _recent[user]
        while times and now - times[0] >= RATE_WINDOW:  # forget requests older than the window
            times.popleft()
        if len(times) >= RATE_LIMIT:
            raise HTTPException(429, "Too many requests, try again in a minute")
        times.append(now)


class AnalyzeRequest(BaseModel):
    # Generous limits: they block abuse, while the add-on trims real emails to fit.
    sender: str = Field(default="", max_length=500)
    subject: str = Field(default="", max_length=500)
    auth_results: str = Field(default="", max_length=5000)
    reply_to: str = Field(default="", max_length=500)
    html_body: str = Field(default="", max_length=200_000)
    attachments: list[Annotated[str, Field(max_length=255)]] = Field(default=[], max_length=100)
    # Names of password-protected zip attachments (the files inside are listed in attachments as "x.zip/inner").
    locked_archives: list[Annotated[str, Field(max_length=255)]] = Field(default=[], max_length=100)
    # SHA-256 of each attachment, for VirusTotal. Only real hashes pass, so nothing else reaches its URL.
    attachment_hashes: list[Annotated[str, Field(pattern=r"^[0-9a-f]{64}$")]] = Field(default=[], max_length=100)


@app.get("/health")
def health():
    """Is the server up? Public, reveals nothing."""
    return {"status": "ok"}


@app.get("/gauge/{score}.gif")
def gauge(score: int = Path(ge=0, le=100)):
    """Public: Gmail fetches card images itself, without our token. The picture shows only a number."""
    ready = GAUGES / f"{score}.gif"
    gif = ready.read_bytes() if ready.exists() else gauge_gif(score)  # tests and local runs draw on the fly
    return Response(gif, media_type="image/gif",
                    headers={"Cache-Control": "public, max-age=86400"})  # Google's image proxy may keep it a day


@app.get("/logo.png")
def logo():
    """Public: Gmail fetches the add-on's icon without our token. The GitHub repo is private, so it lives here."""
    return Response((pathlib.Path(__file__).parent / "logo.png").read_bytes(), media_type="image/png",
                    headers={"Cache-Control": "public, max-age=86400"})


@app.post("/analyze", dependencies=[Depends(limit_rate)])
def analyze(req: AnalyzeRequest):
    """Score one email. Runs only after verify_user accepted the token and limit_rate let it through."""
    return score_email(req)
