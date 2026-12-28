"""
Price action engine (rewritten).

Rules (EUR/USD, 1h entry):
1. Trend: uptrend = higher swing high AND higher swing low.
   Downtrend = lower swing high AND lower swing low.
   A swing point is confirmed only after 3 candles on each side.
2. The 4h trend must match the 1h trend. The daily trend must not oppose it.
3. Demand zone (uptrend) = last swing low up to 0.5 ATR above it.
   Supply zone (downtrend) = last swing high down to 0.5 ATR below it.
4. Entry: price pulls back into the zone and the last 1h candle
   closes in the trend direction.
5. Stop: 0.3 ATR beyond the zone. Target: last opposite swing point.
6. Gate: reward / (risk + spread) must be at least 2.5.
"""
from dataclasses import dataclass

from models import Signal

PIP = 0.0001  # EUR/USD. JPY pairs use 0.01 instead.


@dataclass
class MultiTimeframeSignal:
    primary_signal: Signal
    confirmation_signal: Signal
    bias_signal: Signal
    is_confirmed: bool
    confidence: float


def _kind(trend: str) -> str:
    return {"UPTREND": "LONG", "DOWNTREND": "SHORT"}.get(trend, "WAIT")


class EnhancedSignalEngine:
    def __init__(self, spread_pips: float = 1.2, commission_per_lot: float = 12.0,
                 min_rr: float = 2.5, swing_k: int = 3, window: int = 60):
        self.spread = spread_pips * PIP
        self.commission_per_lot = commission_per_lot  # kept for compatibility
        self.min_rr = min_rr
        self.k = swing_k
        self.window = window
        self.min_candles = 50

    # ---------- public ----------

    def analyze_multi_timeframe(self, c1h, c4h, cd, symbol: str) -> MultiTimeframeSignal:
        t1 = self._trend(c1h)
        t4 = self._trend(c4h)
        td = self._trend(cd)

        primary = self._primary(c1h, symbol, t1, t4, td)

        is_confirmed = primary.signal_type != "WAIT"
        confidence = 0.0
        if is_confirmed:
            confidence = 80.0 if td == t1 else 65.0
            primary.confidence = confidence

        return MultiTimeframeSignal(
            primary_signal=primary,
            confirmation_signal=self._info(symbol, "4h", t4),
            bias_signal=self._info(symbol, "daily", td),
            is_confirmed=is_confirmed,
            confidence=confidence,
        )

    # ---------- helpers ----------

    @staticmethod
    def _wait(symbol: str, reason: str, tf: str = "1h") -> Signal:
        return Signal(symbol=symbol, timeframe=tf, signal_type="WAIT",
                      confidence=0, reasons=[reason])

    @staticmethod
    def _info(symbol: str, tf: str, trend: str) -> Signal:
        return Signal(symbol=symbol, timeframe=tf, signal_type=_kind(trend),
                      confidence=0, reasons=[f"{tf} trend: {trend.lower()}"])

    def _primary(self, c1h, symbol, t1, t4, td) -> Signal:
        if len(c1h) < self.min_candles:
            return self._wait(symbol, "Not enough 1h candles")
        if t1 == "WAIT":
            return self._wait(symbol, "1h: no clear trend (needs higher highs and higher lows, or lower highs and lower lows)")
        if t4 != t1:
            return self._wait(symbol, f"4h trend ({t4.lower()}) does not agree with 1h")
        if td not in (t1, "WAIT"):
            return self._wait(symbol, "Daily trend opposes the 1h trend")
        return self._entry(c1h, symbol, t1)

    def _trend(self, candles) -> str:
        w = candles[-self.window:]
        highs, lows = self._swings(w)
        if len(highs) < 2 or len(lows) < 2:
            return "WAIT"
        h1, h2 = highs[-2][1], highs[-1][1]
        l1, l2 = lows[-2][1], lows[-1][1]
        if h2 > h1 and l2 > l1:
            return "UPTREND"
        if h2 < h1 and l2 < l1:
            return "DOWNTREND"
        return "WAIT"

    def _swings(self, w):
        """Confirmed swing highs and lows as (index, price) lists."""
        k = self.k
        highs, lows = [], []
        for i in range(k, len(w) - k):
            hi, lo = w[i].high, w[i].low
            if all(hi > w[j].high for j in range(i - k, i)) and \
               all(hi >= w[j].high for j in range(i + 1, i + k + 1)):
                highs.append((i, hi))
            if all(lo < w[j].low for j in range(i - k, i)) and \
               all(lo <= w[j].low for j in range(i + 1, i + k + 1)):
                lows.append((i, lo))
        return highs, lows

    def _atr(self, candles, n: int = 14) -> float:
        if len(candles) < n + 1:
            return 0.0
        trs = []
        for prev, cur in zip(candles[-n - 1:-1], candles[-n:]):
            trs.append(max(cur.high - cur.low,
                           abs(cur.high - prev.close),
                           abs(cur.low - prev.close)))
        return sum(trs) / len(trs)

    def _entry(self, c, symbol: str, trend: str) -> Signal:
        highs, lows = self._swings(c[-self.window:])
        atr = self._atr(c)
        last = c[-1]

        if trend == "UPTREND":
            if not highs or not lows:
                return self._wait(symbol, "1h: not enough swing points")
            zone_low = lows[-1][1]
            zone_high = zone_low + 0.5 * atr
            if not (last.low <= zone_high and last.close >= zone_low):
                return self._wait(symbol, "1h: price has not pulled back into the demand zone")
            if last.close <= last.open:
                return self._wait(symbol, "1h: waiting for a bullish candle inside the demand zone")
            entry = last.close
            sl = zone_low - 1.0 * atr
            tp = highs[-1][1]
            if tp <= entry:
                return self._wait(symbol, "1h: no swing high above entry to target")
            risk = (entry - sl) + self.spread
            reward = tp - entry
            kind = "LONG"
            zone_name = "demand"
        else:
            if not highs or not lows:
                return self._wait(symbol, "1h: not enough swing points")
            zone_high = highs[-1][1]
            zone_low = zone_high - 0.5 * atr
            if not (last.high >= zone_low and last.close <= zone_high):
                return self._wait(symbol, "1h: price has not pulled back into the supply zone")
            if last.close >= last.open:
                return self._wait(symbol, "1h: waiting for a bearish candle inside the supply zone")
            entry = last.close
            sl = zone_high + 1.0 * atr
            tp = lows[-1][1]
            if tp >= entry:
                return self._wait(symbol, "1h: no swing low below entry to target")
            risk = (sl - entry) + self.spread
            reward = entry - tp
            kind = "SHORT"
            zone_name = "supply"

        rr = reward / risk if risk > 0 else 0.0
        if rr < self.min_rr:
            return self._wait(symbol, f"1h: reward/risk {rr:.2f}:1 is below {self.min_rr}:1 after spread")

        return Signal(
            symbol=symbol, timeframe="1h", signal_type=kind, confidence=0,
            entry_price=round(entry, 5), stop_loss=round(sl, 5),
            take_profit=round(tp, 5), risk_reward_ratio=round(rr, 2),
            reasons=[f"{kind}: pullback into {zone_name} zone, R:R {rr:.2f}:1"],
        )