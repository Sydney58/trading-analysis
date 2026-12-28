"""
Email Alert System
Sends trade alerts through Brevo's free SMTP relay.
"""

import os
import smtplib
from datetime import datetime
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from typing import Optional


class EmailAlerts:
    def __init__(
        self,
        sender_email: str,
        sender_password: str,
        recipient_email: str,
        login_email: Optional[str] = None,
        smtp_server: str = "smtp-relay.brevo.com",
        smtp_port: int = 587,
    ):
        """
        Args:
            sender_email: Verified sender address shown in the "From" field (verified in Brevo)
            sender_password: Brevo SMTP key (starts with xsmtpsib-)
            recipient_email: Where alerts are delivered
            login_email: Brevo SMTP login (e.g. cb3269001@smtp-brevo.com).
                         Defaults to the EMAIL_LOGIN environment variable.
        """
        self.sender_email = sender_email
        self.sender_password = sender_password
        self.recipient_email = recipient_email
        self.login_email = login_email or os.getenv("EMAIL_LOGIN") or sender_email
        self.smtp_server = smtp_server
        self.smtp_port = smtp_port
        self.timeout = 10

    def send_trade_alert(self, symbol: str, signal_type: str, entry_price: float,
                         stop_loss: float, take_profit: float, rr_ratio: float,
                         confidence: float, ai_approval: str) -> bool:
        """Send a trade alert by email."""
        direction = "BUY" if signal_type == "LONG" else "SELL"
        subject = f"🎯 SNIPER TRADE — {direction} {symbol}"

        body = f"""
SNIPER TRADE ALERT
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

Pair: {symbol}
Direction: {direction}
Entry Price: {entry_price:.5f}
Stop Loss: {stop_loss:.5f}
Take Profit: {take_profit:.5f}
Risk:Reward Ratio: {rr_ratio:.2f}:1
Confidence: {confidence:.0f}%
AI Approval: {ai_approval}

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

Ready to trade? Check your analysis and execute!

Time: {self._get_timestamp()}
System: SNIPER Trading Bot
"""
        return self._send_email(subject, body)

    def send_execution_alert(self, symbol: str, direction: str, quantity: float = 1.0) -> bool:
        """Send an alert when a trade is executed."""
        subject = f"✅ EXECUTION: {direction} {quantity} lot {symbol}"
        body = f"""
TRADE EXECUTION
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

Pair: {symbol}
Direction: {direction}
Quantity: {quantity} lot(s)
Time: {self._get_timestamp()}

Trade is now LIVE. Monitor for TP/SL!
"""
        return self._send_email(subject, body)

    def send_tp_alert(self, symbol: str, pnl_pips: float, pnl_usd: float = None) -> bool:
        """Send an alert when take profit is hit."""
        subject = f"🎉 TAKE PROFIT HIT! +{pnl_pips} pips on {symbol}"
        body = f"""
TAKE PROFIT HIT! 🎉
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

Pair: {symbol}
Profit: +{pnl_pips} pips
"""
        if pnl_usd:
            body += f"USD Profit: +${pnl_usd:.2f}\n"
        body += f"""
Time: {self._get_timestamp()}

Congratulations on the win! 🏆
"""
        return self._send_email(subject, body)

    def send_sl_alert(self, symbol: str, pnl_pips: float, pnl_usd: float = None) -> bool:
        """Send an alert when stop loss is hit."""
        subject = f"⛔ STOP LOSS HIT! {pnl_pips} pips loss on {symbol}"
        body = f"""
STOP LOSS HIT
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

Pair: {symbol}
Loss: {pnl_pips} pips
"""
        if pnl_usd:
            body += f"USD Loss: -${pnl_usd:.2f}\n"
        body += f"""
Time: {self._get_timestamp()}

Trade closed. Review and prepare for next signal.
"""
        return self._send_email(subject, body)

    def send_system_status(self, status: str, details: str = "") -> bool:
        """Send a system status or health-check message."""
        subject = f"🤖 SYSTEM STATUS: {status}"
        body = f"""
SYSTEM STATUS
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

Status: {status}
Time: {self._get_timestamp()}

{details}
"""
        return self._send_email(subject, body)

    def _connect(self) -> smtplib.SMTP:
        """Open a secure connection to Brevo and log in."""
        server = smtplib.SMTP(self.smtp_server, self.smtp_port, timeout=self.timeout)
        try:
            server.starttls()
            server.login(self.login_email, self.sender_password)
        except Exception:
            server.quit()
            raise
        return server

    def _send_email(self, subject: str, body: str) -> bool:
        """Send one email. Returns True on success, False otherwise."""
        try:
            message = MIMEMultipart()
            message["From"] = self.sender_email
            message["To"] = self.recipient_email
            message["Subject"] = subject
            message.attach(MIMEText(body, "plain"))

            server = self._connect()
            try:
                server.send_message(message)
            finally:
                server.quit()

            print(f"✅ Email sent: {subject}")
            return True

        except smtplib.SMTPAuthenticationError:
            print("❌ Email error: authentication failed")
            print("   Check EMAIL_LOGIN and EMAIL_PASSWORD (the Brevo SMTP key)")
            return False

        except smtplib.SMTPSenderRefused as e:
            print(f"❌ Email error: sender not allowed: {e}")
            print("   Check that EMAIL_SENDER is verified in Brevo")
            return False

        except Exception as e:
            print(f"❌ Email error: {e}")
            return False

    def test_connection(self) -> bool:
        """Check the login, then send a test email."""
        try:
            server = self._connect()
            server.quit()
            print("✅ Brevo login successful")
            print(f"   From: {self.sender_email}")
            print(f"   To: {self.recipient_email}")
        except smtplib.SMTPAuthenticationError:
            print("❌ Email authentication failed")
            print("   Check EMAIL_LOGIN and EMAIL_PASSWORD")
            return False
        except Exception as e:
            print(f"❌ Connection error: {e}")
            return False

        return self._send_email(
            "✅ Email Test Successful",
            "✅ SNIPER Trading System email alerts are working!",
        )

    @staticmethod
    def _get_timestamp() -> str:
        return datetime.now().strftime("%Y-%m-%d %H:%M:%S UTC+3")