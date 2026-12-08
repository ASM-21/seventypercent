# Literature

Searched after the results were in, so the findings could be checked against what was already known. Most of
what this repository finds was known; its contribution is a replication on 2024 to 2026 data with every
figure recomputed and attacked.

## Already known, and replicated here

- **Favourite-longshot bias.** Long documented in betting markets (Snowberg and Wolfers, "Explaining the
  Favorite-Long Shot Bias", Journal of Political Economy, 2010) and discussed for prediction markets by Wolfers
  and Zitzewitz ("Prediction Markets", Journal of Economic Perspectives, 2004). Findings 2 and 6 replicate it
  on Polymarket, Manifold and Kalshi's 2026 midterm prices.
- **The bias grows with horizon.** Page and Clemen, "Do Prediction Markets Produce Well-Calibrated Probability
  Forecasts?", Economic Journal 123(568), 2013, traced a horizon-dependent bias in InTrade prices to the time
  value of money. We have not read the full text; this summary is from papers that cite it. Le, "Decomposing
  Crowd Wisdom: Domain-Specific Calibration Dynamics in Prediction Markets" (arXiv:2602.19520, February 2026)
  reports the same direction on Kalshi: a recalibration slope rising from 0.99 under an hour out to 1.32 over a
  month out, with politics underconfident at most horizons. Finding 3 agrees on different data.
- **Polymarket is broadly calibrated, and sharper near close.** A LessWrong post (JohnLeslie_PM, April 2026,
  not peer-reviewed) bins 7,661 resolved Polymarket markets and finds Brier scores falling toward close.
- **Kalshi accuracy rises with volume and traders.** Kagan and Baiocchi, "Calibration in Prediction Markets:
  Theory and Evidence" (2026), a working paper published by Kalshi itself, on 2.3 million resolved Kalshi
  markets.
- **Short-horizon dynamics.** Qiu and Qiu, "Time-Varying Favorite-Longshot Bias in Polymarket Weather Markets"
  (arXiv:2610.13593): longshots overpriced 30 to 48 hours out, favourites overpriced in the final hours.
- **Makers earn more than takers, and the bias survives fees.** Bürgi, Deng and Whelan, "Makers and Takers:
  The Economics of the Kalshi Prediction Market" (CEPR Discussion Paper 20631, 2025), on over 300,000 Kalshi
  contracts: low-priced contracts lose after fees, high-priced ones earn small positive returns, and makers do
  better than takers. Read from the abstract only. Finding 8 is consistent on Polymarket order books, where a
  taker who backs favourites at the ask gets about nothing.

## Draws and venues in football

- Pope, P. F. and Peel, D. A. (1989). Information, prices and efficiency in a fixed-odds betting market.
  Economica. An early test of how bookmakers price football results, draws included. Findings 11 and 12 are
  on prediction-market venues rather than bookmakers, on one tournament. Read from the listing only.

## Election markets

- Rothschild, D. (2009). Forecasting elections: comparing prediction markets, polls, and their biases. Public
  Opinion Quarterly 73(5). Compares Intrade prices with polls in 2008 after adjusting each for its known biases,
  the market's favourite-longshot bias among them. Finding 6 sees the same direction on Kalshi's 2026 and
  PredictIt's 2018 midterm prices, the opposite in 2016, and compares the 2018 prices with FiveThirtyEight's model rather than polls.
  Read from the listing only.

## Momentum and reaction to news

- Angelini, G., De Angelis, L. and Singleton, C. (2022). Informational efficiency and behaviour within in-play
  prediction markets. International Journal of Forecasting 38(1), 282 to 299. On 1,004 English Premier League
  matches on Betfair: a reverse favourite-longshot bias before kick-off, and in play an overreaction to early
  goals by favourites and an underreaction to late goals by longshots. Finding 13 asks the slower question,
  over days and hours rather than minutes, on event markets rather than football. Read from the abstract only.

## Where this repository differs

- It tests calibration against the noise floor (a null ECE at the same sample size) rather than reading a
  reliability diagram by eye, and reports where the Polymarket result breaks (finding 1).
- It compares real and play money on identical questions, which removes the question-mix problem (finding 4).
- It shows that lifetime average prices inflate the slope mechanically, so slopes computed on them cannot test
  the favourite-longshot bias (finding 2, track 8).
- It shows that a public World Cup archive's "draws were overpriced" result comes from scoring knockouts,
  which the archive records after penalties, against 90-minute prices (finding 11).
- It treats the midterms as correlated trials and separates the national swing from the heavy-favourite
  result, then checks a second cycle where the upsets split across parties (finding 6).
- It finds that most of a published-style superforecaster edge in ForecastBench's July 2024 round comes from a
  nine-day information gap (finding 5). ForecastBench itself (Karger et al., ICLR 2025) compares forecasters
  with each other and with models, and is the source of the data.

## Not yet checked

Play-money calibration studies of Manifold (a LessWrong post on the question could not be fetched), , the full
text of Bürgi, Deng and Whelan (2025), and the full text of Pope and Peel (1989).
