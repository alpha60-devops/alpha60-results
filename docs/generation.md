# Information Genesis

Workflow for creating a GitHub Pages site from a empty git repository.

## Publish a collection release

Each collection owns its selection in `collection.json`. A sample is identified by its key and its start and end dates. To issue a correction, set a new release date and keep the previous release directory. From the Alpha60 tools checkout, build the figures and check every weekly observation and each country map against the original inputs.

```bash
python3 scripts/build-collection-results.py --source-root "$sources" --izzi "$izzi" \
  --site "$collection" --catalog "$hub/resources/media-object-search.json"
python3 tests/check-collection-release.py --source-root "$sources" --site "$collection"
```

Commit the pages, includes, manifest and dated downloads together. After Pages has deployed, add its stable ID and repository to `_data/collection_sources.json` in the hub. A collection served inside this hub can also specify `path` as `collections/<id>`. Test the landing page and comparison on desktop, touch and without JavaScript. For rebuilding a dated release, omit `--catalog` to use the annual audit revisions saved with that edition.

The hub checks for published changes daily at 09:27 UTC. A maintainer can also run **Check published collections and annual audits** from Actions, or a publishing job with access to the hub can send a `results-published` repository dispatch. The job checks successful annual deployments, compares each collection manifest with its published Git revision and verifies every dated download by SHA-256. It then proposes updated pins and search files for review. A failed check leaves the last published index in place. To run the same checks locally after the annual sites deploy:

```bash
python3 .github/scripts/sync-collection-releases.py --site .
python3 .github/scripts/build-results-search.py --source-root "$sources" --site .
```

The directory links the exact Git revision of each release. The audit-to-collection map only joins matching dates and supports overlapping collections. The annual page always includes a native search link. Each pin records a shared chart UI version. The hub verifies the exact control and stylesheet bytes against that bundle. Publish a new bundle under `resources/collection-ui/<date>/` before adopting new chart controls. [Chart controls and styles](../resources/collection-ui/2026-12-07/manifest.json) · [Refresh workflow](https://github.com/alpha60-devops/alpha60-results/blob/main/.github/workflows/refresh-collections.yml)

## Define Partition

Pick a group of media objects for analysis from items that alpha60 has
previously sampled. The list of media objects sampled can be found in
the [alpha60-data](https://github.com/alpha60-devops/alpha60-data)
repository (in the directory 'torrents') or the
[alpha60-btiha](https://github.com/alpha60-devops/alpha60-btiha)
repository (in archived form inside the directory 'data.lfs').

Slices, partitions, meta-collections, groups: these things all mean the same thing, a group of media objects.

Some existing slices:

- AAPI-led is a group of media objects that have acting leads by Asian
American and Pacific Islander actors.

- African American Media contains a historical curated roster and separately labeled Round 3 studies.

- Animation is a group of media objects that have as a genre the union
  of animation and anime.

- Star Wars Universe is a group of media objects that are produced by Disney+
and set in the galaxy “far, far away” first envisioned by George Lucas
in the 1970s.

- Dragons covers Game of Thrones, House of the Dragon and A Knight of the Seven Kingdoms.

- Sports is a group of media objects that track sporting events, like
  the Olympics and the World Cup.


## Create Repository for the work

1. [alpha60-devops](https://github.com/alpha60-devops)
2. use "alpha60-results-" prefix for naming
3. Set to "public" visibility and use GitHub Pages
   a. built from GitHub Actions
   b. Jekyll
   c. should have .github/workflows when done
4. Copy in configure files from KGR (Known Good Repository).
   a. _config.yml
   b. cp -r _layouts
   c. mkdir _includes resources
   d. cp index.md, adjust text for slice name
   e. mkdir docs, cp in slice.md
   f. mkdir data, cp in generated JSON and GeoJSON data files


## Add redirect page from main alpha60.co site
Create a new page for the slice. Add a redirect from the wordpress page to the github pages site.


## Notebook-based analysis and data table generation

Step one is opening up the collab, setting it to the right repo and generating files.

1. Open "Alpha60 2026 H1 data analysis" notebook
https://colab.research.google.com/github/alpha60-devops/alpha60-results-star-wars-universe/blob/main/analysis/notebooks/explore-2026h1.ipynb

2. Run through "Setup" cells, some of which require interaction

 login
- github user is: alpha60devops
- shared key: (xxx)

 Setup.reponame set it to the github repo you're working on.

 3. Compare week JSON
   just to 5/15 html generation

4. Compare Cumulative JSON
 - hit allow to download generated files

5. Move notebook-generated files into github repo's bin directory
aapi-led-geo-slices-africa.tbody.html
aapi-led-geo-slices-asia.tbody.html
aapi-led-geo-slices-usa-weeks-1-5-10-20.tbody.html


## native or WASM-based graph and table generation
1. Update binaries
a60-meta-collection.exe
a60-meta-collection.wasm

2. Run generation script while in bin
../scripts/generate-graphs.sh

3. Move generated output files into _includes/
mv *.html *.svg ../_includes/

4. Renenerate list of media objects
	../scripts/listify-collection-key-in-cumulative-json.sh

	then edit into

	../_include/aapi-media-objects-list.html

5. Update links, if needed, in doc/*.md files


## Write content pages

Copy skeleton to pagename.md
Add Question and commentary specific to group
Write up H3 points in markdown or copy in from elsewhere
Generate data for commentary from the data files in the repository


## Refresh media-object search

The main results site searches committed sample cache audits from the annual
results repositories. Publish the changed annual site first, then regenerate
the catalog from the annual `main` revisions in an isolated main-site checkout:

```bash
python3 /path/to/alpha60/scripts/build-results-search.py \
  --source-root /path/to/annual-checkouts \
  --year-site 2026=/path/to/alpha60-results-2026 \
  --site /path/to/alpha60-results
```

Use `--year-site YEAR=PATH` for any annual repository outside the source root.
The generator writes the search page, its browsable fallback, JavaScript, CSS,
and `resources/media-object-search.json`, and places the search link first under
Results, Commentary. The catalog records each annual revision and audit-content
hash; year-specific pages remain separate when a collection key repeats.

Check the generated links and search behavior before publishing the main site.
For local audit staging, `generate-staged-results-in-github.py --offline` skips
network synchronization, committing, and pushing.

## Refresh regional rankings

Each regional table ranks media objects by the share of their worldwide
cumulative downloader weight observed in that region. For CAN + MEX + USA,
the displayed percentage is 100 times the sum of the downloader weights for
Canada, Mexico and the United States divided by the worldwide downloader
weight from the same sample. [Region Top 50](region-top.html) · [Country-code definitions](../data/region-ranking-definitions.json)

Start in an `alpha60-results` checkout with `alpha60` and the annual
`alpha60-results-2017` through `alpha60-results-2026` repositories alongside
it. Check out the published annual revisions to include. The generator reads
the committed collection keys in each `data/txt/year-YYYY-0-media-objects.txt`
roster. This keeps a superseded audit out of the ranking when its files
remain in an annual repository. When a key appears in multiple rosters, keep
the sample with the latest end date. Break ties by latest start date, then
latest repository year.

```sh
python3 resources/rank-geographic-share.py --source-root .. --site . --top 50
python3 ../alpha60/tests/check-region-rankings.py --source-root .. --site .
```

The first command rebuilds the four tables, their index and the complete
ranking ledger. The second checks the ledger against the annual Git revisions
it records. To show a different number of rows from the same calculation,
render the saved ledger with the desired table length. [Complete ledger](../data/region-rankings.json.gz) · [Generator](../resources/rank-geographic-share.py)

```sh
python3 resources/rank-geographic-share.py --from-ledger data/region-rankings.json.gz --site . --top 25
```

## Keep annual audit pages consistent

`generate-staged-results-in-github.py` normalizes each publication copy with
the shared `alpha60/scripts/results_page_format.py` formatter. The destination
year determines its cumulative-map URL, and staging requires both the matching
aggregate data and the v7.8 map loader. The original generated audit is retained.

Staging also installs the exact formatter at
`.github/scripts/results_page_format.py` in the annual repository. Include
`.github` in the Pages workflow's sparse checkout and run this check before
the Jekyll build, using that repository's year:

```bash
python3 .github/scripts/results_page_format.py --results-root . --year 2026
```

This check rejects obsolete headings, missing map controls, and links for the
wrong collection or year without downloading the large data pack. When the
shared format changes, update the source formatter, migrate existing pages,
and stage the same validator bytes together. Retain the full baseline and
data/figure checks before publication; the sparse format check complements them.
