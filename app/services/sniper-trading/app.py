"""
Flask API: price action engine + email alerts.
Optional AI veto, off by default. Turn it on later with USE_AI=1.
Run from the sniper-trading folder: python3 app.py
"""
import logging
import os

from flask import Flask, jsonify, request
from flask_cors import CORS

from signal_engine_enhanced import EnhancedSignalEngine
from email_alerts import EmailAlerts
from data_fetcher import fetch_forex_data

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("sniper")


def build_email():
    sender = os.getenv("EMAIL_SENDER")
    password = os.getenv("EMAIL_PASSWORD")
    recipient = os.getenv("EMAIL_RECIPIENT")
    if not all([sender, password, recipient]):
        logger.warning("Email not configured. Alerts will not be sent.")
        return None
    return EmailAlerts(sender, password, recipient, login_email=os.getenv("EMAIL_LOGIN"))


def create_app():
    app = Flask(__name__)
    CORS(app)

    engine = EnhancedSignalEngine(spread_pips=1.2, commission_per_lot=12.0)
    email = build_email()

    ai = None
    veto_log = None
    if os.getenv("USE_AI", "0") == "1":
        from ai_validator import AIValidator, VetoLogger
        ai = AIValidator(timeout_seconds=2.5)
        veto_log = VetoLogger()
        logger.info("AI veto ON")
    else:
        logger.info("AI veto OFF")

    @app.route("/api/health", methods=["GET"])
    def health():
        return jsonify({
            "status": "ok",
            "email_configured": email is not None,
            "ai_veto_on": ai is not None,
        })

    @app.route("/api/analyze", methods=["POST"])
    def analyze():
        data = request.get_json(silent=True) or {}
        symbol = data.get("symbol", "EUR/USD").upper()
        send_alert = bool(data.get("send_alert", False))

        candles_1h = fetch_forex_data(symbol, timeframe="1h", limit=250)
        candles_4h = fetch_forex_data(symbol, timeframe="4h", limit=250)
        candles_1d = fetch_forex_data(symbol, timeframe="1d", limit=100)
        if not (candles_1h and candles_4h and candles_1d):
            return jsonify({"error": f"No data for {symbol}"}), 400

        mtf = engine.analyze_multi_timeframe(candles_1h, candles_4h, candles_1d, symbol)
        sig = mtf.primary_signal

        result = {
            "symbol": symbol,
            "signal": sig.signal_type,
            "reasons": sig.reasons,
            "entry": sig.entry_price,
            "stop_loss": sig.stop_loss,
            "take_profit": sig.take_profit,
            "risk_reward": sig.risk_reward_ratio,
            "confirmed_4h": mtf.confirmation_signal.signal_type,
            "bias_daily": mtf.bias_signal.signal_type,
            "ai": None,
            "trade_approved": False,
            "alert_sent": False,
        }

        # No trade setup: nothing to validate or send
        if sig.signal_type not in ("LONG", "SHORT"):
            return jsonify(result), 200

        ai_label = "OFF"
        approved = True
        if ai is not None:
            verdict = ai.validate_signal(symbol, sig.signal_type, sig.entry_price)
            veto_log.log_veto(symbol, sig.signal_type, verdict)
            result["ai"] = verdict.to_json()
            ai_label = verdict.approval
            approved = verdict.approval == "YES"

        result["trade_approved"] = approved

        if approved and send_alert and email is not None:
            result["alert_sent"] = email.send_trade_alert(
                symbol=symbol,
                signal_type=sig.signal_type,
                entry_price=sig.entry_price,
                stop_loss=sig.stop_loss,
                take_profit=sig.take_profit,
                rr_ratio=sig.risk_reward_ratio,
                confidence=mtf.confidence,
                ai_approval=ai_label,
            )

        return jsonify(result), 200

    @app.route("/api/email/test", methods=["POST"])
    def email_test():
        if email is None:
            return jsonify({"error": "Email not configured"}), 400
        ok = email.test_connection()
        return jsonify({"success": ok}), (200 if ok else 500)

    @app.route("/api/veto-stats", methods=["GET"])
    def veto_stats():
        if veto_log is None:
            return jsonify({"ai_veto": "off"})
        return jsonify({
            "total": len(veto_log.vetoes),
            "veto_rate_pct": round(veto_log.get_veto_rate(), 1),
        })

    return app


if __name__ == "__main__":
    create_app().run(debug=True, port=5000)