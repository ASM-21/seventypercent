# seventypercent

When a prediction market says 70%, does it happen 70% of the time? This repository tests fourteen folk claims about
prediction markets against public resolved-market data, tries to break each answer, and fails its own build if
the prose drifts from the numbers.

## What it finds

- Polymarket is close to calibrated: expected calibration error 0.017, inside what perfectly calibrated prices
  would show (p = 0.43, 1,573 markets). The result is fragile and fails 2 of 12 robustness attacks. Manifold is
  miscalibrated beyond noise (p = 0.0095).
- Longshots are overpriced on both. Calibration slope 1.14 [1.03, 1.27] on Polymarket, 1.34 [1.11, 1.64] on
  Manifold; buying every Polymarket market under 15% lost 47% per dollar [−73%, −16%] before fees. It survives
  13 of 13 attacks in direction.
- The pattern grows with horizon, as Page and Clemen (2013) found on InTrade.
- Real money and play money score the same on the same 147 questions; Polymarket moves first.
- The superforecasters' edge over the market in ForecastBench's July 2024 round shrinks to
  −0.026 [−0.056, +0.004] once five questions settled during a nine-day information gap are removed.
- Kalshi's 2026 midterm favourites at 90% or more never lost (375 races, 10.7 upsets implied). A shared
  national swing explains the party split, not that.
- The longshot pattern does not pay a taker. Fading Polymarket longshots earned +1.3% per dollar at quoted
  prices, gone once prices are 1.7 cents worse; on real order books, backing favourites at the ask returned
  +0.2% [−1.6%, +1.5%] before fees.
- Resting orders collected a little of the longshot premium: +2.0 cents [0.0, +3.3] per fill where the taker
  bought a longshot. Across all 1,120,031 Polymarket fills, weighted by size, the resting side lost
  −2.4 cents [−6.0, −1.2] per contract, mostly to takers in sports.
- A public World Cup archive's "draws were overpriced" (priced 28%, happened 19.2%) comes from scoring
  knockouts recorded after penalties. On the group stage draws happened 27.8% of the time, priced at 27.9%.
- On the same group matches Kalshi scored 0.394 in Brier score, best of four venues, but not distinguishably
  better than Polymarket, and the average of the venues did not beat it.
- No momentum in the test set out: once the current price is known, the last move adds nothing detectable
  (−0.01 [−0.30, +0.28] in log-odds over 14 days). An exploratory mid-price cut shows risers beating fallers on
  Manifold, not on Polymarket's order books.
- Thin Kalshi books are no less accurate than deep ones on the same 15-minute crypto question (0 of 7
  comparisons exclude zero); the sample rules out only gaps larger than about 0.03 in Brier score.
- Lifetime average prices manufacture an apparent longshot bias on their own, so slopes computed on them are
  not evidence. One public dataset's Polymarket average column is defective.

Full argument, scope and falsification criteria: [FINDINGS.md](FINDINGS.md). Prior work: [LITERATURE.md](LITERATURE.md).

## Why you can trust the numbers

- Every source is pinned by git commit and sha256 and fetched at run time (`seventypercent fetch`).
- Every figure in this README and FINDINGS.md is registered in `src/seventypercent/claims.py` against a key in
  `results/`. `seventypercent claims` fails if one moves, if a required caveat is deleted, or if a withdrawn
  claim reappears. Each of those checks is proved by a test that injects the failure.
- Track 7 audits the data before anything is scored; track 8 re-runs the headlines under 13 alternative choices;
  track 9 re-prices the bets at real bids, asks and fees; track 11 settles every recorded fill.
- Intervals resample whole markets, events or question pairs, never rows.
- Results computed on simulated data are labelled `synthetic` and the guard keeps them out of FINDINGS.md.

## Run it

```
pip install -e ".[dev]"
seventypercent all      # fetch, all thirteen tracks, then the prose guard
pytest
```

Two sources (the Polymarket and Manifold pairs, and the Kalshi crypto order books) are downloaded at run
time and never committed, because their data carries no licence of its own. Everything else is redistributable under its own licence; see [NOTICE](NOTICE).

## Tracks

| Track | Claim | Report |
|---|---|---|
| 1 | 70% means 70% | [track1_calibration](reports/track1_calibration.md) |
| 2 | Longshots are overpriced | [track2_longshot](reports/track2_longshot.md) |
| 3 | Accuracy and bias by horizon | [track3_horizon](reports/track3_horizon.md) |
| 4 | Real money vs play money | [track4_venues](reports/track4_venues.md) |
| 5 | Superforecasters vs the market | [track5_experts](reports/track5_experts.md) |
| 6 | Correlated election outcomes | [track6_correlated](reports/track6_correlated.md) |
| 7 | Data audit | [track7_audit](reports/track7_audit.md) |
| 8 | Trying to break tracks 1 and 2 | [track8_falsification](reports/track8_falsification.md) |
| 9 | Does the longshot pattern survive fees and spreads | [track9_fees](reports/track9_fees.md) |
| 10 | Are thin markets less accurate | [track10_liquidity](reports/track10_liquidity.md) |
| 11 | Who earns the longshot premium, makers or takers | [track11_makers](reports/track11_makers.md) |
| 12 | One World Cup on four venues: draws and accuracy | [track12_worldcup](reports/track12_worldcup.md) |
| 13 | Momentum: does the last move predict the outcome? | [track13_momentum](reports/track13_momentum.md) |

## Not trading advice

This is research on historical data. It opens no accounts and places no trades. Costs are modelled only as
taker fees and the best bid and ask. Nothing here says anyone could profit.

## Licence and citation

Code under Apache-2.0. Data stays under its own licence. Cite with [CITATION.cff](CITATION.cff).
