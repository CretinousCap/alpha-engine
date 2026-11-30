"""Close-of-bar stop updates become eligible on the following bar."""
from dataclasses import dataclass


@dataclass
class TrailingStop:
    side: int
    multiplier: float
    extreme: float | None = None
    stop: float | None = None

    def update(self, high: float, low: float, atr: float) -> float:
        if self.side not in (-1, 1) or atr <= 0 or high < low or self.multiplier <= 0:
            raise ValueError("invalid stop input")
        value = high if self.side == 1 else low
        self.extreme = value if self.extreme is None else (
            max(self.extreme, value) if self.side == 1 else min(self.extreme, value))
        candidate = self.extreme - self.side * self.multiplier * atr
        self.stop = candidate if self.stop is None else (
            max(self.stop, candidate) if self.side == 1 else min(self.stop, candidate))
        return self.stop


def vwap_exit(side: int, close: float, vwap: float) -> bool:
    if side not in (-1, 1):
        raise ValueError("invalid direction")
    return side * (close - vwap) < 0


def time_exit(held_bars: int, limit: int) -> bool:
    if held_bars < 0 or limit <= 0:
        raise ValueError("invalid duration")
    return held_bars >= limit
