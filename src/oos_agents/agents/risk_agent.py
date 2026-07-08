"""Deterministic compliance-risk rules kept separate from LLM generation."""

from oos_agents.models import OOSOrder, OrderStatus, RiskSummary


SEVERE_REASON_KEYWORDS = (
    "imminent hazard",
    "unsatisfactory",
    "denial of access",
    "intrastate out of service",
)


class RiskAgent:
    """Computes auditable risk signals from retrieved OOS orders."""

    name = "risk_agent"

    def summarize(self, orders: list[OOSOrder]) -> RiskSummary:
        if not orders:
            return RiskSummary(
                total_orders=0,
                active_orders=0,
                severe_reasons=[],
                latest_oos_date=None,
                risk_level="unknown",
                rationale=["No matching out-of-service orders were found."],
            )

        active_orders = [order for order in orders if order.status == OrderStatus.active]
        severe_reasons = sorted(
            {
                order.oos_reason
                for order in orders
                if any(keyword in order.oos_reason.lower() for keyword in SEVERE_REASON_KEYWORDS)
            }
        )
        latest_oos_date = max(order.oos_date for order in orders)

        rationale: list[str] = []
        if active_orders:
            rationale.append(f"{len(active_orders)} order(s) are currently active.")
        if severe_reasons:
            rationale.append("Severe reason categories are present.")
        if len(orders) >= 3:
            rationale.append("Repeated OOS history suggests elevated compliance attention.")

        if active_orders and severe_reasons:
            risk_level = "high"
        elif active_orders or severe_reasons or len(orders) >= 3:
            risk_level = "medium"
        else:
            risk_level = "low"

        if not rationale:
            rationale.append("Only inactive/non-severe historical orders were found.")

        dot_numbers = {order.dot_number for order in orders}
        return RiskSummary(
            dot_number=next(iter(dot_numbers)) if len(dot_numbers) == 1 else None,
            total_orders=len(orders),
            active_orders=len(active_orders),
            severe_reasons=severe_reasons,
            latest_oos_date=latest_oos_date,
            risk_level=risk_level,
            rationale=rationale,
        )
