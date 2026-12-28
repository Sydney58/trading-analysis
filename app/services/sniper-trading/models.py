"""
Data Models for Forex Trading System
"""

from dataclasses import dataclass, asdict, field
from typing import Optional, List
from datetime import datetime


@dataclass
class Candle:
    """OHLCV candle data"""
    timestamp: datetime
    open: float
    high: float
    low: float
    close: float
    volume: float
    timeframe: str = "1h"
    
    def to_dict(self):
        return {
            "timestamp": self.timestamp.isoformat(),
            "open": self.open,
            "high": self.high,
            "low": self.low,
            "close": self.close,
            "volume": self.volume,
            "timeframe": self.timeframe
        }


@dataclass
class TechnicalIndicators:
    """Technical analysis indicators"""
    rsi: Optional[float] = None
    macd: Optional[float] = None
    macd_signal: Optional[float] = None
    macd_histogram: Optional[float] = None
    ema_short: Optional[float] = None
    ema_long: Optional[float] = None
    sma_short: Optional[float] = None
    sma_long: Optional[float] = None
    atr: Optional[float] = None
    
    def to_dict(self):
        return asdict(self)


@dataclass
class Signal:
    """Trading signal with entry/exit levels"""
    symbol: str
    timeframe: str
    signal_type: str
    confidence: float
    entry_price: Optional[float] = None
    stop_loss: Optional[float] = None
    take_profit: Optional[float] = None
    risk_reward_ratio: Optional[float] = None
    reasons: List[str] = field(default_factory=list)
    indicators: Optional[TechnicalIndicators] = None
    timestamp: Optional[datetime] = field(default_factory=datetime.now)
    
    def to_dict(self):
        return {
            "symbol": self.symbol,
            "timeframe": self.timeframe,
            "signal_type": self.signal_type,
            "confidence": self.confidence,
            "entry_price": self.entry_price,
            "stop_loss": self.stop_loss,
            "take_profit": self.take_profit,
            "risk_reward_ratio": self.risk_reward_ratio,
            "reasons": self.reasons,
            "indicators": self.indicators.to_dict() if self.indicators else None,
            "timestamp": self.timestamp.isoformat() if self.timestamp else None
        }


@dataclass
class Trade:
    """Executed trade record"""
    symbol: str
    direction: str
    entry_price: float
    entry_time: datetime
    stop_loss: float
    take_profit: float
    quantity: float = 1.0
    status: str = "OPEN"
    exit_price: Optional[float] = None
    exit_time: Optional[datetime] = None
    pnl_pips: Optional[float] = None
    pnl_usd: Optional[float] = None
    
    def close_trade(self, exit_price: float, exit_time: datetime = None):
        self.exit_price = exit_price
        self.exit_time = exit_time or datetime.now()
        
        if self.direction == "BUY":
            self.pnl_pips = (exit_price - self.entry_price) * 10000
        else:
            self.pnl_pips = (self.entry_price - exit_price) * 10000
        
        self.pnl_usd = self.pnl_pips * 10 * self.quantity
        
        if abs(exit_price - self.take_profit) < 0.00001:
            self.status = "TP"
        elif abs(exit_price - self.stop_loss) < 0.00001:
            self.status = "SL"
        else:
            self.status = "CLOSED"
    
    def to_dict(self):
        return {
            "symbol": self.symbol,
            "direction": self.direction,
            "entry_price": self.entry_price,
            "entry_time": self.entry_time.isoformat(),
            "stop_loss": self.stop_loss,
            "take_profit": self.take_profit,
            "quantity": self.quantity,
            "status": self.status,
            "exit_price": self.exit_price,
            "exit_time": self.exit_time.isoformat() if self.exit_time else None,
            "pnl_pips": self.pnl_pips,
            "pnl_usd": self.pnl_usd
        }