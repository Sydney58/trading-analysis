import json
import os
import re
import smtplib
import sys
from email.message import EmailMessage
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from app import create_app  # noqa: E402

STATE = HERE / "paper_alerts_sent.json"
SYMBOL = "EUR/USD"


def load_state():
    try:
        return json.loads(STATE.read_text())
    except Exception:
        return {}


def send_email(subject, body):
    msg = EmailMessage()
    msg["Subject"] = subject
    msg["From"] = os.environ["EMAIL_SENDER"]
    msg["To"] = os.environ["EMAIL_RECIPIENT"]
    msg.set_content(body)
    with smtplib.SMTP("smtp-relay.brevo.com", 587, timeout=20) as s:
        s.starttls()
        s.login(os.environ["EMAIL_LOGIN"], os.environ["EMAIL_PASSWORD"])
        s.send_message(msg)


def main():
    client = create_app().test_client()
    r = client.post("/api/analyze", json={"symbol": SYMBOL, "send_alert": False})
    text = r.get_data(as_text=True)

    match = re.search(r'"signal_type"\s*:\s*"(BUY|SELL)"', text)
    if not match:
        print(datetime_now(), "WAIT - no paper trade")
        return

    direction = match.group(1)
    entry = re.search(r'"entry_price"\s*:\s*([\d.]+)', text)
    entry_price = entry.group(1) if entry else "unknown"
    key = f"{direction}-{entry_price}"

    state = load_state()
    if state.get(SYMBOL) == key:
        print("Already alerted for this setup")
        return

    subject = f"PAPER TRADE — {direction} {SYMBOL}"
    body = (
        "PAPER TRADE ONLY. Practice on your demo account, not real money.\n\n"
        f"Direction: {direction}\n"
        f"Entry: {entry_price}\n\n"
        "Full analysis:\n" + text
    )
    send_email(subject, body)
    state[SYMBOL] = key
    STATE.write_text(json.dumps(state))
    print("Sent:", subject)


def datetime_now():
    from datetime import datetime
    return datetime.now().strftime("%Y-%m-%d %H:%M")


if __name__ == "__main__":
    main()