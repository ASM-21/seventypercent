# seventypercent 0.6.0

First public release. Thirteen folk claims about prediction markets, tested on public resolved-market data,
with a build that fails if the prose and the results disagree.

## New in 0.6.0

- **A second election cycle (finding 6).** PredictIt's 2018 midterm prices on 108 House and Senate races, next to
  FiveThirtyEight's final forecasts. Favourites won more often than priced again (13 upsets where 24.7 were
  implied), and this time the upsets split across the parties, so a national swing explains little. The market
  scored the same as FiveThirtyEight's classic model; the deluxe model beat it.
- **Five times the Kalshi crypto sample (finding 9).** Fifteen days of 15-minute windows instead of three
  (5,621 windows). Thin and deep books still score the same; the sample now rules out gaps larger than about
  0.02 in Brier score instead of 0.03.
- **A labelling fix (finding 9).** Earlier versions dropped windows that ended within 1 basis point of the strike,
  a selection on the outcome that pushed the calibration slope from 1.10 to 1.20. Outcomes now come from the next
  window's strike, and the old rule is kept alongside so the difference is visible.
- **A pre-registered test (finding 13).** The exploratory momentum lead was written down before any figure was
  computed and run on Kalshi crypto windows. It did not replicate.
- Publishing metadata: CITATION.cff with abstract and references, `.zenodo.json`, PUBLISHING.md.

## Reproduce

```
pip install -e ".[dev]"
seventypercent all
pytest
```

Not trading advice. Independent personal work; see the README.
