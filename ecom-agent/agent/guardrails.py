"""Guardrails: the part that stops the agent losing your money.

Every action that spends money or publishes something must pass through
`check_action`. The default posture is refuse.

This exists because of a real, documented failure mode. In Anthropic's
"Project Vend" an autonomous model running a real shop priced items below
cost, issued discounts to anyone who asked, and hallucinated a payment
account. Those are all things a hard-coded floor prevents.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import List


@dataclass
class Decision:
    allowed: bool
    reasons: List[str]
    needs_approval: bool = False

    def __bool__(self) -> bool:
        return self.allowed


def check_action(cfg, store, *, kind: str, cost: float = 0.0,
                 price: float | None = None, unit_cost: float | None = None) -> Decision:
    """Decide whether an action may proceed, be queued, or is refused."""
    reasons: List[str] = []
    allowed = True
    needs_approval = False

    cost = float(cost or 0.0)

    # 1. Hard spend cap. Cap of 0 means the agent can never spend.
    if cost > 0:
        cap = cfg.daily_spend_cap
        if cap <= 0:
            reasons.append(
                "daily_spend_cap is 0 - the agent is not permitted to spend money"
            )
            allowed = False
        else:
            already = store.spent_today()
            if already + cost > cap:
                reasons.append(
                    f"would exceed daily spend cap "
                    f"({already:.2f} + {cost:.2f} > {cap:.2f})"
                )
                allowed = False

    # 2. Never price below true cost. This is not negotiable and not
    #    overridable by config, because pricing below cost is never correct.
    if price is not None and unit_cost is not None:
        if price < unit_cost:
            reasons.append(
                f"price {price:.2f} is below unit cost {unit_cost:.2f}"
            )
            allowed = False
        else:
            floor = min_viable_price(cfg, unit_cost)
            if price < floor:
                reasons.append(
                    f"price {price:.2f} is below the minimum viable price "
                    f"{floor:.2f} for {cfg.business['min_margin_pct']}% margin"
                )
                allowed = False

    # 3. Human approval for anything that touches money or the public.
    if allowed and cfg.require_approval and kind in RISKY_KINDS:
        needs_approval = True
        reasons.append("requires your approval before it runs")

    if allowed and not reasons:
        reasons.append("ok")

    return Decision(allowed=allowed, reasons=reasons, needs_approval=needs_approval)


RISKY_KINDS = {"purchase", "publish", "ad_spend", "price_change", "email_send"}


def landed_cost(cfg, unit_cost: float) -> float:
    """Unit cost plus the fixed costs that get forgotten and eat the margin."""
    p = cfg.pricing
    return (
        float(unit_cost)
        + float(p.get("shipping_cost", 0.0))
        + float(p.get("packaging_cost", 0.0))
    )


def min_viable_price(cfg, unit_cost: float) -> float:
    """Lowest price that still clears min_margin_pct after fees.

    Margin is on the selling price. Payment fees scale with price, so we
    solve for price rather than just marking up.
    """
    base = landed_cost(cfg, unit_cost)
    margin = float(cfg.business.get("min_margin_pct", 35.0)) / 100.0
    fee = float(cfg.pricing.get("payment_fee_pct", 0.0)) / 100.0

    denom = 1.0 - margin - fee
    if denom <= 0:
        # Margin + fees >= 100%: impossible. Fall back to a plain 2x.
        return round(base * 2, 2)
    return round(base / denom, 2)
