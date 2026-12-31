"""Tests for the bull/flat/bear market outlook overlay (synthetic data only)."""
import pytest

from app.services.market_outlook import build_market_outlook

CONTRIBUTION = 1_000.0


def _contribution(_year: int) -> float:
    return CONTRIBUTION


def _plan(start: float, rate: float, first_year: int, last_year: int) -> list[dict]:
    """Plan series using the engine's mid-year convention."""
    rows = []
    balance = start
    for year in range(first_year, last_year + 1):
        balance = (balance + CONTRIBUTION / 2) * (1 + rate) + CONTRIBUTION / 2
        rows.append({"year": year, "balance": round(balance, 2)})
    return rows


def test_returns_none_without_actual_balance():
    projected = _plan(10_000, 0.07, 2026, 2030)
    assert build_market_outlook(projected, [], _contribution) is None


def test_returns_none_when_anchor_is_last_projected_year():
    projected = _plan(10_000, 0.07, 2026, 2030)
    actual = [{"year": 2030, "balance": 50_000}]
    assert build_market_outlook(projected, actual, _contribution) is None


def test_anchors_on_latest_actual_year_and_orders_scenarios():
    projected = _plan(10_000, 0.07, 2026, 2032)
    actual = [{"year": 2025, "balance": 10_000}, {"year": 2027, "balance": 20_000}]

    outlook = build_market_outlook(projected, actual, _contribution)

    assert outlook["anchor_year"] == 2027
    assert outlook["anchor_balance"] == 20_000
    scenarios = outlook["scenarios"]
    for scenario in scenarios.values():
        assert scenario["series"][0] == {"year": 2027, "balance": 20_000}
        assert scenario["series"][-1]["year"] == 2032
    ends = {key: value["series"][-1]["balance"] for key, value in scenarios.items()}
    assert ends["bull"] > ends["flat"] > ends["bear"]


def test_flat_market_only_adds_contributions():
    projected = _plan(10_000, 0.07, 2026, 2028)
    actual = [{"year": 2025, "balance": 10_000}]

    flat = build_market_outlook(projected, actual, _contribution)["scenarios"]["flat"]["series"]

    assert flat[1] == {"year": 2026, "balance": 10_000 + CONTRIBUTION}
    assert flat[-1] == {"year": 2028, "balance": 10_000 + 3 * CONTRIBUTION}


def test_scenario_matching_plan_return_reproduces_projection():
    projected = _plan(10_000, 0.07, 2026, 2035)
    actual = [{"year": 2025, "balance": 10_000}]
    scenarios = {"plan": {"label": "Plan", "return_pct": 0.07}}

    series = build_market_outlook(projected, actual, _contribution, scenarios=scenarios)["scenarios"]["plan"]["series"]

    for point, plan_point in zip(series[1:], projected):
        assert point["year"] == plan_point["year"]
        assert point["balance"] == pytest.approx(plan_point["balance"], abs=0.1)


def test_shock_applies_only_to_configured_years():
    projected = _plan(10_000, 0.07, 2026, 2029)
    actual = [{"year": 2025, "balance": 10_000}]

    one_year = build_market_outlook(projected, actual, _contribution, shock_years=1)
    two_years = build_market_outlook(projected, actual, _contribution, shock_years=2)

    assert (
        two_years["scenarios"]["bear"]["series"][-1]["balance"]
        < one_year["scenarios"]["bear"]["series"][-1]["balance"]
    )
