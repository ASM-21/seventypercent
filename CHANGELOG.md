# Changelog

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
