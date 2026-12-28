"""
AI Validator - veto filter only.
Returns YES or NO. Any error, timeout or unreadable reply counts as NO.
"""
import json
import os
import time
from dataclasses import dataclass
from typing import Optional

import anthropic


@dataclass
class AIValidationResult:
    approval: str  # "YES" or "NO"
    reason: str
    confidence: float
    processing_time: float = 0.0

    def to_json(self) -> dict:
        return {
            "approval": self.approval,
            "reason": self.reason,
            "confidence": self.confidence,
            "processing_time": round(self.processing_time, 2),
        }


def _no(reason: str, start: float) -> AIValidationResult:
    return AIValidationResult("NO", reason, 0.0, time.time() - start)


class AIValidator:
    def __init__(self, api_key: Optional[str] = None, timeout_seconds: float = 2.5,
                 model: str = "claude-haiku-5-5"):
        self.client = anthropic.Anthropic(
            api_key=api_key or os.getenv("ANTHROPIC_API_KEY"),
            timeout=timeout_seconds,
            max_retries=0,  # a slow reply means NO, so no retries
        )
        self.model = model
        self.timeout_seconds = timeout_seconds

    def validate_signal(self, symbol: str, signal_type: str, entry_price: float) -> AIValidationResult:
        start = time.time()
        direction = "BUY" if signal_type == "LONG" else "SELL"
        prompt = (
            "You are a Forex risk filter. Proposed trade: "
            f"{direction} {symbol} at {entry_price}. "
            "Answer NO only if you know of a high-impact event or news that makes this trade "
            "clearly dangerous in the next few hours. Otherwise answer YES. If unsure, answer NO. "
            'Reply with JSON only: {"approval": "YES" or "NO", "reason": "one short sentence", "confidence": 0-100}'
        )
        try:
            resp = self.client.messages.create(
                model=self.model,
                max_tokens=150,
                messages=[{"role": "user", "content": prompt}],
            )
            data = json.loads(resp.content[0].text.strip())
            approval = str(data.get("approval", "NO")).upper()
            if approval not in ("YES", "NO"):
                return _no("Unexpected AI answer, defaulting to NO", start)
            return AIValidationResult(
                approval=approval,
                reason=str(data.get("reason", "")),
                confidence=float(data.get("confidence", 0)),
                processing_time=time.time() - start,
            )
        except anthropic.APITimeoutError:
            return _no(f"Timed out after {self.timeout_seconds}s, defaulting to NO", start)
        except (json.JSONDecodeError, ValueError, KeyError, IndexError, TypeError):
            return _no("Could not read AI reply, defaulting to NO", start)
        except anthropic.APIError as e:
            return _no(f"API error, defaulting to NO: {e}", start)


class VetoLogger:
    """Records every AI decision so you can check later how often it says NO."""

    def __init__(self, log_file: str = "veto_log.json"):
        self.log_file = log_file
        self.vetoes = []

    def log_veto(self, symbol: str, signal_type: str, result: AIValidationResult):
        self.vetoes.append({
            "symbol": symbol,
            "signal_type": signal_type,
            **result.to_json(),
            "timestamp": time.time(),
        })

    def get_veto_rate(self) -> float:
        if not self.vetoes:
            return 0.0
        return 100 * sum(v["approval"] == "NO" for v in self.vetoes) / len(self.vetoes)