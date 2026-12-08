# Blockers

What limited the analysis, and what would lift each limit.

- **Market APIs.** Polymarket, Kalshi, Manifold, Metaculus and PredictIt APIs were unreachable from the build
  environment, as were Hugging Face, Zenodo and Kaggle. Every source here is a pinned GitHub mirror. Direct API
  pulls would give larger, fresher samples and point-in-time Kalshi prices outside elections.
- **Large trade histories.** A public 36 GB Polymarket and Kalshi trade archive exists but is hosted where it
  could not be reached. With it, finding 2 could be tested on point-in-time Kalshi prices and on fees and spreads.
- **Pairs licence.** The Polymarket and Manifold pair data has no upstream licence. It is fetched at run time and
  never committed; a licence from its author would allow shipping it.
- **Unresolved markets.** Only resolved markets can be scored, and resolution skews toward short-dated questions.
  The fix is time: re-running after more markets resolve.
- **Lead-lag between venues.** pm-watcher keeps every price change on four venues during the 2026 World Cup,
  but the series are sparse (a median of 13 recorded changes per outcome on Polymarket, 114 on Kalshi), and
  minute, quarter-hour and hourly changes correlate about 0.01 to 0.05 across venues even though levels
  correlate about 0.85. That is too little to say which venue leads. Tick-level data from the venues would lift it.
- **Later election cycles.** The public PredictIt archive used here (k5cents/predelect) stops on September 29,
  2020, five weeks before that election, and no pinned public mirror of official 2020 or 2022 House and Senate
  returns was found. Finding 6 therefore stops at 2018 on PredictIt. A later archive of PredictIt's daily prices
  and MEDSL's 2020 and 2022 returns would extend it.
