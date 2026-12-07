<p align="center">
  <img src="docs/hero.svg" width="100%" alt="PhishLens: see what every email is really hiding. A Gmail add-on that gives every email an explainable risk score: Safe 0–29, Suspicious 30–69, Malicious 70–100.">
</p>

<p align="center">
  <a href="https://github.com/Eyals10/PhishLens/actions/workflows/tests.yml"><img src="https://github.com/Eyals10/PhishLens/actions/workflows/tests.yml/badge.svg" alt="Tests"></a>
  <a href="LICENSE"><img src="https://img.shields.io/badge/license-MIT-blue.svg" alt="MIT license"></a>
</p>

A Gmail add-on that checks every email you open and tells you, in plain words, whether it looks
**Safe**, **Suspicious** or **Malicious**: a risk score from 0 to 100 and the exact reasons behind it.

| Safe | Suspicious | Malicious |
|:---:|:---:|:---:|
| <img src="docs/screenshots/safe.png" width="250" alt="Safe card: score 0, no warning signs found"> | <img src="docs/screenshots/suspicious.png" width="250" alt="Suspicious card: score 50, fake Microsoft sender and lookalike link"> | <img src="docs/screenshots/malicious.png" width="250" alt="Malicious card: score 85, fake PayPal sender and mismatched links"> |
| A real email:<br>no warning signs | Fake "Microsoft" sender<br>with an `rnicrosoft` link | Fake "PayPal" email<br>with disguised links |

<br>

## Contents

- [Strong points](#strong-points)
- [How it works](#how-it-works)
- [What it checks](#what-it-checks)
  - [1. Authentication](#1-authentication-is-the-sender-who-it-claims-to-be-cap-35)
  - [2. Identity](#2-identity-is-the-sender-pretending-to-be-a-brand-cap-50)
  - [3. Links](#3-links-where-do-they-really-go-cap-45)
  - [4. Attachments](#4-attachments-is-a-file-hiding-what-it-is-cap-50)
  - [5. Wording](#5-wording-is-the-email-rushing-you-cap-25)
- [Security & privacy](#security--privacy)
- [Limitations](#limitations)
- [Run it yourself](#run-it-yourself)
  - [Requirements](#requirements)
  - [1. Run the tests](#1-run-the-tests)
  - [2. Deploy the backend](#2-deploy-the-backend)
  - [3. Set up the add-on](#3-set-up-the-add-on)
  - [4. Connect the two](#4-connect-the-two)
  - [5. Send yourself the demo emails](#5-send-yourself-the-demo-emails)
- [Project structure](#project-structure)
- [Future work](#future-work)
- [License](#license)

<br>
<br>

## Strong points

- **Explains every score:** plain-language reasons, no black box.
- **Catches hidden tricks:** look-alike letters, fake link text, disguised file names.
- **Knows known threats:** every link is checked against Google Safe Browsing's live list of phishing sites,
  and attachments and sites against VirusTotal's antivirus engines.
- **Spots brand-new sites:** a sender domain or linked site registered in the last 30 days is flagged.
- **Reads the wording:** pressure, threats and requests for passwords or money, in English and Hebrew.
- **Secure by design:** only allowed accounts can call the server, each user is rate-limited, and no email content is stored.
- **Tested against bypasses:** 144 automated tests, a check of the add-on's zip reader, plus real phishing-style emails in Gmail.
- **Easy to read:** animated risk gauge, icons and clear advice.
- **Fast:** gauges are drawn in advance, every outside lookup has a time limit, and VirusTotal and
  domain-age answers are kept for a day.

<br>
<br>

## How it works

<p align="center">
  <img src="docs/pipeline.svg" width="100%" alt="Gmail, then the add-on collects the email, then the server checks the Google token and allowlist, runs five checks (authentication, identity, links, attachments, wording) helped by Google Safe Browsing, VirusTotal and RDAP, scores it 0 to 100 and returns a card with a gauge and reasons.">
</p>

The add-on (Apps Script, `addon/Code.js`) sends the email's parts over HTTPS with a Google ID token.
The server (Python + FastAPI on Cloud Run, `backend/`) answers with the score, the verdict and the reasons.

The core idea is a **signal**: one small, explainable finding.

```
Signal(group="links", points=25, reason="A link says paypal.com but really goes to paypa1-secure.example.")
```

Each check returns zero or more signals. Scoring turns them into one verdict:

```
 signals  →  add points per group  →  cap each group  →  total (max 100)  →  verdict

 A disguised attachment, a link on Google's phishing list, or a file or site 3+ antivirus
 engines flag skips the sum and forces 100.
```

| Score | Verdict |
|:---:|---|
| 0–29 | 🟢 Safe |
| 30–69 | 🟠 Suspicious |
| 70–100 | 🔴 Malicious |

Group caps stop one noisy area from deciding everything alone: ten bad links can't outweigh
everything else, and a clean sender can't hide a dangerous attachment.

<br>
<br>

## What it checks

<p align="center">
  <img src="docs/tricks.svg" width="100%" alt="What you see versus what PhishLens sees: link text www.paypal.com really goes to paypa1-secure.example; sender PayPal Security is really x123@gmail.com; apple.com with a Cyrillic a is really xn--pple-43d.com; attachment invoice.pdf is really invoice.pdf followed by spaces and .exe; invoice.zip contains invoice.pdf.html.">
</p>

### 1. Authentication: is the sender who it claims to be? (cap 35)

Read from the `Authentication-Results` header that **Gmail itself** adds. A sender can't plant a fake
one: Gmail strips forged copies (we tested this by sending through Gmail).

| Check | Points |
|---|:---:|
| SPF fail: the sending server isn't allowed to send for this domain | +15 |
| SPF soft fail | +5 |
| DKIM broken or missing: no valid digital signature | +10 |
| DMARC fail: the domain owner says this email isn't theirs | +20 |

<br>

### 2. Identity: is the sender pretending to be a brand? (cap 50)

Compared against 50 of the most impersonated brands, including major Israeli banks.

| Check | Example | Points |
|---|---|:---:|
| Lookalike domain | `paypa1.com`, `micros0ft-support.com`, `rnicrosoft.com`, `аpple.com` (Cyrillic), `amazom.com` | +30 |
| Brand name on a non-brand address | `"PayPal Security" <x123@gmail.com>` | +25 |
| Replies go to a different domain | From `ceo@company.com`, Reply-To `ceo.company@outlook.com` | +15 |
| Sender's domain registered under 30 days ago | asked live from RDAP, the modern WHOIS | +25 |

Lookalikes are found by undoing disguises (digits, Cyrillic letters, `rn`→`m`, `vv`→`w`, punycode),
then allowing at most one typo, so real words like `telegraph.co.uk` aren't mistaken for Telegram.

<br>

### 3. Links: where do they really go? (cap 45)

| Check | Example | Points |
|---|---|:---:|
| On Google's list of known phishing or malware sites | checked live with Google Safe Browsing | +45, **forces Malicious** |
| Site flagged by 3+ antivirus engines | checked live on VirusTotal | +45, **forces Malicious** |
| Site flagged by 1–2 antivirus engines | often a false alarm, so not Malicious, but never "Looks safe" | +30 |
| Link text shows a different site | text `www.chase.com`, link `secure-login.ru` | +25 |
| Link to a lookalike domain | `https://paypa1-secure.com/login` | +25 |
| Links to over 50 different sites | padding to hide a bad link | +25 |
| Site registered under 30 days ago | asked live from RDAP; flagged sites first, up to 10 per email | +25 |
| Bare IP address | `http://185.23.11.4`, also `http://3105225988` | +20 |
| Punycode (foreign look-alike letters) | `xn--pple-43d.com` | +15 |
| URL shortener | `bit.ly`, `tinyurl.com` | +5 |

Links are read with a real HTML parser, including links without a closing tag and addresses typed
as plain text (also `www.` ones). Each link is read the way a browser reads it, so tricks like a second
`href` or `https:\\evil.com` can't make us check a different site than the one that opens. Newsletter click-trackers (SendGrid, Mailchimp, …) are recognized so they don't raise false alarms.

**Why Safe Browsing again, if Gmail already uses it?** Gmail checks links when an email **arrives**.
Phishing sites are often added to Google's list hours later, so PhishLens checks again when you
**open** the email. Every link is checked: up to 500 per request (one request for almost any email),
within a 5-second total limit.

**VirusTotal and its free limit.** VirusTotal is asked about websites, not single links, so 20 links to
one site cost one lookup. The free key allows 4 lookups a minute and 500 a day, so sites the other checks
flagged are asked about first, answers are remembered for a day, and once VirusTotal says the limit is
reached the rest are skipped (the other checks still score the email). Attachments get the lookups first.

<br>

### 4. Attachments: is a file hiding what it is? (cap 50)

| Check | Example | Points |
|---|---|:---:|
| File known as malware by 3+ antivirus engines | its SHA-256 hash looked up on VirusTotal | +50, **forces Malicious** |
| File flagged by 1–2 antivirus engines | at least Suspicious | +30 |
| Disguised file type | `invoice.pdf.exe`, `invoice.pdf      .exe`, hidden text-flipping character | +35, **forces Malicious** |
| File that can run code | `.exe .js .vbs .iso .lnk .html` | +30 |
| Office file with macros | `.docm .xlsm .pptm` | +20 |
| Password-protected zip | its contents can't be scanned; real senders do this too, so alone it stays Safe | +20 |

**Files inside zips are checked too.** `invoice.zip` holding `invoice.pdf.exe` is caught as a disguised
file. The add-on reads only the zip's table of contents (its file list) and unpacks nothing, so a "zip bomb"
can't fill memory, and the names are readable even in a password-protected zip. Up to 50 names per zip;
zips inside zips, `.rar` and `.7z` aren't opened.

The add-on computes the hash of the first 4 attachments inside Gmail and sends only the hash.
A file VirusTotal has never seen adds nothing: unknown isn't bad.

<br>

### 5. Wording: is the email rushing you? (cap 25)

The subject and the visible text are searched for phrases phishing uses, in English and Hebrew.

| Check | Example | Points |
|---|---|:---:|
| Asks for login or payment details | "verify your account", "update your payment", "אמתו את פרטיכם" | +15 |
| Money bait | "gift card", "claim your prize", "wire transfer", "כרטיס מתנה" | +15 |
| Pressure or threat | "within 24 hours", "account will be suspended", "החשבון שלך ייחסם" | +10 |

The cap is 25, under the Suspicious line: real banks also write "unusual activity", so wording alone
never flags an email, it only adds weight to other signs. Invisible characters hidden inside a word
("ver" + invisible space + "ify") are removed first, so they can't slip a phrase past the list.

<br>

The card lists the **top 3 reasons**. "All findings" (folded) shows every signal with its points.

<br>
<br>

## Security & privacy

- **Only this add-on can use the server.** Every `/analyze` request must carry a Google ID token issued to
  this add-on. If the server isn't configured, it refuses everything instead of failing open.
- **Rate limit per user.** Even with a valid token, each user can have at most 30 emails checked per minute;
  more get "try again in a minute", so one account can't flood the server for everyone. For this the server
  keeps, in memory only, each user's Google account ID and the times of their last minute of requests.
- **No email content is stored.** Email data is sent over HTTPS, scored in memory and never logged or saved.
- **Links sent to Google without private parts.** Safe Browsing gets each link without what follows
  `?` or `#` (password-reset tokens, tracking IDs). Its API key lives in Secret Manager, never in code or logs.
  If Google is slow or down, only that one check is skipped.
- **VirusTotal gets hashes and site names only.** Attachments are never uploaded (VirusTotal shares
  uploaded files with its paying customers), and for links only the site name is sent, never the full
  address. Its key lives in Secret Manager too.
- **RDAP gets domain names only** (`evil-shop.com`), never a link or anything from the email's text.
- **Attacker text can't change the card.** Domains and file names quoted in reasons are escaped before display.
- **Failure is never "Safe".** If scoring fails, the card says the email couldn't be checked.
- **Size limits** on every field stop oversized requests. The only public URLs are `/health`,
  the add-on's logo and the gauge image, which shows a number from 0 to 100 and nothing about the email.

<br>
<br>

## Limitations

Rule-based checks are fast and explainable, but they have honest limits:

- **Phishing on old or shared domains.** The age check catches sites registered in the last 30 days,
  but not a hacked old website, or a page on a shared host (`sites.google.com`, `*.web.app`), whose
  domain is years old. Some country endings (such as `.de`) don't answer RDAP, so their age is unknown.
- **A hand-made list of 50 brands.** No list can name every brand, so a fake email from your own
  employer or a small local business isn't recognized.
- **Everyday-word brands.** `zoom-photography.com` or `apple-orchard-farm.com` can be flagged as
  imitating Zoom or Apple (Suspicious).
- **New malware files.** Attachments are judged by name and by VirusTotal's verdict on files it has
  already seen. A brand-new malicious PDF passes, and so does a program hidden in a `.rar`, `.7z` or a zip inside a zip.
- **Only 4 VirusTotal lookups a minute** (free key). An email linking to many sites gets only some of
  them checked there; Safe Browsing still checks every link.
- **Wording is matched by phrase lists.** A reworded threat ("we'll shut your account tomorrow") is missed.
- **Some link-tracking and security services** (e.g. Outlook Safe Links, Proofpoint) aren't
  recognized yet, which can cause a small "link goes elsewhere" false alarm.
- **Point values are informed judgment,** not trained on data.
- **The rate limit is per server.** Each server keeps its own counts, so with 2 servers a user can get
  up to 60 a minute, and a restart resets the counts. Floods with fake tokens have no user to count:
  they're rejected, but still cost the server time.

<br>
<br>

## Run it yourself

### Requirements

| What | Why |
|---|---|
| Google account with Gmail | to install and use the add-on |
| Google Cloud project with billing enabled | Cloud Run hosts the backend (the free tier covers a demo) |
| [Google Cloud CLI](https://cloud.google.com/sdk/docs/install) (`gcloud`) | deploys the backend |
| [Node.js](https://nodejs.org) + [clasp](https://github.com/google/clasp) | uploads the add-on code to Apps Script |
| Python 3.12 | runs the backend and tests locally |
| Google Safe Browsing API key (optional) | the known-phishing link check; free for non-commercial use (commercial: [Web Risk](https://cloud.google.com/web-risk)) |
| VirusTotal API key (optional) | the antivirus checks on attachments and sites; free public key, non-commercial use only |

Python packages (`backend/requirements.txt`):

| Package | Used for |
|---|---|
| `fastapi` + `uvicorn` | the web server and its endpoints |
| `google-auth` + `requests` | verifying the add-on's Google ID token, calling Safe Browsing |
| `pillow` | drawing the animated gauge |
| `pytest` + `httpx2` (dev only) | the test suite |

<br>

### 1. Run the tests

```bash
git clone https://github.com/Eyals10/PhishLens.git
cd PhishLens/backend
python -m venv .venv
.venv\Scripts\activate            # macOS / Linux: source .venv/bin/activate
pip install -r requirements-dev.txt
pytest
```

<br>

### 2. Deploy the backend

```bash
gcloud auth login
gcloud config set project YOUR_PROJECT_ID
gcloud services enable run.googleapis.com cloudbuild.googleapis.com artifactregistry.googleapis.com
```

**Safe Browsing key (optional):**
1. Enable it: `gcloud services enable safebrowsing.googleapis.com secretmanager.googleapis.com`
2. In the console, **APIs & Services → Credentials → Create credentials → API key**, and restrict it to
   the **Safe Browsing API**.
3. In **Security → Secret Manager**, create a secret named `safe-browsing-key` with the key as its value.
4. Let Cloud Run read it (`PROJECT_NUMBER` is shown on the console's home page):
   ```bash
   gcloud secrets add-iam-policy-binding safe-browsing-key --member="serviceAccount:PROJECT_NUMBER-compute@developer.gserviceaccount.com" --role="roles/secretmanager.secretAccessor"
   ```

**VirusTotal key (optional):**
1. Sign up at [virustotal.com](https://www.virustotal.com) and copy the key from your profile → **API Key**.
2. In **Security → Secret Manager**, create a secret named `virustotal-key` with the key as its value.
3. Let Cloud Run read it, the same way:
   ```bash
   gcloud secrets add-iam-policy-binding virustotal-key --member="serviceAccount:PROJECT_NUMBER-compute@developer.gserviceaccount.com" --role="roles/secretmanager.secretAccessor"
   ```

**Deploy:**
```bash
gcloud run deploy email-scorer-api --source . --region us-central1 --allow-unauthenticated --max-instances 2 --min-instances 1 --set-secrets SAFE_BROWSING_KEY=safe-browsing-key:latest,VIRUSTOTAL_KEY=virustotal-key:latest
```

- Note the service URL it prints. `--allow-unauthenticated` lets Gmail reach the server; the app
  checks every request's token itself.
- No Safe Browsing or VirusTotal key? Leave its part out of `--set-secrets`; that check is then skipped.
- `--min-instances 1` keeps one server awake (no slow first load) for a few dollars a month.
  Use `0` to stay in the free tier.
- The build draws the 21 possible gauge animations (scores 0, 5 ... 100) in advance, so it takes a little longer.

<br>

### 3. Set up the add-on

```bash
npm install -g @google/clasp
clasp login
cd ../addon
```

1. Turn on **Google Apps Script API** at https://script.google.com/home/usersettings (once per account;
   clasp fails without it).
2. Put your service URL in `BACKEND_URL` (`Code.js`) and in `urlFetchWhitelist` (`appsscript.json`).
3. Replace `addon/.clasp.json` with your own project: delete it, run
   `clasp create --type standalone --title "PhishLens"`, then `git checkout appsscript.json`
   (clasp create overwrites the manifest).
4. `clasp push`

<br>

### 4. Connect the two

1. `clasp open-script`, select `logTokenAudience` and click **Run**. It prints the add-on's token audience.
2. Give it to the backend, with the Gmail address allowed to use it:
   ```bash
   gcloud run services update email-scorer-api --region us-central1 --update-env-vars "TOKEN_AUDIENCE=PRINTED_VALUE,ALLOWED_EMAILS=you@gmail.com"
   ```
   Keep the quotes: without them PowerShell drops the `@` and every email gets 403.
   For several addresses, separate them with commas and tell gcloud to split its own list on `;` instead:
   `--update-env-vars "^;^TOKEN_AUDIENCE=PRINTED_VALUE;ALLOWED_EMAILS=a@gmail.com,b@gmail.com"`.
   The server refuses everyone (503) until both are set, and any account not on the list gets 403.
3. In the Apps Script editor: **Deploy → Test deployments → Install**. Open Gmail and open any email.

<br>

### 5. Send yourself the demo emails

`tools/send_test_emails.py` sends seven harmless test emails from a second Gmail account: one safe
email and six phishing ones, each built to raise different flags. Each subject says what PhishLens should show.

| Email | Tricks it shows | Expected |
|---|---|:---:|
| Lunch tomorrow? | nothing, a normal email | Safe 0 |
| Microsoft password expires | brand name from a Gmail address, lookalike link (`rnicrosoft`) | Suspicious 50 |
| DHL package on hold | link text vs. real address, IP written as one number, URL shortener | Suspicious 45 |
| Apple ID locked | brand name, lookalike link in foreign letters (punycode), "within 24 hours" | Malicious 75 |
| Amazon order problem | brand name, Reply-To elsewhere, fake link text, 55 sites of padding, "update your payment" | Malicious 100 |
| DocuSign document | link on Google's phishing list (Google's own test page) | Malicious 100 |
| Payroll for Q4 | file name hiding `.html` behind a right-to-left character, macro file | Malicious 100 |

Authentication flags can't be shown this way: mail sent through Gmail always passes SPF, DKIM and DMARC.

```bash
python tools/send_test_emails.py --dry-run     # score each one locally first, send nothing
python tools/send_test_emails.py --sender other.account@gmail.com --to you@gmail.com
```

It asks for that account's [app password](https://myaccount.google.com/apppasswords) and never stores it.
All links point to reserved `.example` domains, so they lead nowhere.

<br>
<br>

## Project structure

```
backend/
  main.py            web server: token check, rate limit, /analyze, /gauge/{score}.gif, /logo.png, /health
  signals.py         the four groups of checks; each returns signals
  scoring.py         group caps, override, verdict, top 3 reasons
  domains.py         domain helpers: registrable domain, punycode, disguise undoing, typo distance
  brands.py          the 50 brands, lookalike and brand-name detection
  links.py           HTML link extraction and URL helpers
  safe_browsing.py   asks Google Safe Browsing about the email's links
  virustotal.py      asks VirusTotal about attachment hashes and linked sites
  domain_age.py      asks RDAP when the sender's and linked domains were registered
  wording.py         English and Hebrew phishing phrases, and the email's plain text
  gauge.py           draws the animated gauge GIFs (the 21 possible scores, at build time)
  logo.png           the add-on's icon, served by main.py
  tests/             144 tests
  Dockerfile         the Cloud Run container
addon/
  Code.js            collects the email, calls the backend, builds the card
  appsscript.json    add-on manifest: permissions, trigger, allowed URL
tools/
  send_test_emails.py  sends the seven demo emails
  zip_check.js         checks the add-on's zip reader on real zips (node tools/zip_check.js)
  make_visuals.py      draws the README pictures in docs/ (hero, pipeline, tricks)
.github/workflows/   runs the tests on every push
docs/                logo and the screenshots above
```

<br>
<br>

## Future work

- **Machine-learning model** trained on real and reported emails: learns how much each signal really
  matters instead of hand-picked points, and catches phishing patterns no single rule describes.
- **User feedback from the card:**
  - **"Report phishing"** for a dangerous email the add-on missed.
  - **"Not phishing"** for a false alarm on a safe email.

  Reports become training data for the model and help grow the brand and tracker lists.
- **Sandbox testing:** open suspicious links and attachments inside an isolated virtual machine (a
  "sandbox") and watch what they actually do: does the page ask for a password, does a download start,
  does a document try to run code? This judges behavior, not just names and addresses.
- **Smarter wording check:** a text model instead of phrase lists, to catch reworded threats.

<br>
<br>

## License

[MIT](LICENSE)