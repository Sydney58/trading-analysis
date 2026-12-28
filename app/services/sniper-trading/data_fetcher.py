"""
Fetch forex candles from yfinance.
yfinance has no 4-hour interval, so 4h candles are built from 1h data.
Minute data (15m, 30m) is only available for the last 60 days.
"""
from typing import List

import yfinance as yf

from models import Candle


def _ticker(symbol: str) -> str:
    return symbol.replace("/", "").upper() + "=X"


def _flatten(df):
    if hasattr(df.columns, "nlevels") and df.columns.nlevels > 1:
        df.columns = df.columns.get_level_values(0)
    return df


def fetch_forex_data(symbol: str, timeframe: str = "1h", limit: int = 250) -> List[Candle]:
    """
    Args:
        symbol: e.g. "EUR/USD"
        timeframe: "15m", "30m", "1h", "4h" or "1d"
        limit: number of most recent candles to return
    Returns:
        List of Candle objects, oldest first. Empty list if no data.
    """
    ticker = _ticker(symbol)

    if timeframe == "4h":
        raw = yf.download(ticker, period="730d", interval="1h",
                          progress=False, auto_adjust=False)
        raw = _flatten(raw)
        if raw.empty:
            return []
        df = raw.resample("4h").agg({
            "Open": "first", "High": "max", "Low": "min",
            "Close": "last", "Volume": "sum",
        }).dropna()
    else:
        interval, period = {
            "15m": ("15m", "60d"),
            "30m": ("30m", "60d"),
            "1h": ("1h", "730d"),
            "1d": ("1d", "2y"),
        }[timeframe]
        df = yf.download(ticker, period=period, interval=interval,
                         progress=False, auto_adjust=False)
        df = _flatten(df)
        if df.empty:
            return []

    df = df.tail(limit)

    candles = []
    for ts, row in df.iterrows():
        candles.append(Candle(
            timestamp=ts.to_pydatetime(),
            open=float(row["Open"]),
            high=float(row["High"]),
            low=float(row["Low"]),
            close=float(row["Close"]),
            volume=float(row["Volume"]),
            timeframe=timeframe,
        ))
    return candles