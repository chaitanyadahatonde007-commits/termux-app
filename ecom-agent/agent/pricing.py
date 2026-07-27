"""Margin-safe price suggestions."""

from __future__ import annotations

from dataclasses import dataclass
from typing import List

from .guardrails import landed_cost, min_viable_price


@dataclass
class PriceSuggestion:
    floor: float
    suggested: float
    stretch: float
    landed: float
    margin_pct: float
    notes: List[str]


def _charm(price: float, ending: int | None) -> float:
    """Round up to the next number ending in `ending` (e.g. 499, 599)."""
    if not ending or ending < 0 or ending > 9:
        return round(price, 2)
    base = int(price)
    candidate = (base // 10) * 10 + ending
    if candidate < price:
        candidate += 10
    return float(candidate)


def suggest_price(cfg, unit_cost: float, competitor: float | None = None) -> PriceSuggestion:
    notes: List[str] = []

    landed = landed_cost(cfg, unit_cost)
    floor = min_viable_price(cfg, unit_cost)

    ending = cfg.pricing.get("charm_ending", 9)
    suggested = _charm(floor * 1.15, ending)
    stretch = _charm(floor * 1.45, ending)

    if competitor is not None:
        competitor = float(competitor)
        if competitor < floor:
            notes.append(
                f"Competitor sells at {competitor:.2f}, which is below your "
                f"floor of {floor:.2f}. You cannot win this on price. Either "
                f"cut sourcing cost or compete on something other than price."
            )
        elif competitor < suggested:
            suggested = _charm(max(floor, competitor * 0.97), ending)
            notes.append(
                f"Priced just under the competitor at {competitor:.2f}, "
                f"still above your floor."
            )
        else:
            notes.append(
                f"Competitor is at {competitor:.2f}; you have room above "
                f"your floor."
            )

    fee = float(cfg.pricing.get("payment_fee_pct", 0.0)) / 100.0
    net = suggested * (1 - fee) - landed
    margin_pct = (net / suggested * 100.0) if suggested else 0.0

    notes.append(
        f"Landed cost {landed:.2f} (unit {float(unit_cost):.2f} + shipping + packaging)."
    )
    notes.append(f"At {suggested:.2f} you keep about {net:.2f} per unit after fees.")

    return PriceSuggestion(
        floor=floor,
        suggested=suggested,
        stretch=stretch,
        landed=landed,
        margin_pct=round(margin_pct, 1),
        notes=notes,
    )
