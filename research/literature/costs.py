"""Order-level base commission and separately supplied execution costs."""
from dataclasses import dataclass


@dataclass(frozen=True)
class CostScenario:
    per_share: float
    minimum: float
    max_fraction: float
    exchange_per_share: float = 0.0
    regulatory_per_share: float = 0.0
    regulatory_sale_notional: float = 0.0

    def order_cost(self, shares: int, price: float, side: str) -> float:
        if shares <= 0 or price <= 0 or side not in ("BUY", "SELL"):
            raise ValueError("invalid order")
        commission = min(max(self.minimum, self.per_share * shares),
                         self.max_fraction * shares * price)
        fees = (self.exchange_per_share + self.regulatory_per_share) * shares
        if side == "SELL":
            fees += self.regulatory_sale_notional * shares * price
        return commission + fees


FIXED = CostScenario(.005, 1, .01)
TIERED = CostScenario(.0035, .35, .01)


def bid_ask_fill(bid: float, ask: float, side: str, impact: float = 0) -> float:
    if bid <= 0 or ask < bid or impact < 0 or side not in ("BUY", "SELL"):
        raise ValueError("invalid quote")
    return ask + impact if side == "BUY" else bid - impact
