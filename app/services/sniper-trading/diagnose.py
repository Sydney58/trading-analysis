"""
Diagnose losing trades: stop distance, how fast losers hit the stop,
and whether losers first moved in favour before reversing.
Run from the sniper-trading folder:  python3 diagnose.py EUR/USD
"""
import sys
from bisect import bisect_right
from datetime import timedelta
from statistics import median

from data_fetcher import fetch_forex_data
from signal_engine_enhanced import EnhancedSignalEngine

HOLD_BARS = 48
PIP = 0.0001


def trade_path(candles, i, sig):
    """Walk forward from entry and record how the trade behaved."""
    risk = abs(sig.entry_price - sig.stop_loss)
    mfe = 0.0  # best move in favour, in R
    mae = 0.0  # worst move against, in R
    outcome, bars = "EXPIRED", HOLD_BARS
    for k, j in enumerate(range(i + 1, min(i + 1 + HOLD_BARS, len(candles)))):
        c = candles[j]
        if sig.signal_type == "LONG":
            fav = (c.high - sig.entry_price) / risk
            adv = (sig.entry_price - c.low) / risk
            hit_sl = c.low <= sig.stop_loss
            hit_tp = c.high >= sig.take_profit
        else:
            fav = (sig.entry_price - c.low) / risk
            adv = (c.high - sig.entry_price) / risk
            hit_sl = c.high >= sig.stop_loss
            hit_tp = c.low <= sig.take_profit
        mfe = max(mfe, fav)
        mae = max(mae, adv)
        if hit_sl:
            outcome, bars = "LOSS", k + 1
            break
        if hit_tp:
            outcome, bars = "WIN", k + 1
            break
    return {"outcome": outcome, "bars": bars, "mfe": mfe, "mae": mae,
            "risk_pips": risk / PIP}


def main(symbol="EUR/USD"):
    c1h = fetch_forex_data(symbol, timeframe="1h", limit=5000)
    c4h = fetch_forex_data(symbol, timeframe="4h", limit=2000)
    c1d = fetch_forex_data(symbol, timeframe="1d", limit=800)
    if len(c1h) < 200 or len(c4h) < 60 or len(c1d) < 60:
        print("Not enough data.")
        return

    t4h = [c.timestamp.replace(tzinfo=None) for c in c4h]
    t1d = [c.timestamp.replace(tzinfo=None) for c in c1d]
    engine = EnhancedSignalEngine(spread_pips=1.2)

    trades = []
    i = 100
    while i < len(c1h) - 1:
        now = c1h[i].timestamp.replace(tzinfo=None)
        n4 = bisect_right(t4h, now - timedelta(hours=4))
        n1d = bisect_right(t1d, now - timedelta(days=1))
        w1h = c1h[max(0, i - 249): i + 1]
        w4h = c4h[max(0, n4 - 249): n4]
        wd = c1d[max(0, n1d - 99): n1d]
        if len(w4h) < 50 or len(wd) < 50:
            i += 1
            continue
        sig = engine.analyze_multi_timeframe(w1h, w4h, wd, symbol).primary_signal
        if sig.signal_type == "WAIT":
            i += 1
            continue
        path = trade_path(c1h, i, sig)
        trades.append(path)
        i += max(path["bars"], 1)

    if not trades:
        print("No trades to diagnose.")
        return

    losses = [t for t in trades if t["outcome"] == "LOSS"]
    wins = [t for t in trades if t["outcome"] == "WIN"]
    print(f"Trades: {len(trades)}   Wins: {len(wins)}   Losses: {len(losses)}")

    print("\n1) Stop distance (pips from entry to stop)")
    print(f"   All trades:    median {median(t['risk_pips'] for t in trades):.1f}")
    if losses:
        print(f"   Losing trades: median {median(t['risk_pips'] for t in losses):.1f}")
    if wins:
        print(f"   Winning trades: median {median(t['risk_pips'] for t in wins):.1f}")

    if losses:
        print("\n2) How fast losing trades hit the stop")
        for hours in (1, 2, 3, 6, 12, 24):
            n = sum(1 for t in losses if t["bars"] <= hours)
            print(f"   within {hours:2d} hour(s): {n}/{len(losses)}")

        print("\n3) Did losing trades first move in your favour?")
        went_1r = sum(1 for t in losses if t["mfe"] >= 1.0)
        print(f"   Losers that reached +1R first: {went_1r}/{len(losses)}")
        print(f"   Median best move before the stop: {median(t['mfe'] for t in losses):.2f} R")
        print(f"   Median worst move against: {median(t['mae'] for t in losses):.2f} R")

    if wins:
        print(f"\n4) Winners took a median of {median(t['bars'] for t in wins):.0f} hour(s) to hit target")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "EUR/USD")