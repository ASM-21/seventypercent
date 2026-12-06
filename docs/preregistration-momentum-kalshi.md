# Pre-registration: finding 13's mid-range lead on a fresh sample

Written and committed before any momentum figure was computed on this sample. The git history of this file is
the record of that.

## Why

Finding 13 found no momentum in its test (the coefficient c on the last move). One exploratory cut, current
prices from 30% to 70%, showed markets that had risen resolving YES more often, relative to their price, than
markets that had fallen. That cut was picked after seeing the data, so it is a lead, not a result. This file
fixes the test before looking at a sample the lead was not drawn from.

## Sample

Kalshi's 15-minute crypto windows (BTC, ETH, SOL, XRP), all 15 days of prieslei's collection, October 9 to 23,
2026 (release v1.0, pinned by sha256). Outcome: the derived label of track 10 (settlement index above the
window's open price at the last reading before close; windows with no reading in the last 10 seconds or
finishing within 1 basis point of the strike are dropped). No window is dropped for any other reason.

## Prices

- p_before: the first two-sided midpoint at or after 675 seconds before close (a quarter of the window's life).
- p_now: the first two-sided midpoint at or after 450 seconds before close (half of its life).

The same fractions of life as finding 13's Marketlens sample.

## Tests, fixed in advance

1. Primary, the lead: among windows with 0.30 <= p_now < 0.70 and p_now != p_before, the mean of (y - p_now) for
   risers minus the same for fallers. The lead replicates if the 95% interval sits above zero. It fails if the
   interval includes zero or sits below it.
2. Secondary, the test of finding 13: c in logit P(y) = a + b logit(p_now) + c (logit(p_now) - logit(p_before)),
   prices clipped at 1% and 99%, on every pair.

Intervals: 2,000 bootstrap resamples of the 15-minute slot (the four assets share a close time and move together).
Seed 3. Nothing else is reported as a test of the lead; any other cut is labelled exploratory.
