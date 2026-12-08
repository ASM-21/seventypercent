# seventypercent 0.7.0

Thirteen folk claims about prediction markets, tested on public resolved-market data, with a build that fails if
the prose and the results disagree. FINDINGS.md now opens with a verdict table, one row per claim.

## New in 0.7.0

- **A third election cycle (finding 6).** PredictIt's 2016 congressional prices on 29 Senate and House races,
  scored against the official returns. 2016 went the other way from 2018 and 2026: 10 upsets where 7.7 were
  implied, 9 of them against Democratic favourites. Which way a cycle misses follows the national swing.
- **Fees (finding 6).** Backing every PredictIt favourite at the eve-of-election close, 137 races across 2016
  and 2018, returned about nothing after PredictIt's 10% profit fee and 5% withdrawal fee. Its underconfidence is
  about as wide as its fees. Kalshi's 2026 favourites returned +2.9% after the taker fee, roughly what the upsets
  that never came were worth.
- **A check on the outcome labels.** FiveThirtyEight's 2018 outcomes agree with the official returns on all 106
  races both cover.

## Carried over from 0.6.0 (not released publicly)

- PredictIt's 2018 midterm prices on 108 races next to FiveThirtyEight's forecasts: favourites won more often than
  priced, and the market scored the same as FiveThirtyEight's classic model.
- Fifteen days of Kalshi crypto order books (5,621 windows): thin and deep books score the same, and the sample
  rules out gaps larger than about 0.02 in Brier score. A labelling rule that inflated the calibration slope was
  fixed, with the old rule shown alongside.
- The exploratory momentum lead was pre-registered and tested on Kalshi crypto windows. It did not replicate.
- Publishing metadata: CITATION.cff, `.zenodo.json`, PUBLISHING.md.

## Reproduce

```
pip install -e ".[dev]"
seventypercent all
pytest
```

Not trading advice. Independent personal work; see the README.
