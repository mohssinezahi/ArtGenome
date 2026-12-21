# ArtGenome project notes

## Scope

Visual investigation of unidentified artworks using real pretrained CLIP image embeddings. The home page supports image upload, visual neighbors, side-by-side evidence, museum sources and JSON investigation exports. Metadata browsing remains at /collection. No artist-attribution model is trained. See docs/VISUAL_INVESTIGATION.md for current setup and verification.

Verified 21 December 2026: 600 indexed images, 120 missing/anonymous artist records, 39 Python tests and 9 real-model browser checks passed. Transformed-image source recovery was 12/12 at rank one; this does not measure authorship accuracy. Historical dataset decisions follow.

Work is isolated in `D:\Projects\artgenome` after the requested relocation on
19 November 2026. Airbnb, call-center AI, and its Medusa companion now have separate sibling
folders in `D:\Projects`. This is a standalone Python package; its existing virtual
environment uses the runtime in `D:\Projects\AIRBNB project\.runtime`. No remote
repository or public release was created.

## Implemented decisions

- Python 3.11 virtual environment, pinned direct dependencies and an installed-version lock.
- Official paginated `/public/collection/v1.1/search` and `/v1/objects/{objectID}` calls.
- Four category quotas: 150 paintings, drawings, prints, and sculptures each (600 target).
- Bounded seeded candidate sampling, explicitly limited to the API's search window.
- Original API response caching, request pacing, bounded retries, and per-candidate audit logs.
- Explicit boolean public-domain gate before every new image download.
- Real museum images, Pillow structure/full-decode checks, dimensions, file/pixel hashes,
  duplicate rejection, maximum file size, and recovery of corrupt local downloads.
- Original metadata preservation plus conservative cleaning. No inferred culture/period labels.
- CSV/JSONL manifests, source-record checksums, standalone validation, and local Plotly EDA.
- EDA tables/plots for missingness, category/classification, culture, artist, medium,
  department, period, historical date intervals, and image dimensions.
- Contact sheets made only from actual accepted artworks.
- Offline tests using synthetic fixtures exclusively in temporary test directories.
- README, implementation walkthrough, dataset card, and this implementation record.

## Findings that changed the implementation

The live object API confirmed that some paintings have blank `classification` even when
their `objectName` is Painting. These remain excluded from the labeled sample; we do not
quietly infer their class. This introduces a documented selection bias.

Sculpture taxonomy uses several source labels. The explicit mapping now includes observed
`Wood-Sculpture`, `Stone-Sculpture`, `Stone Sculpture`, and other specified sculpture classes.
Original labels remain in the manifest for review.

The first live pilot encountered consecutive HTTP 403 responses after a faster request
sequence. The collector stopped and preserved its audit trail. The default interval was
increased to one second, and the subsequent 20-image pilot completed successfully.
No denied endpoint was bypassed and no placeholder images were substituted.

## Research boundary

The first hypothesis concerns culture completeness across the four categories. The
20-percentage-point descriptive threshold and minimum 100 examples per group are written
in code and documentation. Pilot results are explicitly marked insufficient for assessment.
This phase does not establish a retrieval or prediction benchmark.

Exact pixel hashes do not eliminate near-duplicate or edition leakage. Artist-disjoint
evaluation, near-duplicate review, relevance judgments, and prevention of target-label
leakage remain necessary work in later phases.

## Verified runs

The successful pilot collected **20 real artworks, five in each category**. The full run
`f1d025550dfa` finished on 18 November 2026 at 23:37 UTC (19 November locally):

- **600 accepted artworks**, 150 each for paintings, drawings, prints, and sculpture.
- Zero quota shortfalls, repeated object IDs, or repeated decoded-pixel hashes.
- All 600 source records and images passed offline validation after relocation.
- All 24 offline tests and Ruff checks passed after relocation; EDA was regenerated.
- Manifest SHA-256: `c03973baf18ef9d3788ae5ea7a423db8aff79456534469a27ad7424b53ed94c9`.
- The sample contains 261 nonmissing artist values, 48 culture values, and 600 valid date intervals.

Culture is present for **140/150 sculptures (93.3%)** and **0/150** in each other
category. The 93.3-percentage-point spread meets the prespecified descriptive threshold
with sufficient examples per group. It does not establish a museum-wide result; the
missing labels make culture prediction across all four categories unsuitable without
further dataset work.

The final contact sheet was visually reviewed. Paintings 189433 and 189434 are distinct
members of a set with similar framing, a concrete reminder that exact pixel deduplication
cannot prevent family leakage. Painting 185934 is a valid 599-by-81 decorative design;
future image preprocessing must account for extreme aspect ratios. The source labels
and images remain unchanged. See `reports/eda/index.html` and `reports/eda/report.md`.

## Review before continuing

Use the PowerShell commands in the README. Review the ingestion status, validation result,
interactive EDA, contact sheet, and dataset card. Trace sample manifest rows back to their
museum URLs. Model training and learned retrieval remain future work. The web explorer was added at the user’s request; see frontend/README.md.
