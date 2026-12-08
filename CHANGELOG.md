# Changelog

## 0.7.0

- Track 6: a third cycle, PredictIt's 2016 congressional prices on 29 Senate and House races, scored against the
  MIT Election Data and Science Lab's official returns (two new pinned sources). 2016 went the other way: 10
  upsets where 7.7 were implied, 9 of them against Democratic favourites. FiveThirtyEight's 2018 outcomes agree
  with the official returns on all 106 races both cover.
- Track 6: fee-adjusted returns. Backing PredictIt's favourites (137 races, 2016 and 2018) returned about nothing
  after its 10% profit and 5% withdrawal fees; backing Kalshi's 2026 favourites returned +2.9% after the taker
  fee, about what the missing upsets were worth. Finding 6 retitled and rewritten.
- FINDINGS.md opens with a verdict table, one row per claim, linked to each finding.
- BLOCKERS.md: why 2020 and 2022 are not in finding 6 yet.

## 0.6.0

- Track 6: the 2018 midterms on PredictIt (108 races) and FiveThirtyEight's forecasts on the same races, two new
  pinned sources. Finding 6 now covers two cycles; the market matched FiveThirtyEight's classic model.
- Track 10: Kalshi crypto order books extended from 3 to 15 days (release v1.0 assets). Outcomes taken from the
  next window's strike; the old rule, which dropped windows within 1 basis point of the strike and inflated the
  slope, is reported alongside. Finding 9 updated.
- Track 13: finding 13's mid-price lead tested as pre-registered in docs/preregistration-momentum-kalshi.md on
  Kalshi crypto windows. It did not replicate.
- README in the house format (rule tested, verdict, independence note); CITATION.cff, .zenodo.json,
  PUBLISHING.md and release notes added. Claim count corrected to thirteen plus one data finding.

## 0.5.0

- Track 13: momentum. Outcome on current price and last move, on ForecastBench's 14-day pairs and Marketlens's
  Polymarket books. New finding 13: no momentum in the test set out; an exploratory mid-price cut shows risers
  beating fallers on Manifold, not on Polymarket's books. Lead-lag between venues recorded as a blocker.

## 0.4.0

- Track 12: the 2026 World Cup's closing prices on four venues (pm-watcher's archive, a seventh pinned source
  fetched at run time). New finding 11: the archive's "draws were overpriced" comes from scoring knockouts
  recorded after penalties; group-stage draws were priced right. New finding 12: Kalshi scored best on the
  same matches but is not distinguishable from Polymarket, and the venue average did not beat the best venue.

## 0.3.0

- Track 11: every recorded Polymarket fill (1.1 million) settled against its outcome and split into spread
  captured and what the outcome did to the resting order. New finding 10. The trade-level history files are
  pinned by sha256 and fetched in parallel.

## 0.2.0

- Track 9: track 2's bets re-priced at real bids, asks and a sweep of taker fees, on a fifth pinned source
  (Marketlens Polymarket order books). New finding 8: the longshot pattern is about as wide as the spread.
- Track 10: accuracy by order-book depth on one fixed Kalshi product (15-minute crypto windows), a sixth pinned
  source fetched at run time. New finding 9: no detectable gap between thin and deep books.

## 0.1.0

First version: eight tracks on four pinned public sources, a prose guard over 65 quoted figures, and tests.
