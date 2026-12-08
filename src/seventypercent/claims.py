"""Prose guard: the build fails when the writing and the results disagree.

Four checks, each proved by a test that injects the failure (``tests/test_claims.py``).

1. FIGURE DRIFT. Every number quoted in README.md and FINDINGS.md is registered
   below against keys in ``results/*.json``. The current result is formatted and
   that exact string must appear in each file that quotes it.
2. DELETED CAVEATS. Sentences that limit a claim are registered as required.
3. OVERCLAIMS. Phrasings that claim more than the evidence carries may appear
   only inside a Markdown blockquote. Placeholders are never allowed.
4. SYNTHETIC RESULTS. FINDINGS.md may not quote a result whose provenance is
   ``synthetic``, and may not contain the simulation's renderings.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable

from . import results as res

SCANNED = (
    "README.md", "FINDINGS.md", "LITERATURE.md", "BLOCKERS.md", "CONTRIBUTING.md", "ROADMAP.md", "TRACKS.md",
    "reports/track2_longshot.md", "reports/track8_falsification.md", "reports/track9_fees.md", "reports/track10_liquidity.md",
    "reports/track11_makers.md",
    "reports/track12_worldcup.md",
    "reports/track13_momentum.md",
)
MINUS = "−"


def signed(d: int) -> Callable[[float], str]:
    return lambda v: (f"{v:+.{d}f}" if round(v, d) != 0 else f"{0:.{d}f}").replace("-", MINUS)


def fixed(d: int) -> Callable[[float], str]:
    return lambda v: f"{v:.{d}f}".replace("-", MINUS)


def pct(d: int = 0, sign: bool = False) -> Callable[[float], str]:
    return lambda v: (f"{v * 100:+.{d}f}%" if sign else f"{v * 100:.{d}f}%").replace("-", MINUS)


def interval(fmt: Callable[[float], str]) -> Callable[[float, float], str]:
    return lambda a, b: f"[{fmt(a)}, {fmt(b)}]"


def cents_ci(v: float, lo: float, hi: float) -> str:
    c = signed(1)
    return f"{c(v * 100)} cents [{c(lo * 100)}, {c(hi * 100)}]"


def points_ci(v: float, lo: float, hi: float) -> str:
    c = signed(1)
    return f"{c(v * 100)} points [{c(lo * 100)}, {c(hi * 100)}]"


def coef_ci(v: float, lo: float, hi: float) -> str:
    return f"{signed(2)(v)} {interval(signed(2))(lo, hi)}"


def integer(v: float) -> str:
    return f"{int(round(v)):,}"


def ratio(a: float, b: float) -> str:
    return f"{int(a)} of {int(b)}"


@dataclass(frozen=True)
class Figure:
    keys: tuple[str, ...]
    render: Callable[..., str]
    files: tuple[str, ...]
    label: str


RF = ("README.md", "FINDINGS.md")
F = ("FINDINGS.md",)
R = ("README.md",)

FIGURES: tuple[Figure, ...] = (
    # Finding 1
    Figure(("calibration.polymarket_ece",), fixed(3), RF, "Polymarket ECE"),
    Figure(("calibration.polymarket_ece_null_p95",), fixed(3), F, "Polymarket null ECE p95"),
    Figure(("calibration.polymarket_ece_p",), lambda v: f"p = {v:.2f}", RF, "Polymarket ECE p"),
    Figure(("calibration.polymarket_n",), integer, RF, "Polymarket markets"),
    Figure(("calibration.manifold_ece",), fixed(3), F, "Manifold ECE"),
    Figure(("calibration.manifold_ece_null_p95",), fixed(3), F, "Manifold null ECE p95"),
    Figure(("calibration.manifold_ece_p",), lambda v: f"p = {v:.4f}", RF, "Manifold ECE p"),
    Figure(("calibration.metaculus_ece_p",), lambda v: f"p = {v:.2f}", F, "Metaculus ECE p"),
    Figure(("falsification.polymarket_last_observation_ece_p",), lambda v: f"p = {v:.3f}", F, "Polymarket last-price p"),
    Figure(("falsification.polymarket_closed_180d_before_data_end_ece_p",), lambda v: f"p = {v:.3f}", F,
           "Polymarket early-close p"),
    Figure(("falsification.manifold_last_observation_ece_p",), lambda v: f"p = {v:.3f}", F, "Manifold last-price p"),
    Figure(("falsification.polymarket_ece_attacks_p_below_05", "falsification.polymarket_ece_attacks"),
           lambda a, b: f"{int(a)} of {int(b)}", RF, "Polymarket ECE attacks failed"),
    Figure(("falsification.manifold_ece_attacks_p_below_05", "falsification.manifold_ece_attacks"),
           lambda a, b: f"{int(a)} of {int(b)}", F, "Manifold ECE attacks failed"),
    Figure(("audit.fb_polymarket_resolved_share",), pct(1), F, "Polymarket resolved share"),
    Figure(("audit.fb_manifold_resolved_share",), pct(1), F, "Manifold resolved share"),
    Figure(("audit.fb_metaculus_resolved_share",), pct(1), F, "Metaculus resolved share"),
    Figure(("calibration.n_markets",), integer, F, "resolved markets"),
    # Finding 2
    Figure(("longshot.polymarket_b",), fixed(2), RF, "Polymarket slope"),
    Figure(("longshot.polymarket_b_ci_low", "longshot.polymarket_b_ci_high"), interval(fixed(2)), RF,
           "Polymarket slope CI"),
    Figure(("longshot.manifold_b",), fixed(2), RF, "Manifold slope"),
    Figure(("longshot.manifold_b_ci_low", "longshot.manifold_b_ci_high"), interval(fixed(2)), RF,
           "Manifold slope CI"),
    Figure(("longshot.polymarket_longshot_return",), lambda v: f"lost {abs(v) * 100:.0f}% per dollar", RF,
           "Polymarket longshot loss"),
    Figure(("longshot.polymarket_longshot_return_ci_low", "longshot.polymarket_longshot_return_ci_high"),
           interval(pct(0)), RF, "Polymarket longshot return CI"),
    Figure(("longshot.polymarket_longshot_n",), integer, F, "Polymarket longshot markets"),
    Figure(("longshot.polymarket_favourite_return",), pct(1, sign=True), F, "Polymarket favourite return"),
    Figure(("longshot.polymarket_favourite_return_ci_low", "longshot.polymarket_favourite_return_ci_high"),
           interval(pct(1, sign=True)), F, "Polymarket favourite return CI"),
    Figure(("longshot.metaculus_b",), lambda v: f"b = {v:.2f}", F, "Metaculus slope"),
    Figure(("longshot.metaculus_b_ci_low", "longshot.metaculus_b_ci_high"), interval(fixed(2)), F,
           "Metaculus slope CI"),
    Figure(("falsification.polymarket_attacks_b_above_1", "falsification.polymarket_attacks"), ratio, RF,
           "Polymarket attacks with b > 1"),
    Figure(("falsification.manifold_attacks_b_above_1", "falsification.manifold_attacks"), ratio, F,
           "Manifold attacks with b > 1"),
    Figure(("falsification.polymarket_attacks_ci_excludes_1", "falsification.polymarket_attacks"), ratio, F,
           "Polymarket attacks excluding 1"),
    Figure(("longshot.twap_kalshi_b",), fixed(2), F, "Kalshi TWAP slope"),
    Figure(("longshot.twap_kalshi_b_ci_low", "longshot.twap_kalshi_b_ci_high"), interval(fixed(2)), F,
           "Kalshi TWAP slope CI"),
    # Finding 3
    Figure(("horizon.all_within_n",), integer, F, "within-market count"),
    Figure(("horizon.all_within_brier_early",), fixed(3), F, "early Brier"),
    Figure(("horizon.all_within_brier_late",), fixed(3), F, "late Brier"),
    Figure(("horizon.all_within_diff",), signed(3), F, "within-market change"),
    Figure(("horizon.all_within_diff_ci_low", "horizon.all_within_diff_ci_high"), interval(signed(3)), F,
           "within-market change CI"),
    Figure(("horizon.all_within_share_moved_toward_outcome",), pct(1), F, "share moved toward outcome"),
    Figure(("horizon.all_7_to_30_days_b",), fixed(2), F, "slope 7 to 30 days"),
    Figure(("horizon.all_180_days_or_more_b",), fixed(2), F, "slope 180+ days"),
    Figure(("horizon.polymarket_180_days_or_more_b_ci_low", "horizon.polymarket_180_days_or_more_b_ci_high"),
           interval(fixed(2)), F, "Polymarket 180+ slope CI"),
    Figure(("audit.fb_resolution_date_after_data_end",), lambda v: f"{int(v)} markets", F,
           "scheduled resolution dates"),
    # Finding 4
    Figure(("venues.n_pairs",), integer, RF, "pairs"),
    Figure(("venues.h1_diff_ci_low", "venues.h1_diff_ci_high"), interval(signed(4)), F, "1h Brier gap CI"),
    Figure(("venues.leadlag_diff",), signed(3), F, "lead-lag difference"),
    Figure(("venues.leadlag_diff_ci_low", "venues.leadlag_diff_ci_high"), interval(signed(3)), F,
           "lead-lag CI"),
    Figure(("venues.leadlag_share_pairs_poly_leads",), pct(0), F, "share of pairs Polymarket led"),
    # Finding 5
    Figure(("experts.all_n",), integer, F, "expert questions"),
    Figure(("experts.all_diff",), signed(3), F, "raw expert gap"),
    Figure(("experts.all_diff_ci_low", "experts.all_diff_ci_high"), interval(signed(3)), F, "raw expert gap CI"),
    Figure(("experts.clean_diff",), signed(3), RF, "cleaned expert gap"),
    Figure(("experts.clean_diff_ci_low", "experts.clean_diff_ci_high"), interval(signed(3)), RF,
           "cleaned expert gap CI"),
    Figure(("experts.gap_share_from_flagged",), pct(0), F, "gap share from flagged"),
    # Finding 6
    Figure(("correlated.fav_won", "correlated.n_races"), lambda a, b: f"{int(a)} of {int(b)}", F,
           "favourites won"),
    Figure(("correlated.implied_upsets",), fixed(1), F, "implied upsets"),
    Figure(("correlated.slope_b",), lambda v: f"b = {v:.2f}", F, "race-by-race slope"),
    Figure(("correlated.indep_p_total_le",), lambda v: f"{v:.4f}", F, "independence p"),
    Figure(("correlated.rho0.3_p_split",), lambda v: f"p = {v:.3f}", F, "party split p at rho 0.3"),
    Figure(("correlated.n_heavy",), integer, RF, "heavy favourite races"),
    Figure(("correlated.heavy_implied",), fixed(1), RF, "heavy implied upsets"),
    Figure(("correlated.mid_implied",), fixed(1), F, "mid implied upsets"),
    Figure(("correlated.rho0.3_p_mid_le",), lambda v: f"p = {v:.3f}", F, "mid p at rho 0.3"),
    Figure(("correlated.y2018_fav_won", "correlated.y2018_n_races"), lambda a, b: f"{int(a)} of {int(b)}", F,
           "2018 favourites won"),
    Figure(("correlated.y2018_upsets", "correlated.y2018_implied_upsets"),
           lambda a, b: f"{int(a)} upsets where {b:.1f} were implied", RF, "2018 upsets against implied"),
    Figure(("correlated.y2018_indep_p_total_le",), lambda v: f"p = {v:.4f}", F, "2018 independence p"),
    Figure(("correlated.y2018_upsets_rep_fav", "correlated.y2018_implied_rep_fav"),
           lambda a, b: f"{int(a)} against Republican favourites ({b:.1f} implied)", F, "2018 Republican upsets"),
    Figure(("correlated.y2018_upsets_dem_fav", "correlated.y2018_implied_dem_fav"),
           lambda a, b: f"{int(a)} against Democratic favourites ({b:.1f} implied)", F, "2018 Democratic upsets"),
    Figure(("correlated.y2018_rho0.3_p_total_le",), lambda v: f"probability {v:.3f}", F, "2018 p at rho 0.3"),
    Figure(("correlated.y2018_slope_b",), lambda v: f"b = {v:.2f}", F, "2018 slope"),
    Figure(("correlated.y2018_nov4_upsets", "correlated.y2018_nov4_implied_upsets"),
           lambda a, b: f"{int(a)} upsets where {b:.1f} were implied", F, "2018 previous-day close"),
    Figure(("correlated.y2018_n_heavy", "correlated.y2018_heavy_implied"),
           lambda a, b: f"{int(a)} favourites at 90% or more, with {b:.1f} upsets implied", F, "2018 heavy"),
    Figure(("correlated.y2018_brier_538_classic", "correlated.y2018_brier_market"),
           lambda a, b: f"{a:.3f} against the market's {b:.3f}", F, "2018 Brier"),
    Figure(("correlated.y2018_market_minus_538_classic", "correlated.y2018_market_minus_538_classic_ci_low",
            "correlated.y2018_market_minus_538_classic_ci_high"),
           lambda v, lo, hi: f"{signed(3)(v)} {interval(signed(3))(lo, hi)}", F, "2018 market minus classic"),
    Figure(("correlated.y2018_market_minus_538_deluxe", "correlated.y2018_market_minus_538_deluxe_ci_low",
            "correlated.y2018_market_minus_538_deluxe_ci_high"),
           lambda v, lo, hi: f"{signed(3)(v)} {interval(signed(3))(lo, hi)}", F, "2018 market minus deluxe"),
    Figure(("correlated.y2016_fav_won", "correlated.y2016_n_races"), lambda a, b: f"{int(a)} of {int(b)}", F,
           "2016 favourites won"),
    Figure(("correlated.y2016_upsets", "correlated.y2016_implied_upsets"),
           lambda a, b: f"{int(a)} upsets where {b:.1f} were implied", F, "2016 upsets against implied"),
    Figure(("correlated.y2016_slope_b",), lambda v: f"b = {v:.2f}", F, "2016 slope"),
    Figure(("correlated.y2016_upsets_dem_fav", "correlated.y2016_implied_dem_fav", "correlated.y2016_indep_p_dem_ge"),
           lambda a, b, c: f"against Democratic favourites ({b:.1f} implied, p = {c:.4f} if independent)",
           F, "2016 Democratic upsets"),
    Figure(("correlated.y2016_rho0.3_p_dem_ge",), lambda v: f"probability {v:.3f}", F, "2016 p at rho 0.3"),
    Figure(("correlated.pi_n_races",), lambda v: f"{int(v)} races across 2016 and 2018", F, "PredictIt fee-test races"),
    Figure(("correlated.pi_favourite_none", "correlated.pi_favourite_none_ci_low", "correlated.pi_favourite_none_ci_high"),
           lambda v, lo, hi: f"{pct(1, True)(v)} {interval(pct(1, True))(lo, hi)}", F, "favourite return before fees"),
    Figure(("correlated.pi_favourite_both_fees", "correlated.pi_favourite_both_fees_ci_low",
            "correlated.pi_favourite_both_fees_ci_high"),
           lambda v, lo, hi: f"{pct(1, True)(v)} {interval(pct(1, True))(lo, hi)}", F, "favourite return after fees"),
    Figure(("correlated.pi2016_favourite_none",), lambda v: f"2016 lost ({pct(1, True)(v)})", F, "2016 return"),
    Figure(("correlated.pi2018_favourite_none",), lambda v: f"2018 won ({pct(1, True)(v)})", F, "2018 return"),
    Figure(("correlated.kalshi_all_n", "correlated.kalshi_all_taker", "correlated.kalshi_all_taker_ci_low",
            "correlated.kalshi_all_taker_ci_high"),
           lambda n, v, lo, hi: f"all {int(n)} of its 2026 favourites returned {pct(1, True)(v)} "
                                f"{interval(pct(1, True))(lo, hi)}", F, "Kalshi favourite return after fee"),
    Figure(("correlated.kalshi_heavy_breakeven_losses", "correlated.kalshi_heavy_implied_upsets"),
           lambda a, b: f"about {a:.1f} losses among them, against the\n{b:.1f} their prices implied", F,
           "Kalshi heavy break-even losses"),
    Figure(("correlated.y2018_returns_checked",), lambda v: f"all {int(v)} races", F, "2018 label check"),
    # Finding 7
    Figure(("audit.anthral_polymarket_multi_auc",), lambda v: f"AUC {v:.3f}", F, "defective column AUC"),
    Figure(("audit.anthral_kalshi_multi_auc",), lambda v: f"AUC {v:.3f}", F, "Kalshi column AUC"),
    # Finding 8
    Figure(("fees.fb_fade_longshot_return_none",), pct(1, True), RF, "fade-longshot gross return"),
    Figure(("fees.fb_fade_longshot_return_none_ci_low", "fees.fb_fade_longshot_return_none_ci_high"),
           interval(pct(1, True)), F, "fade-longshot gross CI"),
    Figure(("fees.fb_fade_longshot_return_kalshi_0.07",), pct(1, True), F, "fade-longshot return at 7%"),
    Figure(("fees.fb_fade_longshot_return_kalshi_0.07_ci_low", "fees.fb_fade_longshot_return_kalshi_0.07_ci_high"),
           interval(pct(1, True)), F, "fade-longshot return at 7% CI"),
    Figure(("fees.fb_fade_longshot_break_even_half_spread_none",), lambda v: f"{v * 100:.1f} cents", RF,
           "fade-longshot break-even half-spread"),
    Figure(("fees.ml_markets",), integer, F, "Marketlens markets"),
    Figure(("fees.ml_events",), lambda v: f"{int(v)} events", F, "Marketlens events"),
    Figure(("fees.ml_half_life_b", "fees.ml_half_life_b_ci_low", "fees.ml_half_life_b_ci_high"),
           lambda b, lo, hi: f"{b:.2f} [{lo:.2f}, {hi:.2f}]", F, "half-life slope"),
    Figure(("fees.ml_first_book_b", "fees.ml_first_book_b_ci_low", "fees.ml_first_book_b_ci_high"),
           lambda b, lo, hi: f"{b:.2f} [{lo:.2f}, {hi:.2f}]", F, "first-book slope"),
    Figure(("fees.ml_half_life_back_favourite_mid_none", "fees.ml_half_life_back_favourite_mid_none_ci_low",
            "fees.ml_half_life_back_favourite_mid_none_ci_high"),
           lambda v, lo, hi: f"{pct(1, True)(v)} {interval(pct(1, True))(lo, hi)}", F, "favourite at mid"),
    Figure(("fees.ml_half_life_back_favourite_executable_none",
            "fees.ml_half_life_back_favourite_executable_none_ci_low",
            "fees.ml_half_life_back_favourite_executable_none_ci_high"),
           lambda v, lo, hi: f"{pct(1, True)(v)} {interval(pct(1, True))(lo, hi)}", RF, "favourite at ask"),
    Figure(("fees.ml_first_book_back_favourite_executable_none",
            "fees.ml_first_book_back_favourite_executable_none_ci_low",
            "fees.ml_first_book_back_favourite_executable_none_ci_high"),
           lambda v, lo, hi: f"{pct(1, True)(v)} {interval(pct(1, True))(lo, hi)}", F, "favourite at first-book ask"),
    Figure(("fees.ml_half_life_back_longshot_executable_none",), lambda v: f"lost {abs(v) * 100:.0f}% per dollar",
           F, "longshots at ask"),
    Figure(("fees.ml_half_life_longshot_bid_at_most_1c",), pct(0), F, "longshot books on the price floor"),
    # Finding 9
    Figure(("liquidity.kalshi_300s_n",), integer, F, "Kalshi crypto windows"),
    Figure(("liquidity.kalshi_300s_within_asset_thin_minus_deep_excess_brier",
            "liquidity.kalshi_300s_within_asset_thin_minus_deep_excess_brier_ci_low",
            "liquidity.kalshi_300s_within_asset_thin_minus_deep_excess_brier_ci_high"),
           lambda v, lo, hi: f"{signed(3)(v)} {interval(signed(3))(lo, hi)}", F, "thin minus deep, 5 minutes"),
    Figure(("liquidity.comparisons_excluding_zero", "liquidity.comparisons"), ratio, RF, "liquidity comparisons"),
    Figure(("liquidity.kalshi_300s_n",), lambda v: f"{int(v):,} windows", R, "Kalshi crypto windows, README"),
    Figure(("liquidity.kalshi_300s_overall_b", "liquidity.kalshi_300s_overall_b_ci_low",
            "liquidity.kalshi_300s_overall_b_ci_high"), lambda b, lo, hi: f"{b:.2f} [{lo:.2f}, {hi:.2f}]", F,
           "Kalshi crypto slope 5 minutes out"),
    Figure(("liquidity.kalshi_300s_legacy_b", "liquidity.kalshi_300s_legacy_b_ci_low",
            "liquidity.kalshi_300s_legacy_b_ci_high"), lambda b, lo, hi: f"{b:.2f} [{lo:.2f}, {hi:.2f}]", F,
           "Kalshi crypto slope under the old label rule"),
    Figure(("liquidity.kalshi_label_agrees_with_final_mid",), pct(1), F, "label agrees with final book"),
    # Finding 10
    Figure(("makers.trades",), integer, RF, "Marketlens trades"),
    Figure(("makers.usd",), lambda v: f"${v / 1e6:.1f}M", F, "taker dollars"),
    Figure(("makers.share_at_touch",), pct(0), F, "trades at the touch"),
    Figure(("makers.all_spread_per_contract",), lambda v: f"{v * 100:.2f} cents", F, "spread captured"),
    Figure(("makers.all_maker_per_contract", "makers.all_maker_per_contract_ci_low",
            "makers.all_maker_per_contract_ci_high"), cents_ci, RF, "maker per contract"),
    Figure(("makers.all_taker_return", "makers.all_taker_return_ci_low", "makers.all_taker_return_ci_high"),
           lambda v, lo, hi: f"{pct(1, True)(v)} {interval(pct(1, True))(lo, hi)}", F, "taker return"),
    Figure(("makers.longshot_maker_per_trade", "makers.longshot_maker_per_trade_ci_low",
            "makers.longshot_maker_per_trade_ci_high"), cents_ci, RF, "maker per longshot trade"),
    Figure(("makers.longshot_maker_per_contract", "makers.longshot_maker_per_contract_ci_low",
            "makers.longshot_maker_per_contract_ci_high"), cents_ci, F, "maker per longshot contract"),
    Figure(("makers.longshot_taker_return", "makers.longshot_taker_return_ci_low",
            "makers.longshot_taker_return_ci_high"),
           lambda v, lo, hi: f"{pct(1, True)(v)} {interval(pct(1, True))(lo, hi)}", F, "longshot taker return"),
    Figure(("makers.world_cup_usd_share",), pct(0), F, "World Cup dollar share"),
    Figure(("makers.no_world_cup_all_maker_per_contract", "makers.no_world_cup_all_maker_per_contract_ci_low",
            "makers.no_world_cup_all_maker_per_contract_ci_high"), cents_ci, F, "maker without World Cup"),
    Figure(("makers.folder_bitcoin-5m-15m-hourly-2026-06-15_maker_per_contract", "makers.folder_bitcoin-5m-15m-hourly-2026-06-15_maker_per_contract_ci_low",
            "makers.folder_bitcoin-5m-15m-hourly-2026-06-15_maker_per_contract_ci_high"), cents_ci, F, "Bitcoin maker per contract"),
    Figure(("makers.folder_bitcoin-5m-15m-hourly-2026-06-15_maker_per_trade", "makers.folder_bitcoin-5m-15m-hourly-2026-06-15_maker_per_trade_ci_low",
            "makers.folder_bitcoin-5m-15m-hourly-2026-06-15_maker_per_trade_ci_high"), cents_ci, F, "Bitcoin maker per trade"),
    # Findings 11 and 12
    Figure(("worldcup.archive_draw_rate",), pct(1), RF, "archive draw rate"),
    Figure(("worldcup.knockout_level_scores", "worldcup.knockout_matches"), ratio, F, "level knockout scores"),
    Figure(("worldcup.group_draw_rate",), pct(1), RF, "group draw rate"),
    Figure(("worldcup.group_draw_implied",), pct(1), RF, "group draw priced"),
    Figure(("worldcup.group_draw_gap", "worldcup.group_draw_gap_ci_low", "worldcup.group_draw_gap_ci_high"),
           lambda v, lo, hi: f"{signed(3)(v)} {interval(signed(3))(lo, hi)}", F, "group draw gap"),
    Figure(("worldcup.predict_draw_implied",), pct(0), F, "Predict.fun draw price"),
    Figure(("worldcup.predict_draw_gap", "worldcup.predict_draw_gap_ci_low", "worldcup.predict_draw_gap_ci_high"),
           lambda v, lo, hi: f"{signed(3)(v)} {interval(signed(3))(lo, hi)}", F, "Predict.fun draw gap"),
    Figure(("worldcup.common_kalshi_brier",), fixed(3), RF, "Kalshi Brier, common matches"),
    Figure(("worldcup.common_polymarket_brier",), fixed(3), F, "Polymarket Brier, common matches"),
    Figure(("worldcup.common_consensus_brier",), fixed(3), F, "consensus Brier, common matches"),
    Figure(("worldcup.common_polymarket_minus_kalshi_brier", "worldcup.common_polymarket_minus_kalshi_brier_ci_low",
            "worldcup.common_polymarket_minus_kalshi_brier_ci_high"),
           lambda v, lo, hi: f"{signed(3)(v)} {interval(signed(3))(lo, hi)}", F, "Polymarket minus Kalshi"),
    Figure(("worldcup.common_kalshi_minus_predict_brier", "worldcup.common_kalshi_minus_predict_brier_ci_low",
            "worldcup.common_kalshi_minus_predict_brier_ci_high"),
           lambda v, lo, hi: f"{signed(3)(v)} {interval(signed(3))(lo, hi)}", F, "Kalshi minus Predict.fun"),
    Figure(("worldcup.common_kalshi_minus_42_brier", "worldcup.common_kalshi_minus_42_brier_ci_low",
            "worldcup.common_kalshi_minus_42_brier_ci_high"),
           lambda v, lo, hi: f"{signed(3)(v)} {interval(signed(3))(lo, hi)}", F, "Kalshi minus 42"),
    Figure(("worldcup.common_pairs_excluding_zero", "worldcup.common_pairs"), ratio, F, "venue pairs"),
    Figure(("worldcup.common_consensus_minus_best_brier", "worldcup.common_consensus_minus_best_brier_ci_low",
            "worldcup.common_consensus_minus_best_brier_ci_high"),
           lambda v, lo, hi: f"{signed(3)(v)} {interval(signed(3))(lo, hi)}", F, "consensus minus best"),
    Figure(("worldcup.kalshi_minus_polymarket_brier", "worldcup.kalshi_minus_polymarket_brier_ci_low",
            "worldcup.kalshi_minus_polymarket_brier_ci_high"),
           lambda v, lo, hi: f"{signed(3)(v)} {interval(signed(3))(lo, hi)}", F, "Kalshi minus Polymarket, 64"),
    Figure(("worldcup.kalshi_polymarket_matches",), lambda v: f"{int(v)} group matches", F, "Kalshi-Polymarket n"),
    Figure(("momentum.fb_markets_c", "momentum.fb_markets_c_ci_low", "momentum.fb_markets_c_ci_high"), coef_ci, R,
           "momentum c, README"),
    Figure(("momentum.fb_markets_c", "momentum.fb_markets_c_ci_low", "momentum.fb_markets_c_ci_high"), coef_ci, F, "momentum c, ForecastBench markets"),
    Figure(("momentum.ml_c", "momentum.ml_c_ci_low", "momentum.ml_c_ci_high"), coef_ci, F, "momentum c, Marketlens"),
    Figure(("momentum.fb_markets_n",), lambda v: f"{int(v):,} ForecastBench market pairs", F, "momentum FB pairs"),
    Figure(("momentum.ml_n",), lambda v: f"{int(v):,} Marketlens", F, "momentum ML pairs"),
    Figure(("momentum.fb_median_days",), lambda v: f"{v:.0f} days apart", F, "momentum gap days"),
    Figure(("momentum.fb_markets_mid_n",), lambda v: f"{int(v)} pairs", F, "momentum mid pairs"),
    Figure(("momentum.fb_markets_clusters",), lambda v: f"{int(v)} ForecastBench markets", F, "momentum FB markets"),
    Figure(("momentum.ml_clusters",), lambda v: f"{int(v)} Marketlens events", F, "momentum ML events"),
    Figure(("momentum.fb_markets_mid_gap", "momentum.fb_markets_mid_gap_ci_low", "momentum.fb_markets_mid_gap_ci_high"), points_ci, F, "momentum mid gap, FB markets"),
    Figure(("momentum.fb_manifold_mid_gap", "momentum.fb_manifold_mid_gap_ci_low", "momentum.fb_manifold_mid_gap_ci_high"), points_ci, F, "momentum mid gap, Manifold"),
    Figure(("momentum.fb_polymarket_mid_gap", "momentum.fb_polymarket_mid_gap_ci_low", "momentum.fb_polymarket_mid_gap_ci_high"), points_ci, F, "momentum mid gap, Polymarket"),
    Figure(("momentum.ml_mid_gap", "momentum.ml_mid_gap_ci_low", "momentum.ml_mid_gap_ci_high"), points_ci, F, "momentum mid gap, Marketlens"),
    Figure(("momentum.fb_metaculus_mid_gap", "momentum.fb_metaculus_mid_gap_ci_low", "momentum.fb_metaculus_mid_gap_ci_high"), points_ci, F, "momentum mid gap, Metaculus"),
    Figure(("momentum.kalshi_prereg_mid_gap", "momentum.kalshi_prereg_mid_gap_ci_low",
            "momentum.kalshi_prereg_mid_gap_ci_high"), points_ci, RF, "pre-registered Kalshi mid gap"),
    Figure(("momentum.kalshi_prereg_mid_n",), lambda v: f"{int(v):,} windows", RF, "pre-registered mid windows"),
    Figure(("momentum.kalshi_prereg_n",), lambda v: f"{int(v):,} Kalshi", F, "pre-registered windows"),
    Figure(("momentum.kalshi_prereg_c", "momentum.kalshi_prereg_c_ci_low", "momentum.kalshi_prereg_c_ci_high"),
           coef_ci, F, "pre-registered Kalshi c"),
)


@dataclass(frozen=True)
class Caveat:
    file: str
    phrase: str
    why: str


REQUIRED_CAVEATS: tuple[Caveat, ...] = (
    Caveat("FINDINGS.md", "Scope:", "every numbered finding carries its scope"),
    Caveat("FINDINGS.md", "Falsified if:", "every numbered finding says what would overturn it"),
    Caveat("FINDINGS.md", "LITERATURE.md", "findings must point at what was already known"),
    Caveat("FINDINGS.md", "resolved markets only", "only resolved markets are scored"),
    Caveat("FINDINGS.md", "upper bound on the superforecasters' edge", "the cleaning rule was chosen post hoc"),
    Caveat("FINDINGS.md", "Scope: three elections", "finding 6 is three elections on two venues"),
    Caveat("FINDINGS.md", "which flatter the buyer", "the fee test uses closing trades, not asks"),
    Caveat("FINDINGS.md", "one\ncycle's luck as much as an edge", "the Kalshi return is one cycle with no heavy upsets"),
    Caveat("FINDINGS.md", "does not settle the Manifold result", "finding 13's Kalshi test is another product"),
    Caveat("FINDINGS.md", "not evidence either way", "TWAP slopes are mechanically inflated"),
    Caveat("FINDINGS.md", "That is an inference, not a test", "finding 4's play-money explanation is untested"),
    Caveat("FINDINGS.md", "A maker resting at the bid", "finding 8 models takers only"),
    Caveat("FINDINGS.md", "can only rule out a gap larger than", "finding 9 is a null with limited power"),
    Caveat("FINDINGS.md", "the resting side of one fill, not a firm", "finding 10 cannot see who the maker was"),
    Caveat("FINDINGS.md", "flips sign with the weighting", "finding 10's Bitcoin result depends on weights"),
    Caveat("FINDINGS.md", "can never be draws", "finding 11 rests on the knockout labels"),
    Caveat("FINDINGS.md", "Scope: one tournament's group stage", "findings 11 and 12 are one tournament"),
    Caveat("FINDINGS.md", "six comparisons", "finding 12 runs several pairwise tests"),
    Caveat("FINDINGS.md", "it is a lead, not a result", "finding 13's mid-price cut was chosen after looking"),
    Caveat("FINDINGS.md", "Scope: two snapshots per question", "finding 13 sees no price path"),
    Caveat("README.md", "fragile", "the Polymarket calibration result fails some attacks"),
    Caveat("README.md", "Not trading advice", "research only"),
    Caveat("README.md", "Page and Clemen (2013)", "the horizon result is a replication"),
)


@dataclass(frozen=True)
class Overclaim:
    pattern: str
    reason: str
    blockquote_ok: bool = True


OVERCLAIMS: tuple[Overclaim, ...] = (
    Overclaim(r'superforecasters (beat|outperform(ed)?) the market(?!\.?"|\?)',
              "track 5's gap is not distinguishable from zero after cleaning"),
    Overclaim(r"\b(perfectly|well) calibrated\b(?! prices)", "calibration is only 'consistent with' at this n"),
    Overclaim(r"\bplay money (is|was) (less|worse)", "track 4 finds no gap on the same questions"),
    Overclaim(r"\b(we|this repo(sitory)?) (discovered|discovers|is the first)\b",
              "LITERATURE.md shows the core results were known"),
    Overclaim(r"\b(guaranteed|risk-free|free money|easy profit)\b", "no profitability is shown"),
    Overclaim(r"\bliquidity (does not|doesn't) matter\b", "finding 9 cannot rule out gaps under about 0.02"),
    Overclaim(r"\bmakers? (always )?(profit|win|earn the (longshot )?premium)\b",
              "finding 10: the resting side lost overall and its longshot gain depends on weighting"),
    Overclaim(r"\b(Kalshi|Polymarket) (is|was) (the )?most accurate\b",
              "finding 12: one tournament, and Kalshi and Polymarket are not distinguishable"),
    Overclaim(r"\b(prediction )?markets (do )?(underreact|have momentum)\b",
              "finding 13: the test set out finds no momentum; the mid-price cut is exploratory"),
    Overclaim(r"\bTODO\b|\bFIXME\b|YOUR-USERNAME|lorem ipsum", "placeholder", blockquote_ok=False),
)

#: Synthetic renderings that may not appear in FINDINGS.md.
SYNTHETIC_KEYS = ("twap_simulation.sim_b_twap", "twap_simulation.sim_b_twap_clipped_10_90")


@dataclass
class ClaimsResult:
    drift: list[str] = field(default_factory=list)
    missing_caveats: list[str] = field(default_factory=list)
    overclaims: list[str] = field(default_factory=list)
    not_citable: list[str] = field(default_factory=list)
    files_checked: list[str] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        return not (self.drift or self.missing_caveats or self.overclaims or self.not_citable)

    def render(self) -> str:
        lines = [f"claims check over {len(self.files_checked)} files, {len(FIGURES)} figures"]
        for label, items in (("DRIFT", self.drift), ("CAVEAT DELETED", self.missing_caveats),
                             ("OVERCLAIM", self.overclaims), ("NOT CITABLE", self.not_citable)):
            lines += [f"  {label:15s} {m}" for m in items]
        if self.ok:
            lines.append("  all clear")
        return "\n".join(lines)


def _outside_blockquotes(text: str) -> str:
    return "\n".join(line for line in text.splitlines() if not line.lstrip().startswith(">"))


def _load(results_dir: Path) -> dict[str, tuple[object, str]]:
    out = {}
    for path in sorted(Path(results_dir).glob("*.json")):
        d = json.loads(path.read_text())
        for k, v in d["values"].items():
            out[f"{d['track']}.{k}"] = (v, d["provenance"])
    return out


def check(root: Path | None = None) -> ClaimsResult:
    root = Path(root or res.ROOT)
    out = ClaimsResult()
    texts = {}
    for rel in SCANNED:
        p = root / rel
        if p.exists():
            texts[rel] = p.read_text()
            out.files_checked.append(rel)
    loaded = _load(root / "results")

    for fig in FIGURES:
        missing = [k for k in fig.keys if k not in loaded or loaded[k][0] is None]
        if missing:
            out.drift.append(f"{fig.label}: results missing {missing}; run the producing track")
            continue
        rendered = fig.render(*[loaded[k][0] for k in fig.keys])
        for rel in fig.files:
            if rel in texts and rendered not in texts[rel]:
                out.drift.append(f"{rel}: {fig.label} should read {rendered!r} per results/")
            if rel == "FINDINGS.md":
                for k in fig.keys:
                    if loaded[k][1] == "synthetic":
                        out.not_citable.append(f"FINDINGS.md cites {k} (synthetic)")

    for cav in REQUIRED_CAVEATS:
        if cav.file in texts and cav.phrase not in texts[cav.file]:
            out.missing_caveats.append(f"{cav.file}: {cav.phrase!r} ({cav.why})")

    for rel, text in texts.items():
        for oc in OVERCLAIMS:
            scope = _outside_blockquotes(text) if oc.blockquote_ok else text
            for m in re.finditer(oc.pattern, scope, flags=re.IGNORECASE):
                out.overclaims.append(f"{rel}: {m.group(0)!r} ({oc.reason})")

    if "FINDINGS.md" in texts:
        for k in SYNTHETIC_KEYS:
            if k in loaded and loaded[k][0] is not None:
                r = f"{loaded[k][0]:.2f}"
                if re.search(rf"(?<![\d.]){re.escape(r)}(?!\d)", texts["FINDINGS.md"]):
                    out.not_citable.append(f"FINDINGS.md quotes {r}, the synthetic result {k}")
    return out
