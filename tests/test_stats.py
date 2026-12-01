"""The statistics, checked on cases with known answers."""

import itertools

import numpy as np
import pytest

from seventypercent import stats


def test_brier_of_certain_correct_forecasts_is_zero():
    assert stats.brier([0, 1, 1], [0, 1, 1]) == 0
    assert stats.brier([0.5, 0.5], [0, 1]) == 0.25


def test_poisson_binomial_matches_enumeration():
    probs = [0.1, 0.5, 0.7, 0.95]
    brute = np.zeros(5)
    for outcome in itertools.product([0, 1], repeat=4):
        pr = np.prod([q if o else 1 - q for q, o in zip(probs, outcome)])
        brute[sum(outcome)] += pr
    assert np.allclose(stats.poisson_binomial(probs), brute)


@pytest.mark.parametrize("b_true", [0.7, 1.0, 1.5])
def test_recalibration_recovers_a_known_slope(b_true):
    rng = np.random.default_rng(1)
    p = rng.uniform(0.03, 0.97, 40_000)
    true = 1 / (1 + np.exp(-b_true * stats.logit(p)))
    y = rng.random(len(p)) < true
    fit = stats.recalibration(p, y)
    assert fit.converged
    assert abs(fit.b - b_true) < 0.05
    assert abs(fit.a) < 0.05


def test_ece_of_calibrated_outcomes_is_small_but_positive():
    rng = np.random.default_rng(2)
    p = rng.uniform(0, 1, 2000)
    y = rng.random(2000) < p
    e = stats.ece(p, y)
    assert 0 < e < 0.04


def test_ci_brackets_the_middle():
    lo, hi = stats.ci(np.arange(1001))
    assert lo == pytest.approx(25) and hi == pytest.approx(975)
