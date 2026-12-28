"""
Replay the price action engine over past data.
Results are after spread and reported separately for the older and newer halves.
Run from the sniper-trading folder:  python3 backtest.py EUR/USD
"""
import sys
from bisect import bisect_right
from collections import Counter
from datetime import timedelta

from data_fetcher import fetch_forex_data
from signal_engine_enhanced import EnhancedSignalEngine

HOLD_BARS = 48  # longest a trade stays open: 48 hourly bars (2 days)


def simulate(candles, i, sig):
    """Enter at the close of bar i. Returns (outcome, bars_used)."""
    last = min(i + 1 + HOLD_BARS, len(candles))
    for j in range(i + 1, last):
        c = candles[j]
        if sig.signal_type == "LONG":
            hit_sl = c.low <= sig.stop_loss
            hit_tp = c.high >= sig.take_profit
        else:
            hit_sl = c.high >= sig.stop_loss
            hit_tp = c.low <= sig.take_profit
        if hit_sl:  # if both levels are hit in the same bar, count it as a loss
            return "LOSS", j - i
        if hit_tp:
            return "WIN", j - i
    return "EXPIRED", last - 1 - i


def result_in_R(outcome, sig, spread):
    """Result in R units after subtracting spread."""
    risk = abs(sig.entry_price - sig.stop_loss)
    reward = abs(sig.take_profit - sig.entry_price)
    if risk <= 0:
        return 0.0
    cost = spread / risk  # spread as a fraction of risk
    if outcome == "WIN":
        return reward / risk - cost
    if outcome == "LOSS":
        return -1.0 - cost
    return -cost  # expired: treat as closed flat, paying only the spread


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
    c1h = fetch_forex_data(symbol, timeframe="1h", limit=5000)
    c4h = fetch_forex_data(symbol, timeframe="4h", limit=2000)
    c1d = fetch_forex_data(symbol, timeframe="1d", limit=800)
    print(f"Candles loaded: 1h={len(c1h)}  4h={len(c4h)}  daily={len(c1d)}")
    if len(c1h) < 200 or len(c4h) < 60 or len(c1d) < 60:
        print("Not enough data to backtest.")
        return

    # Strip timezones so all timestamps compare cleanly
    t4h = [c.timestamp.replace(tzinfo=None) for c in c4h]
    t1d = [c.timestamp.replace(tzinfo=None) for c in c1d]
    engine = EnhancedSignalEngine(spread_pips=1.2)

    reasons = Counter()
    trades = []  # (bar_index, direction, planned_rr, outcome, result_R)
    bars_checked = 0
    half = len(c1h) // 2

    i = 100
    while i < len(c1h) - 1:
        bars_checked += 1
        now = c1h[i].timestamp.replace(tzinfo=None)

        # Only use higher-timeframe candles that had fully closed by now
        n4 = bisect_right(t4h, now - timedelta(hours=4))
        n1d = bisect_right(t1d, now - timedelta(days=1))
        w1h = c1h[max(0, i - 249): i + 1]
        w4h = c4h[max(0, n4 - 249): n4]
        wd = c1d[max(0, n1d - 99): n1d]

        if len(w4h) < 50 or len(wd) < 50:
            i += 1
            continue

        mtf = engine.analyze_multi_timeframe(w1h, w4h, wd, symbol)
        sig = mtf.primary_signal

        if sig.signal_type == "WAIT":
            reasons[sig.reasons[0] if sig.reasons else "unknown"] += 1
            i += 1
            continue

        outcome, used = simulate(c1h, i, sig)
        r = result_in_R(outcome, sig, engine.spread)
        trades.append((i, sig.signal_type, sig.risk_reward_ratio, outcome, r))
        i += max(used, 1)

    print(f"\nHourly bars checked: {bars_checked}")
    print("\nTop reasons the engine said WAIT:")
    for reason, n in reasons.most_common(8):
        print(f"  {n:6d}  {reason}")

    report(trades, "OLDER half of the data", lambda t: t[0] < half)
    report(trades, "NEWER half of the data (this is the real test)", lambda t: t[0] >= half)
    report(trades, "ALL data", lambda t: True)


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "EUR/USD")