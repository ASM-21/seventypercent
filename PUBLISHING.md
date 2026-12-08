# Publishing seventypercent

Everything needed to take this repository public, in one place. Nothing here has been done yet.

## Repository settings

- **Name:** `seventypercent`
- **Description** (146 characters, under the 160 that search results show):

  > When a prediction market says 70%, does it happen 70% of the time? Thirteen folk claims tested on public data, with a build that checks the prose.

- **Topics:** `prediction-markets` `calibration` `favourite-longshot-bias` `forecasting` `polymarket` `kalshi`
  `manifold` `predictit` `election-forecasting` `market-microstructure` `pre-registration` `falsification`
  `reproducible-research` `python`
- **Website:** leave blank, or point at FINDINGS.md.

## Before switching to public

1. Check authorship: `git log --format='%an <%ae>' | sort -u` should show only
   `Andrew Morrissey <77601626+ASM-21@users.noreply.github.com>` (and Claude as co-author in trailers).
   Fixing authorship after it is public means rewriting public history.
2. Confirm CI is green on `main` (fetch, tests, prose guard).
3. Confirm no data is committed: `git ls-files | grep -E '\.(parquet|csv|zip)$'` should print nothing.

## After switching to public

1. Create a GitHub release from tag `v0.7.0` with the notes in `docs/release-notes-0.7.0.md`. If Zenodo is
   switched on for this repository, the release mints a DOI from `.zenodo.json`.
2. Add the DOI badge to README.md and the DOI to CITATION.cff (`doi:`), in one commit.
3. Add the row to the profile README's table: `seventypercent` | "When a prediction market says 70%, it
   happens 70% of the time." | Narrower than claimed.
