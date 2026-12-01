"""Track logic on constructed inputs, plus the headline results pinned."""

import numpy as np
import pandas as pd
import pytest

from seventypercent import results
from seventypercent.tracks import audit, correlated, experts, falsification, fees, liquidity

from .conftest import needs_data


def test_auc_basics():
    assert audit.auc(np.array([0.1, 0.2, 0.8, 0.9]), np.array([0, 0, 1, 1])) == 1.0
    assert audit.auc(np.array([0.9, 0.8, 0.2, 0.1]), np.array([0, 0, 1, 1])) == 0.0
    assert audit.auc(np.array([0.5, 0.5]), np.array([0, 1])) == 0.5


def test_lifetime_averages_inflate_the_slope_of_calibrated_prices():
    """The synthetic check behind finding 2's scope: calibrated prices, averaged, look longshot-biased."""
    sim = falsification.twap_simulation(n=5000, seed=3)
    assert abs(sim["b_first"] - 1) < 0.15
    assert sim["b_twap"] > 1.5


def test_question_families_ignore_numbers():
    assert falsification.family("Will BTC hit $100,000 in week 12?") == falsification.family(
        "Will BTC hit $95,500.5 in week 13?")


def test_the_settled_in_window_flag():
    m = pd.DataFrame({"p_sup": [0.999, 0.6, 0.001, 0.999], "p_mkt": [0.5, 0.5, 0.97, 0.3]})
    assert experts.flag(m, 0.005).tolist() == [True, False, False, True]


def test_no_shared_shock_reproduces_independent_upset_counts():
    rng = np.random.default_rng(0)
    p_dem = rng.uniform(0.05, 0.95, 300)
    fav_dem = p_dem > 0.5
    tot, _, _, _ = correlated.simulate(p_dem, fav_dem, rho=0.0, n_sim=4000)
    implied = np.minimum(p_dem, 1 - p_dem).sum()
    assert abs(tot.mean() - implied) < 0.5


def test_a_shared_shock_widens_the_spread_but_keeps_the_mean():
    rng = np.random.default_rng(0)
    p_dem = rng.uniform(0.05, 0.95, 300)
    fav_dem = p_dem > 0.5
    t0, _, _, _ = correlated.simulate(p_dem, fav_dem, rho=0.0, n_sim=4000)
    t3, _, _, _ = correlated.simulate(p_dem, fav_dem, rho=0.3, n_sim=4000)
    assert t3.std() > 1.5 * t0.std()
    assert abs(t3.mean() - t0.mean()) < 1.5


# Headlines pinned against the committed results, so a change that moves one is seen in review.
@pytest.mark.parametrize("key,lo,hi", [
    ("calibration.n_markets", 2279, 2279),
    ("calibration.polymarket_ece_p", 0.05, 1),
    ("calibration.manifold_ece_p", 0, 0.05),
    ("longshot.polymarket_b_ci_low", 1.0, 2),
    ("longshot.manifold_b_ci_low", 1.0, 2),
    ("longshot.metaculus_b", 0, 1),
    ("horizon.all_within_diff_ci_high", -1, 0),
    ("venues.leadlag_diff_ci_low", 0, 1),
    ("experts.clean_diff_ci_high", 0, 1),
    ("correlated.heavy_upsets", 0, 0),
    ("audit.fb_conflicting_outcomes", 0, 0),
    ("audit.anthral_polymarket_multi_auc", 0, 0.5),
    ("fees.fb_fade_longshot_return_none_ci_low", 0, 1),
    ("fees.ml_half_life_back_favourite_executable_none_ci_low", -1, 0),
    ("fees.ml_first_book_back_favourite_executable_none_ci_high", -1, 0),
    ("fees.ml_half_life_auc", 0.6, 1),
    ("liquidity.kalshi_300s_n", 1073, 1073),
    ("liquidity.comparisons_excluding_zero", 0, 0),
    ("liquidity.kalshi_label_agrees_with_final_mid", 0.99, 1),
])
def test_committed_headlines(key, lo, hi):
    assert lo <= results.value(key) <= hi


def test_synthetic_results_are_labelled():
    assert results.provenance("twap_simulation") == "synthetic"
    for t in ("calibration", "longshot", "horizon", "venues", "experts", "correlated", "audit", "falsification",
              "fees", "liquidity"):
        assert results.provenance(t) == "observed"


@needs_data
def test_sources_load_with_expected_sizes():
    from seventypercent.sources import forecastbench as fb, midterms, pairs

    assert len(fb.first_observation()) == 2279
    assert len(midterms.races()) == 457
    assert pairs.hourly()["pair_id"].nunique() == 147
    assert fb.check_outcomes_consistent() == 0
    from seventypercent.sources import marketlens

    assert len(marketlens.markets()) == 2278
    from seventypercent.sources import kalshi_crypto

    assert int(kalshi_crypto.outcomes()["usable"].sum()) == 1073


def test_fee_per_dollar_is_rate_times_one_minus_price():
    for q in (0.05, 0.5, 0.95):
        assert fees.fee(q, 0.07) / q == pytest.approx(0.07 * (1 - q))


def test_fair_bets_return_zero_before_costs_and_lose_after():
    q = np.full(1000, 0.2)
    pay = np.r_[np.ones(200), np.zeros(800)]
    assert fees.per_dollar(pay, q, 0).mean() == pytest.approx(0)
    assert fees.per_dollar(pay, q, 0.05).mean() < 0
    assert fees.break_even_half_spread(pay, q, 0) == 0.0


def test_break_even_half_spread_matches_the_edge():
    # NO bought at 0.90 that wins 92% of the time breaks even at 0.92, a 2-cent half-spread.
    q = np.full(100, 0.90)
    pay = np.r_[np.ones(92), np.zeros(8)]
    assert fees.break_even_half_spread(pay, q, 0) == pytest.approx(0.02, abs=1e-6)


def test_orientation_puts_the_cheap_side_first_and_flips_bid_and_ask():
    s = pd.DataFrame({"market_id": ["a", "b"], "cluster": ["x", "y"], "folder": ["f", "f"],
                      "midpoint": [0.1, 0.8], "best_bid": [0.08, 0.78], "best_ask": [0.12, 0.82],
                      "spread": [0.04, 0.04], "y": [0, 1]})
    o = fees.orient(s)
    assert o["mid"].tolist() == pytest.approx([0.1, 0.2])
    assert o["bid"].tolist() == pytest.approx([0.08, 0.18])
    assert o["ask"].tolist() == pytest.approx([0.12, 0.22])
    assert o["y"].tolist() == [0, 0]


def test_calibrated_prices_have_zero_excess_brier_on_average():
    rng = np.random.default_rng(1)
    p = rng.uniform(0.02, 0.98, 200_000)
    y = (rng.random(len(p)) < p).astype(float)
    assert abs(liquidity.measures(p, y)["excess_brier"]) < 0.002
    assert abs(liquidity.measures(p, y)["b"] - 1) < 0.03


def test_terciles_are_equal_sized_even_with_ties():
    t = liquidity.tercile(pd.Series([1.0] * 9))
    assert t.value_counts().tolist() == [3, 3, 3]
