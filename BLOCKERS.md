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
