"""Send yourself the PhishLens demo emails (one Safe, six phishing) from a second Gmail account.

Usage:
    python tools/send_test_emails.py --sender other.account@gmail.com --to you@gmail.com
    python tools/send_test_emails.py --dry-run          # score each email locally, send nothing

The app password is asked for when the script runs and is never stored. Create one at
https://myaccount.google.com/apppasswords (needs 2-Step Verification) and delete it afterwards.
Links lead nowhere: ".example" domains, a documentation-only IP, a t.co code nobody can claim, and
Google's own harmless test page for Safe Browsing (Gmail may warn about that email or put it in Spam).
Authentication flags (SPF/DKIM/DMARC) can't be shown: mail sent through Gmail always passes them.
"""
import argparse
import getpass
import smtplib
import sys
from email.message import EmailMessage
from pathlib import Path
from types import SimpleNamespace

MICROSOFT_HTML = """\
<p>Hello,</p>
<p>The password for your Microsoft account expires <b>today</b>. To keep using Outlook and Teams
without interruption, confirm your current password:</p>
<p><a href="https://rnicrosoft-login.example/keep-password">Keep my current password</a></p>
<p>Thanks,<br>The Microsoft account team</p>
"""

DHL_HTML = """\
<p>Dear customer,</p>
<p>Your package could not be delivered because a customs fee of 1.99 USD is unpaid.
It will be returned to the sender in 48 hours.</p>
<p>Pay and reschedule at <a href="http://3221226028/redelivery">dhl.com/track</a></p>
<p>Or track it here: <a href="https://t.co/PhishLensX">Track my package</a></p>
<p>DHL Express</p>
"""

APPLE_HTML = """\
<p>Your Apple ID has been locked for security reasons after several failed sign-in attempts.</p>
<p><a href="https://xn--pple-43d.example/unlock">Unlock my Apple ID</a></p>
<p>If you don't unlock it within 24 hours, your account will be permanently disabled.</p>
<p>Apple Support</p>
"""

_PRODUCTS = " · ".join(f'<a href="https://store-{chr(97 + i // 26)}{chr(97 + i % 26)}.example/item">Deal {i + 1}</a>'
                       for i in range(55))  # 55 different sites, the padding that hides a bad link
AMAZON_HTML = f"""\
<p>Hello,</p>
<p>We couldn't process the payment for your recent order, so it is on hold.
Please update your payment details:</p>
<p><a href="https://order-help.example/update">amazon.com/your-orders</a></p>
<p>Recommended for you:<br>{_PRODUCTS}</p>
<p>Amazon.com Customer Service</p>
"""

DOCUSIGN_HTML = """\
<p>You have received a document to review and sign: <b>Contract_2026.pdf</b></p>
<p><a href="http://testsafebrowsing.appspot.com/s/phishing.html">Review document</a></p>
<p>DocuSign Electronic Signature Service</p>
"""

# What each email contains, and the card PhishLens should show for it.
EMAILS = [
    {"expect": "Safe 0", "name": "", "subject": "Lunch tomorrow?",
     "text": "Hi! Are we still on for lunch tomorrow at 12?"},
    {"expect": "Suspicious 50", "name": "Microsoft Account Team",
     "subject": "Your Microsoft password expires today", "html": MICROSOFT_HTML},
    {"expect": "Suspicious 45", "name": "Delivery Notice",
     "subject": "Your package is on hold", "html": DHL_HTML},
    {"expect": "Malicious 75", "name": "Apple Support",
     "subject": "Your Apple ID has been locked", "html": APPLE_HTML},
    {"expect": "Malicious 100", "name": "Amazon.com", "reply_to": "orders@amazon-help.example",
     "subject": "Problem with your order", "html": AMAZON_HTML},
    {"expect": "Malicious 100", "name": "DocuSign",
     "subject": "Document waiting for your signature", "html": DOCUSIGN_HTML},
    {"expect": "Malicious 100", "name": "HR Department", "subject": "Updated payroll for Q4",
     "text": "Hi,\n\nPlease review the attached payroll update and bonus sheet before Friday.\n\nHR",
     "attachments": [
         # The hidden right-to-left character makes "Payroll_<RLO>fdp.html" display as "Payroll_lmth.pdf".
         ("Payroll_\u202Efdp.html", "text", "html", b"<p>Harmless test file.</p>"),
         ("Bonus_Q4.xlsm", "application", "vnd.ms-excel.sheet.macroEnabled.12", b"Harmless test file."),
     ]},
]


def build(spec: dict, sender: str, to: str) -> EmailMessage:
    msg = EmailMessage()
    msg["From"] = f"{spec['name']} <{sender}>" if spec["name"] else sender
    msg["To"] = to
    msg["Subject"] = f"{spec['subject']} (PhishLens demo: expect {spec['expect']})"
    if "reply_to" in spec:
        msg["Reply-To"] = spec["reply_to"]
    msg.set_content(spec.get("text", "This email needs an HTML viewer."))
    if "html" in spec:
        msg.add_alternative(spec["html"], subtype="html")
    for filename, maintype, subtype, data in spec.get("attachments", []):
        msg.add_attachment(data, maintype=maintype, subtype=subtype, filename=filename)
    return msg


def local_score(spec: dict) -> str:
    """Score the email with the real backend code, the way the add-on would send it from Gmail."""
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "backend"))
    import scoring
    import signals
    # No Safe Browsing key here: pretend Google lists its own test page, as the live API does.
    signals.known_bad = lambda urls: {u: "phishing" for u in urls if "testsafebrowsing.appspot.com" in u}
    signals.ages_in_days = lambda domains: {}  # .example domains are never registered; skip the network
    req = SimpleNamespace(
        sender=f"{spec['name']} <demo.sender@gmail.com>" if spec["name"] else "demo.sender@gmail.com",
        subject=spec["subject"],
        reply_to=spec.get("reply_to", ""),
        auth_results="mx.google.com; dkim=pass; spf=pass; dmarc=pass",  # Gmail-to-Gmail always passes
        html_body=spec.get("html", spec.get("text", "")),
        attachments=[a[0] for a in spec.get("attachments", [])],
        attachment_hashes=[],  # no VirusTotal key here
        locked_archives=[],
    )
    result = scoring.score_email(req)
    return f"{result['verdict']} {result['score']}"


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--sender", help="the second Gmail account that sends the emails")
    parser.add_argument("--to", help="your Gmail address, where PhishLens is installed")
    parser.add_argument("--dry-run", action="store_true", help="score each email locally without sending")
    args = parser.parse_args()

    if args.dry_run:
        wrong = 0
        for spec in EMAILS:
            got = local_score(spec)
            ok = got == spec["expect"]
            wrong += not ok
            print(f"{'ok ' if ok else 'BAD'} expect {spec['expect']:<14} got {got:<14} {spec['subject']}")
        sys.exit(1 if wrong else 0)
    if not (args.sender and args.to):
        parser.error("--sender and --to are required (or use --dry-run)")

    password = getpass.getpass(f"App password for {args.sender}: ")
    with smtplib.SMTP_SSL("smtp.gmail.com", 465) as smtp:
        smtp.login(args.sender, password)
        for spec in EMAILS:
            smtp.send_message(build(spec, args.sender, args.to))
            print(f"Sent: expect {spec['expect']:<14} {spec['subject']}")


if __name__ == "__main__":
    main()
