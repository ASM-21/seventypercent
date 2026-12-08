# Findings

Thirteen folk claims about prediction markets, tested against public resolved-market data, and one finding
about the data itself (finding 7). Each finding states its
scope and what would overturn it. Every number here is recomputed from `results/` by `seventypercent claims`,
which fails the build if the prose and the results disagree. What the literature already knew is in
[LITERATURE.md](LITERATURE.md); most of what follows is a replication on newer data, not a discovery.

Data: ForecastBench's market questions (Polymarket, Manifold, Metaculus, INFER; 2,279 resolved markets, prices
dated July 2024 to November 2026), Anthral's Kalshi and Metaculus lifetime averages, 147 questions listed on
both Polymarket and Manifold, Kalshi's election-day prices on the 2026 midterms, PredictIt's prices for the 2016
and 2018 congressional races with FiveThirtyEight's 2018 forecasts and MEDSL's official returns, Marketlens's Polymarket
order books with real bids and asks, fifteen days of Kalshi's 15-minute crypto order books, and pm-watcher's closing prices for the
2026 World Cup on four venues. Sources, licences and pins
are in [NOTICE](NOTICE) and `src/seventypercent/registry.py`.

## Verdicts at a glance

| # | Claim | Verdict | In one line |
|---:|---|---|---|
| [1](#1-when-polymarket-says-70-it-happens-70-of-the-time-mostly-holds-and-it-is-fragile) | "When Polymarket says 70%, it happens 70% of the time" | Holds, fragile | Close overall; some reasonable re-cuts of the data break it |
| [2](#2-longshots-are-overpriced-holds-on-both-polymarket-and-manifold-not-on-metaculus) | "Longshots are overpriced" | Holds on two venues | Polymarket and Manifold yes, Metaculus no |
| [3](#3-the-further-out-the-worse-prices-sharpen-as-resolution-nears-and-longshot-overpricing-grows-with-horizon) | "The further out, the worse" | Holds | A replication of Page and Clemen (2013) |
| [4](#4-real-money-beats-play-money-not-on-the-same-question) | "Real money beats play money" | Fails | Not on the same question |
| [5](#5-superforecasters-beat-the-market-not-shown-here) | "Superforecasters beat the market" | Not shown | The gap shrinks into noise once questions settled in the gap are removed |
| [6](#6-election-markets-were-underconfident-in-2026-yes-and-in-2018-but-2016-went-the-other-way-a-shared-swing-explains-part-of-it-and-on-predictit-the-edge-fits-inside-the-fees) | "Election markets were underconfident in 2026" | Narrower | True in 2026 and 2018, reversed in 2016; PredictIt's gap fits inside its fees |
| [7](#7-two-of-the-public-datasets-have-defects-worth-knowing-about) | (About the data) | Defects found | One lifetime-average column ranks losers above winners |
| [8](#8-you-can-make-money-fading-longshots-not-after-the-spread) | "You can make money fading longshots" | Fails | Not after the spread |
| [9](#9-thin-markets-are-less-accurate-not-detectably-when-the-question-is-held-fixed) | "Thin markets are less accurate" | Not detected | No gap when the question is held fixed |
| [10](#10-market-makers-collect-the-longshot-premium-on-longshot-fills-a-little-across-all-fills-the-resting-side-lost) | "Market makers collect the longshot premium" | Narrower | A little on longshot fills; the resting side lost overall |
| [11](#11-draws-were-overpriced-at-the-2026-world-cup-no-knockouts-were-scored-as-if-they-could-not-be-drawn) | "Draws were overpriced at the 2026 World Cup" | Fails | An artefact of how knockouts were scored |
| [12](#12-the-biggest-venue-is-the-most-accurate-and-averaging-venues-beats-any-one-neither-on-one-world-cup) | "The biggest venue is the most accurate; averaging beats any one" | Not shown | Neither, on one World Cup |
| [13](#13-prices-underreact-a-market-that-just-rose-keeps-rising-not-in-the-test-set-out-and-the-one-lead-failed-a-pre-registered-test) | "Prices underreact" | Fails | The one lead failed a pre-registered test |

## 1. "When Polymarket says 70%, it happens 70% of the time." Mostly holds, and it is fragile.

Scored at each market's first observed price, Polymarket's expected calibration error is 0.017 against 0.025
for the 95th percentile of what perfectly calibrated prices would show at the same sample size (p = 0.43, 1,573
markets). Manifold's is 0.072 against 0.061 (p = 0.0095, 385 markets), so Manifold is miscalibrated beyond
noise. Metaculus's community forecast passes (p = 0.85).

Track 8 re-ran the test under 12 alternative choices. Polymarket fails 2 of 12: scored at each market's last
observed price (p = 0.008) and restricted to markets due to close at least 180 days before the data ends
(p = 0.038). Manifold fails 8 of 12, and passes when scored at the last observed price (p = 0.617), so its
problem sits in early prices.

Scope: resolved markets only. 76.5% of the Polymarket markets ForecastBench sampled have resolved, 47.2% of
Manifold's and 32.2% of Metaculus's; the unresolved ones are mostly long-dated.

Falsified if: the same test on all of a platform's markets, resolved and closed, puts Polymarket's ECE above the
null 95th percentile at the first observed price.

## 2. "Longshots are overpriced." Holds on both Polymarket and Manifold, not on Metaculus.

The calibration slope b (above 1 means prices sit too close to 50%) is 1.14 [1.03, 1.27] on Polymarket and
1.34 [1.11, 1.64] on Manifold, market bootstrap. In money terms, buying YES on every Polymarket market under 15%
at its first price lost 47% per dollar [−73%, −16%] before fees, across 854 markets. Buying favourites over 85%
returned +1.6% [−2.9%, +5.5%], which fees and spread would erase. Metaculus's community forecast goes the other
way: b = 0.75 [0.57, 1.02], mildly overconfident.

The slope stays above 1 in 13 of 13 attacks on both venues (clipping, bins, observation unit, question
families, extremes removed, time split, resolution selection) and its interval excludes 1 in 11 of 13. The two
that include 1 are the later half of the sample and markets due to close long before the data ends.

Scope: point-in-time prices. Lifetime average prices cannot test this claim, because averaging alone pushes
the slope far above 1 even when every price is calibrated (track 8 shows it on simulated markets). Track 2's
Kalshi slope on lifetime averages, 1.42 [1.32, 1.54], is therefore not evidence either way.

Falsified if: point-in-time Kalshi or Polymarket prices on a larger sample give a slope whose interval sits
below 1.

## 3. "The further out, the worse." Prices sharpen as resolution nears, and longshot overpricing grows with horizon.

Within the same 837 markets, the Brier score falls from 0.129 at the earliest price (median 85 days out) to
0.087 at the latest (median 25 days out), a change of −0.041 [−0.050, −0.032]; 72.5% of prices moved toward the
eventual outcome. Across all markets, the slope rises from 1.09 at 7 to 30 days to 1.27 at 180 days or more,
and on Polymarket to 1.45 [1.07, 2.19]. That matches the time-value explanation of Page and Clemen (2013): a
dollar locked up for a year makes a cheap contract worth less than its odds.

Scope: horizon bins compare different questions, and their intervals overlap. ForecastBench's resolution date
is a scheduled date for 35 markets, so days to resolution is approximate (track 7). The within-market
comparison does not depend on it.

Falsified if: the within-market change in Brier score is zero or positive on another sample.

## 4. "Real money beats play money." Not on the same question.

On 147 questions listed on both Polymarket and Manifold, the two venues' Brier scores differ by less than
0.005 at every checkpoint from 1 hour to 30 days before close, and every interval includes zero except one hour
out: −0.0030 [−0.0059, −0.0004]. Polymarket does move first: its hourly price change predicts Manifold's next
hour better than the reverse, by +0.049 [+0.025, +0.073], and it led in 63% of pairs.

Manifold's miscalibration in finding 1 therefore more likely comes from which questions get asked on Manifold
than from play money itself. That is an inference, not a test.

Scope: questions popular enough to be listed on both, which are contested ones; at 30 days out both venues
score worse than always answering the sample's own YES rate. 2023 to 2025.

Falsified if: a larger set of matched questions shows a Brier gap whose interval excludes zero at a day or more
out.

## 5. "Superforecasters beat the market." Not shown here.

On 57 resolved questions from ForecastBench's July 2024 round, the superforecaster median beat the frozen market
price by −0.046 [−0.083, −0.010] in Brier score. But the forecasts were due nine days after the price was
frozen, and Biden's withdrawal fell inside that window. Five questions whose answer was plausibly settled in the
window carry 47% of the gap. Without them the gap is −0.026 [−0.056, +0.004], and every threshold for removing
them gives an interval that includes zero. The removal rule was chosen after seeing the data and is
conservative (it keeps Harris's nomination), so the cleaned gap is an upper bound on the superforecasters' edge.

Scope: one round, 57 questions, a nine-day information gap.

Falsified if: a round where forecasts and prices share one timestamp shows superforecasters ahead with an
interval that excludes zero.

## 6. "Election markets were underconfident in 2026." Yes, and in 2018, but 2016 went the other way. A shared swing explains part of it, and on PredictIt the edge fits inside the fees.

The election-day favourite won 440 of 457 settled 2026 House, Senate and governor races on Kalshi. The prices
implied 31.9 upsets; there were 17, and 16 of them went against Republican favourites. Read race by race that
is b = 2.81, and 17 or fewer upsets has probability 0.0011 if races are independent. They are not: when about
30% of the uncertainty is national, the lopsided party split stops being extraordinary (p = 0.069). The heavy
favourites are not explained that way. The 375 races priced at 90% or more implied 10.7 upsets and produced
none, and the 114 of those whose underdog traded above 3 cents implied 6.0 and produced none (p = 0.018 even at
30% national uncertainty).

The 2018 midterms on PredictIt show the same thing without the swing. At the close on the eve of the election,
the favourite won 95 of 108 distinct House and Senate races: 13 upsets where 24.7 were implied (p = 0.0020 if
independent), b = 3.13. The upsets split across the parties, 9 against Republican favourites (11.7 implied) and
4 against Democratic favourites (13.0 implied), so a national swing has little to explain: with 30% of the
uncertainty national, this few upsets still has probability 0.005. The previous day's close gives
14 upsets where 25.4 were implied. Its 28 favourites at 90% or more, with 1.4 upsets implied, all won, too few
to say anything about the heavy end.

2016 on PredictIt is the counterexample. Scored against the official returns, the favourite won 19 of 29
Senate seats and House incumbent races: 10 upsets where 7.7 were implied, b = 1.18. Nine of the 10 went
against Democratic favourites (5.1 implied, p = 0.0305 if independent) and one against a Republican favourite. That is
one national swing priced too timidly, not a market that discounts its favourites. With 30% of the uncertainty
national, nine or more Democratic upsets has probability 0.163. So a cycle can miss in either direction, and
which way it misses follows the national swing.

Is the 2018 gap money left on the table? Backing every PredictIt favourite at the eve-of-election close,
137 races across 2016 and 2018, returned +8.2% [−0.7%, +17.1%] per dollar before fees and +0.4% [−7.7%, +8.5%]
after PredictIt's 10% profit fee and 5% withdrawal fee, using closing trades, which flatter the buyer. Before
fees, 2016 lost (−12.6%) and 2018 won (+13.8%). So PredictIt's underconfidence is about as wide as its fees,
which is what a market should look like when correcting a price costs more than it pays. Kalshi's fees are far
smaller. Backing all 457 of its 2026 favourites returned +2.9% [+0.7%, +5.0%] after the taker fee. That is one
cycle's luck as much as an edge: the heavy favourites all won, and about 10.1 losses among them, against the
10.7 their prices implied, would have erased the return.

On the same 108 races FiveThirtyEight's final forecast did no better than the market: its classic model scored
0.093 against the market's 0.092 in Brier score, a difference of −0.001 [−0.013, +0.011]. Its deluxe model,
which adds expert race ratings, beat the market by +0.012 [+0.002, +0.022]. FiveThirtyEight's outcomes agree
with the official returns on all 106 races that both cover.

Scope: three elections on two venues, and the fee test is two cycles of one venue. Three cycles cannot say how
often each direction happens.

Falsified if: the 2028 cycle, or other past cycles, show favourites losing at about the rate their prices imply,
or PredictIt favourites in other cycles beat the fees by a clear margin.

## 7. Two of the public datasets have defects worth knowing about.

Anthral's lifetime average price for Polymarket ranks losers above winners in multi-outcome events (AUC 0.420,
3,155 markets, where 0.5 is no information), while its Kalshi column passes (AUC 0.844). It is excluded here.
ForecastBench is internally consistent (no market's outcome changes between resolution sets), but its
resolution date is sometimes a scheduled date. Details in `reports/track7_audit.md`.

## 8. "You can make money fading longshots." Not after the spread.

On track 2's Polymarket markets priced under 15%, buying NO at the first observed price returned +1.3%
[+0.1%, +2.3%] per dollar before costs. Taker fees barely move it: +1.0% [−0.2%, +2.1%] at a 7% rate, Kalshi's.
The spread is what matters. The bet breaks even once every price paid is 1.7 cents worse than the quote, and
ForecastBench records no order book, so this part measures the edge, not whether anyone could take it.

Marketlens's Polymarket books do record bid and ask: 2,278 markets in 143 events (a game, a fight, or an
hour of Bitcoin), June to September 2026, mostly sports and crypto that resolve within hours. Halfway through each market's recorded life the slope is
1.30 [1.12, 1.51], and backing the favourite against every longshot under 15% returned +2.7% [+0.7%, +4.1%] at the
midpoint. At the price a trader pays, it returned +0.2% [−1.6%, +1.5%] before fees, and −3.3% [−6.7%, −0.1%] at
each market's first two-sided book, where the slope is 0.86 [0.73, 1.04]. At half life, buying the longshots
at the ask lost 63% per dollar. The pattern is real at the midpoint and about as wide as the spread: it is a cost
of buying longshots, not an edge for a taker who sells them. That agrees with Bürgi, Deng and Whelan (2025) on
Kalshi, where makers, who earn the spread, do better than takers.

Scope: 7 samples of short-lived markets, and a taker crossing the spread. A maker resting at the bid pays no
fee and no spread, and snapshots cannot show whether such an order would have filled; finding 10 follows the fills. 46% of half-life
longshot books bid 1 cent or less, so part of the pattern there is the price floor on near-decided markets.

Falsified if: on a larger set of order books, backing favourites against longshots at the ask, after fees,
returns an interval that sits above zero.

## 9. "Thin markets are less accurate." Not detectably, when the question is held fixed.

On 5,621 of Kalshi's 15-minute crypto windows (will BTC, ETH, SOL or XRP finish above the level the window
opened at, October 9 to 23, 2026), scored 5 minutes before close, the thinnest third of books within each asset
scored the same as the deepest third: the difference in Brier score beyond what calibrated prices would get is
−0.005 [−0.016, +0.007]. Across 3 times before close, 2 ways of splitting, and Polymarket's books in finding 8,
0 of 7 comparisons give an interval that excludes zero. Kagan and Baiocchi (2026) find Kalshi accuracy rising
with volume across all its markets, which compares different questions; holding the question fixed, this
sample can only rule out a gap larger than about 0.02.

These markets show a mild longshot pattern even though a 15-minute contract has almost no time to run: the
slope 5 minutes out is 1.10 [1.03, 1.18]. Versions before 0.6 dropped windows that finished within 1 basis
point of the strike. That drop selects on the outcome and pushed the slope to 1.20 [1.12, 1.29]; the outcome
now comes from the next window's strike, which is set from the same index at the moment this window closes.

Scope: one product over fifteen days. The outcome is derived from the index, not Kalshi's settlement record,
and agrees with the side of 50% the last book sat on in 99.9% of windows.

Falsified if: on one fixed kind of question, the thinnest third of markets score worse than the deepest by an
interval that excludes zero.

## 10. "Market makers collect the longshot premium." On longshot fills, a little. Across all fills, the resting side lost.

Marketlens's books also record every trade: 1,120,031 fills, $67.6M paid by takers, in the same markets as
finding 8. 84% of fills with a two-sided book standing printed at the best price on the taker's side, which
confirms the recorded side is the taker's. Settling each fill against its outcome gives what the resting
order, the maker, earned.

Where the taker bought a longshot (under 15 cents), the maker who sold it earned +2.0 cents [0.0, +3.3] per
fill, counting each fill once. That is the longshot pattern of findings 2 and 8, collected by the side that
does not cross the spread. Weighted by size it is +0.9 cents [−2.2, +1.5], and indistinguishable from zero; the
takers who bought those longshots returned −33.0% [−51.9%, +64.3%] per dollar, an interval too wide to say much.

Across all fills, weighted by size, the maker lost −2.4 cents [−6.0, −1.2] per contract, against
0.35 cents of spread captured, and takers returned +5.7% [+2.8%, +12.9%] per dollar. The loss sits in
sports. The two World Cup games carry 60% of the dollars; without them the maker lost
−4.2 cents [−7.6, −0.8]. That pattern is consistent with takers trading on news during play, which this data
cannot confirm. In Bitcoin's short markets, which carry most of the fills, the maker earned
+0.3 cents [0.0, +0.6] per contract by size but −0.7 cents [−1.2, −0.2] per fill. The result
flips sign with the weighting, so there is no robust maker edge there either.

This sharpens finding 8. Bürgi, Deng and Whelan (2025) find Kalshi makers doing better than takers; on these
Polymarket books, resting orders earned the longshot premium only on small fills and gave more back to
informed takers on large ones.

Scope: "maker" is the resting side of one fill, not a firm. Who the maker was, whether one maker held both
sides, inventory carried between fills, and any rebate are not seen. 7 samples, mostly sports and crypto, June
to September 2026; a few events carry most of the dollars.

Falsified if: on a larger set of fills, the maker's per-contract result on all fills, weighted by size, gives an
interval above zero; or its result on longshot fills, counted per fill, gives one at or below zero.

## 11. "Draws were overpriced at the 2026 World Cup." No. Knockouts were scored as if they could not be drawn.

pm-watcher's public archive of the tournament reports draws priced at about 28% and happening 19.2% of the
time. That rate counts all 104 matches, but the archive records knockout results after extra time and
penalties: 0 of 32 knockout scores are level, so a knockout result can never be draws, while every venue
priced the 90-minute result. On the 72 group matches, where the price and the result describe the same thing,
20 ended level, 27.8%, against a consensus price of 27.9%: realised minus priced is
−0.001 [−0.102, +0.107]. Draws were priced about right. One venue did overprice them: Predict.fun put the draw
at 36% on average, and realised minus priced on its matches is −0.146 [−0.249, −0.038].

The question of draw pricing in football betting is old; Pope and Peel (1989) tested it on fixed-odds markets.
This finding is about a scoring error, not a new pattern.

Scope: one tournament's group stage, closing prices only, 72 matches.

Falsified if: the knockout results turn out to be 90-minute results, or on a larger set of group-stage
matches the realised draw rate sits below the priced rate by an interval that excludes zero.

## 12. "The biggest venue is the most accurate," and "averaging venues beats any one." Neither, on one World Cup.

The archive also ranks the venues by Brier score on whichever matches each listed. Paired on the 48 group
matches that Polymarket, Kalshi, 42 and Predict.fun all priced, Kalshi scored 0.394, Polymarket 0.443, and
the four-venue average 0.430 (lower is better; one third each scores 0.667). Polymarket minus Kalshi is
+0.049 [−0.016, +0.111], not distinguishable from zero, and on all 64 group matches both priced, Kalshi minus
Polymarket is −0.038 [−0.084, +0.013]. Kalshi did beat 42, −0.077 [−0.128, −0.023], and Predict.fun,
−0.079 [−0.152, −0.007]: 2 of 6 pairs exclude zero, from six comparisons on 48 matches, so the weaker of the
two could be chance. The average of the venues beat the worst venue but not the best: consensus minus Kalshi is
+0.036 [−0.004, +0.072].

This adds to finding 4, which found real and play money level on the same questions: here, on the same
matches, the venues differ by less than the sample can resolve, apart from the two smallest.

Scope: one tournament's group stage. Venues report different kinds of price (Kalshi's last trade, Polymarket's
displayed price, 42's share of market capitalisation, Predict.fun's displayed chance), each normalised to sum
to 1.

Falsified if: over several tournaments, Polymarket's paired Brier score beats Kalshi's by an interval that
excludes zero, or the venue average beats the best single venue.

## 13. "Prices underreact: a market that just rose keeps rising." Not in the test set out, and the one lead failed a pre-registered test.

If prices are efficient, the last move tells you nothing about the outcome once you know the current price. A
logistic fit of the outcome on the current price and the last move, both in log-odds, puts the coefficient on
the move at −0.01 [−0.30, +0.28] on 1,422 ForecastBench market pairs observed 14 days apart, and
−0.03 [−0.26, +0.22] on 1,362 Marketlens Polymarket markets between a quarter and half of their recorded life.
Above zero would be momentum. Neither interval shows it, and neither rules out a modest effect either way.

Looking price tenth by price tenth, the pattern sits in the middle of the range. Among ForecastBench markets
priced 30% to 70%, the ones that had risen resolved YES +19.8 points [+8.8, +30.2] more often, relative to their
price, than the ones that had fallen, on 269 pairs. Most of that is Manifold, +28.4 points [+12.4, +43.4].
Polymarket's is +12.9 points [−2.1, +29.4], and Polymarket's books over hours show +1.7 points [−12.7, +15.3].
That cut was picked after seeing which tenths drove the pattern, so it is a lead, not a result. Metaculus's
community forecast, which is not a market, shows the same carry-over, +22.0 points [+4.5, +38.0], which fits a
forecast that is built to update slowly.

The mid-range cut was then written down as a test before any figure was computed
([docs/preregistration-momentum-kalshi.md](docs/preregistration-momentum-kalshi.md)) and run on 5,296 Kalshi
15-minute crypto windows, comparing the price 7.5 minutes before close with the price 3.75 minutes earlier.
Among windows priced 30% to 70%, risers minus fallers was −3.3 points [−8.7, +2.5] on 1,743 windows, and the
coefficient on the last move was −0.05 [−0.19, +0.09]. The lead does not replicate there. That is a different
product moving over minutes, not weeks, so it does not settle the Manifold result; it does say the pattern is
not general.

Angelini, De Angelis and Singleton (2022) found in-play football prices on Betfair overreacting to some goals and
underreacting to others; see LITERATURE.md.

Scope: two snapshots per question, not a price path; 639 ForecastBench markets and 98 Marketlens events.

Falsified if: on a fresh sample, mid-range Polymarket risers beat fallers by an interval that excludes zero
(which would make the lead a finding), or the coefficient on the last move excludes zero in either direction.

## What this does not show

- That anyone could profit. Finding 8 models taker fees and the best bid and ask; depth, queue position,
  slippage and capital costs are not modelled. This is research, not trading advice.
- Anything about Kalshi at a point in time beyond the 2026 midterms and fifteen days of 15-minute crypto windows.
- Causes. Who trades is not measured (finding 10 sees fills, not firms), and liquidity only as resting depth at one moment.
