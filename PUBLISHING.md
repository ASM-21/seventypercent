# Publishing seventypercent

Everything needed to take this repository public, in one place. The repository went public on December 14,
2026, with release 0.7.0 (tag `seventypercentv0.7.0`). Still open: the repository description and topics
below, and the DOI badge once Zenodo has minted one.

Pre-publication checks, last run on version 0.7.0 (December 8, 2026), all passed:

- Authorship: every commit is authored as Andrew Morrissey with the GitHub noreply address; squash merges show
  GitHub as committer, which is normal.
- CI green on `main`: fetch from every pinned source, 106 tests, prose guard with 159 registered figures.
- No data committed: no csv, parquet or zip files are tracked. Sources without a redistribution licence (five
  of twelve) are fetched at run time only; `results/` and `reports/` hold derived figures.
- No employer name, personal contact details, secrets or placeholder text in tracked files.
- Every relative link in the Markdown files resolves.
- Licence metadata agrees: Apache-2.0 in LICENSE, pyproject.toml, CITATION.cff and `.zenodo.json`.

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

1. Done: `date-released` in CITATION.cff is the release day, December 14, 2026.
2. Done: GitHub release from tag `seventypercentv0.7.0` with the notes in `docs/release-notes-0.7.0.md`. If Zenodo is
   switched on for this repository, the release mints a DOI from `.zenodo.json`.
3. Add the DOI badge to README.md and the DOI to CITATION.cff (`doi:`), in one commit.
4. Set the description, topics and website above in the repository settings.
5. Profile README row: proposed in ASM-21/ASM-21 pull request 2. Add the row to the profile README's table: `seventypercent` | "When a prediction market says 70%, it
   happens 70% of the time." | Narrower than claimed.
