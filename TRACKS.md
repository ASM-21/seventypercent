# Tracks

Each track is independent: its own module in `src/seventypercent/tracks/`, its own `results/<track>.json`, its
own report, and its own command (`seventypercent <command>`).

| # | Command | Question | Unit and interval |
|---|---|---|---|
| 1 | `calibration` | When a market says 70%, does it happen 70% of the time? | First price per market; ECE against a calibrated null |
| 2 | `longshot` | Are longshots overpriced? | Recalibration slope; market or event bootstrap |
| 3 | `horizon` | Does accuracy or bias change with time to resolution? | Every dated price; market bootstrap; within-market pairs |
| 4 | `venues` | Real money vs play money on the same question | Polymarket and Manifold pairs; pair bootstrap |
| 5 | `experts` | Do superforecasters beat the market? | ForecastBench July 2024 round; question bootstrap |
| 6 | `correlated` | Were congressional election prices underconfident (Kalshi 2026, PredictIt 2016 and 2018), and did it pay after fees? | Poisson-binomial, a shared national shock, race bootstrap against FiveThirtyEight, fee-adjusted returns |
| 7 | `audit` | Do the datasets behave as they claim? | Integrity checks |
| 8 | `falsify` | Do tracks 1 and 2 survive other reasonable choices? | 13 attacks per venue; one synthetic check |
| 9 | `fees` | Does the longshot pattern survive fees and the spread? | Fee-rate sweep; Polymarket books; event bootstrap |
| 10 | `liquidity` | Are thin markets less accurate on the same question? | Depth terciles; Kalshi 15-minute slot bootstrap |
| 11 | `makers` | Who earns the longshot premium, the resting order or the taker? | Every Polymarket fill settled; spread and outcome split; event bootstrap |
| 12 | `worldcup` | Were World Cup draws mispriced, and which venue was most accurate on the same matches? | Group stage only; paired match bootstrap |
| 13 | `momentum` | Once the current price is known, does the last move still predict the outcome? | Two snapshots per question; market or event bootstrap |
