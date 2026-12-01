# Contributing

- Add a source by pinning it in `src/seventypercent/registry.py` with a commit, sha256 values and its licence.
- Add a track as its own module with a `run()` that writes `results/<track>.json` with a provenance label and a
  report under `reports/`.
- Any number you quote in README.md or FINDINGS.md must be registered in `src/seventypercent/claims.py`.
  `seventypercent claims` and `pytest` must pass.
- Intervals resample the unit that is independent (market, event, pair), never rows.
- Results on simulated data are labelled `synthetic` and stay out of FINDINGS.md.
