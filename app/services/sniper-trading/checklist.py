"""
Checklist: shows where a pair stands against the current rules, right now.
Places no trades and sends no alerts.
Run from the sniper-trading folder:  python3 checklist.py EUR/USD
"""
import sys

from data_fetcher import fetch_forex_data
from signal_engine_enhanced import EnhancedSignalEngine, PIP


def tick(ok: bool) -> str:
    return "[x]" if ok else "[ ]"


def main(symbol="EUR/USD"):
    c1h = fetch_forex_data(symbol, timeframe="1h", limit=5000)
    c4h = fetch_forex_data(symbol, timeframe="4h", limit=2000)
    c1d = fetch_forex_data(symbol, timeframe="1d", limit=800)
    if len(c1h) < 60 or len(c4h) < 60 or len(c1d) < 60:
        print("Not enough data right now.")
        return

    engine = EnhancedSignalEngine(spread_pips=1.2)
    last = c1h[-1]
    t1 = engine._trend(c1h)
    t4 = engine._trend(c4h)
    td = engine._trend(c1d)
    atr = engine._atr(c1h)
    highs, lows = engine._swings(c1h[-engine.window:])

    print(f"{symbol}   last 1h candle: {last.timestamp:%Y-%m-%d %H:%M}   close {last.close:.5f}")
    print(f"Trend:  1h {t1}   4h {t4}   daily {td}")
    print(f"ATR (1h): {atr / PIP:.1f} pips")

    # Zone and distance from price
    print()
    if t1 == "UPTREND" and lows and highs:
        z_low = lows[-1][1]
        z_high = z_low + 0.5 * atr
        print(f"Demand zone: {z_low:.5f} to {z_high:.5f}")
        if last.low <= z_high and last.close >= z_low:
            print("Price is inside the zone.")
        elif last.low > z_high:
            print(f"Price is {(last.low - z_high) / PIP:.1f} pips above the zone. Waiting for a pullback.")
        else:
            print("Price has dropped below the zone. The setup is invalid for now.")
        bullish = last.close > last.open
        print(f"Last 1h candle: {'bullish' if bullish else 'bearish'} (needs bullish)")
    elif t1 == "DOWNTREND" and highs and lows:
        z_high = highs[-1][1]
        z_low = z_high - 0.5 * atr
        print(f"Supply zone: {z_low:.5f} to {z_high:.5f}")
        if last.high >= z_low and last.close <= z_high:
            print("Price is inside the zone.")
        elif last.high < z_low:
            print(f"Price is {(z_low - last.high) / PIP:.1f} pips below the zone. Waiting for a pullback.")
        else:
            print("Price has risen above the zone. The setup is invalid for now.")
        bearish = last.close < last.open
        print(f"Last 1h candle: {'bearish' if bearish else 'bullish'} (needs bearish)")
    else:
        print("No zone yet: the 1h trend is not clear.")

    # Full check against the engine's current answer
    mtf = engine.analyze_multi_timeframe(c1h[-250:], c4h[-250:], c1d[-100:], symbol)
    sig = mtf.primary_signal

    print("\nChecklist:")
    print(f" {tick(t1 != 'WAIT')} 1h has a clear trend")
    print(f" {tick(t1 != 'WAIT' and t4 == t1)} 4h trend agrees with 1h")
    print(f" {tick(t1 != 'WAIT' and td in (t1, 'WAIT'))} daily trend does not oppose")
    print(f" {tick(sig.signal_type != 'WAIT')} full setup: pullback into zone, confirming candle, R:R >= 2.5")

    print()
    if sig.signal_type != "WAIT":
        print(f"SETUP: {sig.signal_type} at {sig.entry_price:.5f}, "
              f"stop {sig.stop_loss:.5f}, target {sig.take_profit:.5f}, "
              f"R:R {sig.risk_reward_ratio}:1")
    else:
        print(f"Engine says: {sig.reasons[0]}")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "EUR/USD")