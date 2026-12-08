"""Track logic on constructed inputs, plus the headline results pinned."""

import numpy as np
import pandas as pd
import pytest

from seventypercent import results
from seventypercent.tracks import audit, correlated, experts, falsification, fees, liquidity, makers, momentum, worldcup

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
    ("liquidity.kalshi_300s_n", 5621, 5621),
    ("liquidity.kalshi_300s_legacy_n", 5296, 5296),
    ("liquidity.kalshi_label_agrees_with_last_reading", 1, 1),
    ("liquidity.kalshi_300s_overall_b_ci_low", 1.0, 2),
    ("momentum.kalshi_prereg_mid_gap_ci_low", -1, 0),
    ("momentum.kalshi_prereg_mid_gap_ci_high", 0, 1),
    ("correlated.y2018_n_races", 108, 108),
    ("correlated.y2018_market_minus_538_classic_ci_low", -1, 0),
    ("correlated.y2018_market_minus_538_classic_ci_high", 0, 1),
    ("correlated.y2018_rho0.3_p_total_le", 0, 0.05),
    ("correlated.y2016_n_races", 29, 29),
    ("correlated.y2016_upsets_dem_fav", 9, 9),
    ("correlated.y2018_returns_disagree", 0, 0),
    ("correlated.pi_n_races", 137, 137),
    ("correlated.pi_favourite_both_fees_ci_low", -1, 0),
    ("correlated.pi_favourite_both_fees_ci_high", 0, 1),
    ("correlated.kalshi_all_taker_ci_low", 0, 1),
    ("liquidity.comparisons_excluding_zero", 0, 0),
    ("liquidity.kalshi_label_agrees_with_final_mid", 0.99, 1),
    ("makers.trades", 1_120_031, 1_120_031),
    ("worldcup.knockout_level_scores", 0, 0),
    ("worldcup.group_matches", 72, 72),
    ("worldcup.common_matches", 48, 48),
    ("worldcup.group_draw_gap_ci_low", -1, 0),
    ("worldcup.group_draw_gap_ci_high", 0, 1),
    ("worldcup.common_polymarket_minus_kalshi_brier_ci_low", -1, 0),
    ("worldcup.common_consensus_minus_best_brier_ci_low", -1, 0),
    ("momentum.fb_markets_c_ci_low", -1, 0),
    ("momentum.fb_markets_c_ci_high", 0, 1),
    ("momentum.ml_c_ci_low", -1, 0),
    ("momentum.ml_c_ci_high", 0, 1),
    ("momentum.ml_mid_gap_ci_low", -1, 0),
    ("momentum.fb_manifold_mid_gap_ci_low", 0, 1),
    ("makers.share_at_touch", 0.8, 1),
    ("makers.all_maker_per_contract_ci_high", -1, 0),
    ("makers.longshot_maker_per_trade_ci_low", 0, 1),
    ("makers.folder_bitcoin-5m-15m-hourly-2026-06-15_maker_per_contract", 0, 1),
    ("makers.folder_bitcoin-5m-15m-hourly-2026-06-15_maker_per_trade_ci_high", -1, 0),
])
def test_committed_headlines(key, lo, hi):
    assert lo <= results.value(key) <= hi


def test_synthetic_results_are_labelled():
    assert results.provenance("twap_simulation") == "synthetic"
    for t in ("calibration", "longshot", "horizon", "venues", "experts", "correlated", "audit", "falsification",
              "fees", "liquidity", "makers", "momentum", "worldcup"):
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

    o = kalshi_crypto.outcomes()
    assert int(o["usable"].sum()) == 5621
    assert int(o["legacy_usable"].sum()) == 5296
    assert (o.loc[o["label"] == "tie", "usable"] == 0).all()
    from seventypercent.sources import midterms2018

    r = midterms2018.races()
    assert len(r) == 108
    assert r["race"].is_unique
    assert r["p_dem"].between(0, 1).all()
    from seventypercent.sources import midterms2016

    r = midterms2016.races()
    assert len(r) == 29
    assert r["race"].is_unique
    assert r["p_dem"].between(0, 1).all()
    assert (midterms2016.check_2018()["y_dem_538"] == midterms2016.check_2018()["y_dem_returns"]).all()
    assert len(marketlens.trades()) == 1_120_031
    from seventypercent.sources import pmwatcher

    assert len(pmwatcher.games()) == 104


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


def test_replay_reports_the_book_standing_before_each_trade():
    from seventypercent.sources import marketlens as ml

    ev = pd.DataFrame([
        {"event_type": "snapshot", "t": 1, "price": np.nan, "size": np.nan, "side": None,
         "bids": '[{"price": 0.40, "size": 10}, {"price": 0.38, "size": 5}]',
         "asks": '[{"price": 0.45, "size": 7}]'},
        {"event_type": "trade", "t": 2, "price": 0.45, "size": 3.0, "side": "BUY", "bids": None, "asks": None},
        {"event_type": "delta", "t": 3, "price": 0.40, "size": 0.0, "side": "BUY", "bids": None, "asks": None},
        {"event_type": "delta", "t": 4, "price": 0.44, "size": 2.0, "side": "SELL", "bids": None, "asks": None},
        {"event_type": "trade", "t": 5, "price": 0.38, "size": 1.0, "side": "SELL", "bids": None, "asks": None},
    ])
    r = ml.replay(ev)
    assert r[["bid", "ask"]].values.tolist() == [[0.40, 0.45], [0.38, 0.44]]
    assert r["side"].tolist() == ["BUY", "SELL"]


def test_maker_earnings_split_into_spread_and_outcome():
    # A taker buys at 0.45 with the mid at 0.425 and the contract loses: the maker keeps 0.45,
    # 0.025 of it from the spread and 0.425 from the outcome.
    c, mid, pay = 0.45, 0.425, 0.0
    assert (c - mid) + (mid - pay) == pytest.approx(c - pay)
    t = pd.DataFrame({"size": [1.0, 3.0], "c": [0.45, 0.6], "payoff": [0.0, 1.0], "c_mid": [0.425, 0.58],
                      "two_sided": [True, True], "cluster": ["a", "b"]})
    v = {}
    makers.measures(t, makers.Boot(t["cluster"]), np.ones(2, bool), "x", v)
    assert v["x_maker_per_contract"] == pytest.approx((0.45 - 0.0 + 3 * (0.6 - 1.0)) / 4)
    assert v["x_spread_per_contract"] + v["x_outcome_per_contract"] == pytest.approx(v["x_maker_per_contract"])
    assert v["x_taker_return"] == pytest.approx(-(0.45 + 3 * -0.4) / (0.45 + 3 * 0.6))
    assert v["x_maker_per_trade"] == pytest.approx((0.45 - 0.4) / 2)


def test_momentum_fit_recovers_known_coefficients():
    rng = np.random.default_rng(0)
    n = 40_000
    before = rng.uniform(0.05, 0.95, n)
    now = np.clip(before + rng.normal(0, 0.1, n), 0.02, 0.98)
    x1 = np.log(now / (1 - now))
    x2 = x1 - np.log(before / (1 - before))
    y = (rng.uniform(size=n) < 1 / (1 + np.exp(-(0.2 + 1.3 * x1 + 0.5 * x2)))).astype(float)
    a, b, c = momentum.fit(now, before, y)
    assert (a, b, c) == pytest.approx((0.2, 1.3, 0.5), abs=0.08)


def test_momentum_gaps_on_a_toy_sample():
    now = np.array([0.35, 0.45, 0.55, 0.65])
    before = np.array([0.30, 0.50, 0.50, 0.70])
    y = np.array([1.0, 0.0, 1.0, 0.0])
    # Tenth 3: rose 0.35 -> y-p 0.65; tenth 4: fell 0.45 -> -0.45; no tenth has both.
    assert np.isnan(momentum.binned_gap(now, before, y))
    rose = ((1 - 0.35) + (1 - 0.55)) / 2
    fell = ((0 - 0.45) + (0 - 0.65)) / 2
    assert momentum.mid_gap(now, before, y) == pytest.approx(rose - fell)


def test_three_outcome_brier_and_log_loss():
    d = pd.DataFrame({"H": [1.0, 1 / 3], "D": [0.0, 1 / 3], "A": [0.0, 1 / 3], "y": ["H", "D"]})
    assert worldcup.brier(d).tolist() == pytest.approx([0.0, 2 / 3])
    assert worldcup.logloss(d).tolist() == pytest.approx([0.0, np.log(3)])


@needs_data
def test_closing_prices_are_normalised_and_knockouts_are_never_level():
    from seventypercent.sources import pmwatcher as pw

    c = pw.closing()
    assert np.allclose(c[["H", "D", "A"]].sum(axis=1), 1)
    g = pw.games()
    assert not g.loc[g["stage"] == "knockout", "level"].any()
    assert (g.loc[g["stage"] == "group", "y"] == "D").sum() == 20


def test_predictit_2018_symbols_map_to_races():
    from seventypercent.sources.midterms2018 import _race_from_symbol

    assert _race_from_symbol("NY22.2018") == "NY-22"
    assert _race_from_symbol("CA48.2018") == "CA-48"
    assert _race_from_symbol("PARTY.MNSEN.18") == "MN-S2"


def test_predictit_fee_returns_on_a_toy_sample():
    import pandas as pd

    from seventypercent.tracks.correlated import _fav_returns

    r = pd.DataFrame({"p_fav": [0.8, 0.8], "fav_won": [1, 0]})
    x = _fav_returns(r)
    assert x["favourite_none"].tolist() == pytest.approx([0.25, -1.0])
    # 10% of the 0.20 profit on a 0.80 contract, per dollar staked.
    assert x["favourite_profit_fee"][0] == pytest.approx(0.9 * 0.2 / 0.8)
    assert x["favourite_both_fees"][0] == pytest.approx((1 + 0.9 * 0.2 / 0.8) * 0.95 - 1)
    assert x["underdog_none"].tolist() == pytest.approx([-1.0, 4.0])
