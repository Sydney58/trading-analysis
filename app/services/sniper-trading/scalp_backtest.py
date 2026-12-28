"""
Scalping backtest: 15m entry, 1h confirmation, 4h bias.
Uses about 60 days of 15-minute data, the most Yahoo provides.
Results are after spread and split into older and newer halves.
Run from the sniper-trading folder:  python3 scalp_backtest.py EUR/USD
"""
import sys
from bisect import bisect_right
from collections import Counter
from datetime import timedelta

from data_fetcher import fetch_forex_data
from signal_engine_enhanced import EnhancedSignalEngine

HOLD_BARS = 24  # 24 x 15-minute bars = 6 hours maximum per trade


def simulate(candles, i, sig):
    last = min(i + 1 + HOLD_BARS, len(candles))
    for j in range(i + 1, last):
        c = candles[j]
        if sig.signal_type == "LONG":
            hit_sl = c.low <= sig.stop_loss
            hit_tp = c.high >= sig.take_profit
        else:
            hit_sl = c.high >= sig.stop_loss
            hit_tp = c.low <= sig.take_profit
        if hit_sl:
            return "LOSS", j - i
        if hit_tp:
            return "WIN", j - i
    return "EXPIRED", last - 1 - i


def result_in_R(outcome, sig, spread):
    risk = abs(sig.entry_price - sig.stop_loss)
    reward = abs(sig.take_profit - sig.entry_price)
    if risk <= 0:
        return 0.0
    cost = spread / risk
    if outcome == "WIN":
        return reward / risk - cost
    if outcome == "LOSS":
        return -1.0 - cost
    return -cost


def report(trades, label, keep):
    rows = [t for t in trades if keep(t)]
    print(f"\n{label}")
    if not rows:
        print("  No trades")
        return
    wins = sum(1 for t in rows if t[3] == "WIN")
    losses = sum(1 for t in rows if t[3] == "LOSS")
    expired = len(rows) - wins - losses
    total_r = sum(t[4] for t in rows)
    print(f"  Trades: {len(rows)}   Wins: {wins}   Losses: {losses}   Expired: {expired}")
    print(f"  Expected result per trade, after spread: {total_r / len(rows):+.2f} R")
    print(f"  Total: {total_r:+.2f} R")


def main(symbol="EUR/USD"):
    c15 = fetch_forex_data(symbol, timeframe="15m", limit=6000)
    c1h = fetch_forex_data(symbol, timeframe="1h", limit=2000)
    c4h = fetch_forex_data(symbol, timeframe="4h", limit=800)
    print(f"Candles loaded: 15m={len(c15)}  1h={len(c1h)}  4h={len(c4h)}")
    if len(c15) < 300 or len(c1h) < 60 or len(c4h) < 60:
        print("Not enough data to backtest.")
        return

    t1h = [c.timestamp.replace(tzinfo=None) for c in c1h]
    t4h = [c.timestamp.replace(tzinfo=None) for c in c4h]
    engine = EnhancedSignalEngine(spread_pips=1.2)

    reasons = Counter()
    trades = []
    bars_checked = 0
    half = len(c15) // 2

    i = 100
    while i < len(c15) - 1:
        bars_checked += 1
        now = c15[i].timestamp.replace(tzinfo=None)

        n1 = bisect_right(t1h, now - timedelta(hours=1))
        n4 = bisect_right(t4h, now - timedelta(hours=4))
        w15 = c15[max(0, i - 249): i + 1]
        w1 = c1h[max(0, n1 - 249): n1]
        w4 = c4h[max(0, n4 - 249): n4]

        if len(w1) < 50 or len(w4) < 50:
            i += 1
            continue

        sig = engine.analyze_multi_timeframe(w15, w1, w4, symbol).primary_signal

        if sig.signal_type == "WAIT":
            reasons[sig.reasons[0] if sig.reasons else "unknown"] += 1
            i += 1
            continue

        outcome, used = simulate(c15, i, sig)
        r = result_in_R(outcome, sig, engine.spread)
        trades.append((i, sig.signal_type, sig.risk_reward_ratio, outcome, r))
        i += max(used, 1)

    print(f"\n15-minute bars checked: {bars_checked}")
    print("\nTop reasons the engine said WAIT:")
    for reason, n in reasons.most_common(8):
        print(f"  {n:6d}  {reason}")

    report(trades, "OLDER half of the data", lambda t: t[0] < half)
    report(trades, "NEWER half of the data", lambda t: t[0] >= half)
    report(trades, "ALL data", lambda t: True)


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "EUR/USD")