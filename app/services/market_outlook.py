"""Market outlook overlay: illustrative bull, flat, and bear market scenarios.

Each scenario starts from the most recent actual balance and applies an
assumed annual market return to the years that follow, with the plan's
contributions added each year. Optionally the assumed return can be limited to
the first few years, after which the plan's own implied returns resume.
Results are estimates, not financial advice.
"""
from typing import Callable

# Assumed annual portfolio returns. Edit here to change the assumptions;
# they are returned to the UI and displayed next to the chart.
MARKET_OUTLOOK_SCENARIOS: dict[str, dict] = {
    "bull": {"label": "Bull Market", "return_pct": 0.12},
    "flat": {"label": "Flat Market", "return_pct": 0.0},
    "bear": {"label": "Bear Market", "return_pct": -0.05},
}

# Years after the anchor year that use the scenario return. None applies it
# through the end of the projection; a smaller number (for example 1) models a
# short-lived market move that then reverts to the plan's returns.
MARKET_OUTLOOK_SHOCK_YEARS: int | None = None


def _latest_actual_point(actual: list[dict]) -> tuple[int, float] | None:
    latest: tuple[int, float] | None = None
    for point in actual:
        year = int(point.get("year", 0))
        balance = float(point.get("balance", 0.0))
        if year <= 0 or balance <= 0:
            continue
        if latest is None or year > latest[0]:
            latest = (year, balance)
    return latest


def build_market_outlook(
    projected: list[dict],
    actual: list[dict],
    contribution_for_year: Callable[[int], float],
    scenarios: dict[str, dict] | None = None,
    shock_years: int | None = MARKET_OUTLOOK_SHOCK_YEARS,
) -> dict | None:
    """Build bull/flat/bear series anchored on the latest actual balance.

    Balances follow the projection engine's mid-year convention:
    ``end = (start + c / 2) * (1 + r) + c / 2`` where ``c`` is the year's
    contribution. When ``shock_years`` is set, later years use the return
    implied by the projection, so a scenario equal to the plan's own return
    reproduces it. When it is None the scenario return applies throughout.

    Returns None when there is no actual balance or no projected year after it.
    """
    scenarios = scenarios or MARKET_OUTLOOK_SCENARIOS
    anchor = _latest_actual_point(actual)
    if anchor is None:
        return None

    anchor_year, anchor_balance = anchor
    projected_by_year = {
        int(point.get("year", 0)): float(point.get("balance", 0.0))
        for point in projected
        if int(point.get("year", 0)) > 0
    }
    future_years = sorted(year for year in projected_by_year if year > anchor_year)
    if not future_years:
        return None

    # Return implied by the plan for each future year, given its contribution.
    plan_returns: dict[int, float] = {}
    for year in future_years:
        previous = projected_by_year.get(year - 1)
        contribution = max(float(contribution_for_year(year)), 0.0)
        if previous is None:
            plan_returns[year] = 0.0
            continue
        base = previous + contribution / 2.0
        plan_returns[year] = (projected_by_year[year] - contribution / 2.0) / base - 1.0 if base > 0 else 0.0

    output: dict[str, dict] = {}
    for key, config in scenarios.items():
        scenario_return = float(config["return_pct"])
        balance = anchor_balance
        series = [{"year": anchor_year, "balance": round(balance, 2)}]
        # A gap between the anchor and the first projected year uses the
        # scenario return as well; contributions for those years still count.
        for year in range(anchor_year + 1, future_years[-1] + 1):
            contribution = max(float(contribution_for_year(year)), 0.0)
            rate = (
                scenario_return
                if shock_years is None or year - anchor_year <= shock_years
                else plan_returns.get(year, 0.0)
            )
            balance = max((balance + contribution / 2.0) * (1.0 + rate) + contribution / 2.0, 0.0)
            series.append({"year": year, "balance": round(balance, 2)})

        output[key] = {
            "label": config["label"],
            "return_pct": scenario_return,
            "series": series,
        }

    return {
        "anchor_year": anchor_year,
        "anchor_balance": round(anchor_balance, 2),
        "shock_years": shock_years,
        "scenarios": output,
    }
