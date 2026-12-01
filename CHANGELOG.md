# Changelog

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
