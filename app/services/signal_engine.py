"""
Signal Engine - Price Action Framework
Generates trading signals using 3-Step Price Action Strategy

Framework:
Step 1: Validate trend using higher highs/lows (uptrend) or lower lows/highs (downtrend)
Step 2: Identify supply/demand zones WITHIN the trend
Step 3: Only enter from those zones with minimum 2.5:1 risk:reward ratio

NO INDICATORS - Pure price structure validation
"""

from typing import List, Tuple, Optional
from datetime import datetime
from app.models import Candle, TechnicalIndicators, Signal
from app.config import Config

MIN_RR_RATIO = 2.5


class SignalEngine:
    """
    Price Action Trading System (3-Step Framework)
    - NO indicators (RSI, MACD, etc.)
    - Pure price structure validation
    - Trend-aligned entries only
    - Minimum 2.5:1 risk:reward requirement
    """

    def __init__(self):
        print("SignalEngine initialized - Price Action Framework (3-Step)")

    def generate_signal(
        self,
        candles: List[Candle],
        indicators: TechnicalIndicators,
        symbol: str,
        timeframe: str
    ) -> Signal:
        """
        Generate signal using 3-step price action framework

        Args:
            candles: List of Candle objects (need at least 50 for swing analysis)
            indicators: TechnicalIndicators (not used in this framework)
            symbol: Trading pair
            timeframe: Timeframe

        Returns:
            Signal object with LONG/SHORT/WAIT
        """

        if len(candles) < 50:
            raise ValueError("Need at least 50 candles for swing validation")

        latest_candle = candles[-1]
        print(f"\n📊 Analyzing {symbol} {timeframe}...")

        # STEP 1: Validate Trend
        trend, swing_high, swing_low, reasons = self._validate_trend(candles)
        print(f"Trend: {trend}")

        if trend == "WAIT":
            return Signal(
                symbol=symbol,
                timeframe=timeframe,
                timestamp=datetime.now(),
                signal_type="WAIT",
                confidence=0.0,
                indicators=indicators,
                reasons=["No validated trend yet"],
                entry_price=latest_candle.close,
                stop_loss=None,
                take_profit=None,
                risk_reward_ratio=None
            )

        # STEP 2: Find Supply/Demand Zones
        zones = self._identify_zones(candles, trend)
        print(f"Found {len(zones)} potential zones")

        if not zones:
            return Signal(
                symbol=symbol,
                timeframe=timeframe,
                timestamp=datetime.now(),
                signal_type="WAIT",
                confidence=0.0,
                indicators=indicators,
                reasons=["No supply/demand zones found"],
                entry_price=latest_candle.close,
                stop_loss=None,
                take_profit=None,
                risk_reward_ratio=None
            )

        # STEP 3: Check if price is in a zone NOW with valid R:R
        entry_signal, entry_zone, stop_loss, take_profit, rr_ratio, entry_reason = self._check_zone_entry(
            latest_candle,
            zones,
            trend,
            swing_high,
            swing_low
        )

        if entry_signal == "WAIT":
            print("Price not in zone or R:R too low")
            return Signal(
                symbol=symbol,
                timeframe=timeframe,
                timestamp=datetime.now(),
                signal_type="WAIT",
                confidence=0.0,
                indicators=indicators,
                reasons=[entry_reason],
                entry_price=latest_candle.close,
                stop_loss=None,
                take_profit=None,
                risk_reward_ratio=None
            )

        # ✅ ALL CHECKS PASSED - Generate LONG or SHORT signal
        confidence = min(0.95, 0.70 + (rr_ratio - MIN_RR_RATIO) * 0.1)
        reasons = reasons + [entry_reason]

        signal = Signal(
            symbol=symbol,
            timeframe=timeframe,
            timestamp=datetime.now(),
            signal_type=entry_signal,
            confidence=round(confidence, 2),
            indicators=indicators,
            reasons=reasons,
            entry_price=latest_candle.close,
            stop_loss=round(stop_loss, 5),
            take_profit=round(take_profit, 5),
            risk_reward_ratio=round(rr_ratio, 2)
        )

        print(f"✅ SIGNAL: {entry_signal} @ {latest_candle.close} | R:R = {rr_ratio:.2f}:1 | Confidence = {confidence}")

        return signal

    def _validate_trend(self, candles: List[Candle]) -> Tuple[str, float, float, List[str]]:
        """
        STEP 1: Validate Trend

        Rules:
        - Uptrend: Higher High AND Higher Low confirmed (price breaks prev high after lower low)
        - Downtrend: Lower Low AND Lower High confirmed (price breaks prev low after higher high)
        """

        if len(candles) < 20:
            return "WAIT", 0, 0, ["Need more data"]

        closes = [c.close for c in candles[-20:]]
        highs = [c.high for c in candles[-20:]]
        lows = [c.low for c in candles[-20:]]

        # Find recent swing highs and lows
        swing_high = max(highs[-15:])
        swing_low = min(lows[-15:])

        swing_high_idx = highs[-15:].index(swing_high)
        swing_low_idx = lows[-15:].index(swing_low)

        latest_close = closes[-1]
        reasons = []

        # Check if we have a validated uptrend
        if swing_high_idx > swing_low_idx:
            # High came after low - potential uptrend
            if latest_close > swing_high:
                # Price broke previous high - UPTREND VALIDATED
                reasons.append(f"✅ Uptrend validated: price {latest_close:.5f} > swing high {swing_high:.5f}")
                return "LONG", swing_high, swing_low, reasons

        # Check if we have a validated downtrend
        if swing_low_idx > swing_high_idx:
            # Low came after high - potential downtrend
            if latest_close < swing_low:
                # Price broke previous low - DOWNTREND VALIDATED
                reasons.append(f"✅ Downtrend validated: price {latest_close:.5f} < swing low {swing_low:.5f}")
                return "SHORT", swing_high, swing_low, reasons

        # No validated trend yet
        reasons.append(f"No validated trend yet (high={swing_high:.5f}, low={swing_low:.5f}, price={latest_close:.5f})")
        return "WAIT", swing_high, swing_low, reasons

    def _identify_zones(self, candles: List[Candle], trend: str) -> List[dict]:
        """
        STEP 2: Identify Supply/Demand Zones

        In UPTREND: Find demand zones (consolidation before impulse up)
        In DOWNTREND: Find supply zones (consolidation before impulse down)
        """

        zones = []

        if trend == "LONG":
            # Look for demand zones (consolidation before upward impulse)
            for i in range(len(candles) - 20, len(candles) - 5):
                candle = candles[i]
                next_candle = candles[i + 1] if i + 1 < len(candles) else None

                if next_candle and next_candle.close > candle.high:
                    # Impulse move found - previous candle is a demand zone
                    zones.append({
                        'type': 'demand',
                        'low': candle.low,
                        'high': candle.high,
                        'idx': i
                    })

        elif trend == "SHORT":
            # Look for supply zones (consolidation before downward impulse)
            for i in range(len(candles) - 20, len(candles) - 5):
                candle = candles[i]
                next_candle = candles[i + 1] if i + 1 < len(candles) else None

                if next_candle and next_candle.close < candle.low:
                    # Impulse move found - previous candle is a supply zone
                    zones.append({
                        'type': 'supply',
                        'low': candle.low,
                        'high': candle.high,
                        'idx': i
                    })

        return zones

    def _check_zone_entry(
        self,
        latest_candle: Candle,
        zones: List[dict],
        trend: str,
        swing_high: float,
        swing_low: float
    ) -> Tuple[str, Optional[dict], float, float, float, str]:
        """
        STEP 3: Check if price is in a zone NOW + validate R:R >= 2.5:1
        """

        current_price = latest_candle.close

        for zone in zones:
            # Check if price is currently IN the zone
            if zone['low'] <= current_price <= zone['high']:

                if trend == "LONG":
                    # In demand zone - set up LONG trade
                    stop_loss = zone['low'] - 0.00050  # Just below demand zone
                    take_profit = swing_high  # Target previous swing high

                    risk = current_price - stop_loss
                    reward = take_profit - current_price
                    rr_ratio = reward / risk if risk > 0 else 0

                    if rr_ratio >= MIN_RR_RATIO:
                        reason = f"💚 LONG from demand zone | R:R = {rr_ratio:.2f}:1"
                        return "LONG", zone, stop_loss, take_profit, rr_ratio, reason
                    else:
                        reason = f"⏳ Demand zone found but R:R too low ({rr_ratio:.2f}:1 < {MIN_RR_RATIO}:1)"
                        return "WAIT", zone, stop_loss, take_profit, rr_ratio, reason

                elif trend == "SHORT":
                    # In supply zone - set up SHORT trade
                    stop_loss = zone['high'] + 0.00050  # Just above supply zone
                    take_profit = swing_low  # Target previous swing low

                    risk = stop_loss - current_price
                    reward = current_price - take_profit
                    rr_ratio = reward / risk if risk > 0 else 0

                    if rr_ratio >= MIN_RR_RATIO:
                        reason = f"🔴 SHORT from supply zone | R:R = {rr_ratio:.2f}:1"
                        return "SHORT", zone, stop_loss, take_profit, rr_ratio, reason
                    else:
                        reason = f"⏳ Supply zone found but R:R too low ({rr_ratio:.2f}:1 < {MIN_RR_RATIO}:1)"
                        return "WAIT", zone, stop_loss, take_profit, rr_ratio, reason

        # Price not in any zone
        return "WAIT", None, 0, 0, 0, "Price not in zone - waiting for retracement"


# Create global instance
engine = SignalEngine()