# Understanding Phase 1

## What we are building

The project objective is to measure whether image features and catalog descriptions reveal
useful artwork relationships. Before extracting embeddings, we need a dataset whose contents,
selection rules, image quality, and limitations we can explain. Phase 1 supplies that dataset.

The output is a **manifest**: one row per accepted artwork linking its museum identity,
original metadata, image file, rights status, and validation evidence. Later phases should
read the manifest instead of discovering images independently.

We use Requests for HTTP, Pillow for image decoding, Pandas and NumPy for tabular analysis,
and Plotly for charts that open locally. JSON and CSV are sufficient for this scale. A database,
GPU, model download, API server, and application framework would not improve this phase.

## Why these categories

| Category | Target | Reason to include it | Caution |
|---|---:|---|---|
| Paintings | 150 | Color, composition, texture, and decorative imagery | Not all images resemble framed easel paintings |
| Drawings | 150 | Line, shading, and work on paper | Can resemble prints closely |
| Prints | 150 | Repeated compositions, marks, and techniques | Editions can cause leakage |
| Sculpture | 150 | Form, materials, and three-dimensional objects photographed in two dimensions | Background and museum photography can dominate |

These are source-based broad groups, not labels inferred from pixels. They provide a
manageable first classification target while exposing confounders for later experiments.
They do not guarantee balanced cultures, periods, artists, or museum departments.

The mapping is explicit in `configs/phase1.json`. Paintings, Drawings, and Prints accept
the named source class and dash-separated subclasses. Sculpture additionally accepts
observed catalog labels such as `Stone Sculpture`, `Wood-Sculpture`, `Stone-Sculpture`,
`Metal-Sculpture`, `Ceramics-Sculpture`, `Basketry-Sculpture`, and `Bark-Sculpture`.
Ambiguous classes such as `Bronzes` and `Terracottas` are not silently reinterpreted.
The source `classification` remains a separate field from our `category`.

This choice intentionally excludes artworks with missing classification. We therefore cannot
use this subset to estimate classification missingness across the museum, and later prediction
performance will apply first to the labeled subset, not automatically to excluded objects.

## How sampling works

1. Query the new search endpoint with `medium` and `hasImages=true`. This filter only
   creates candidates; it is not proof of public-domain status or final classification.
2. Read the result count. Search exposes at most the first 10,000 matches; a page has
   at most 500 IDs. The pipeline respects both limits.
3. Always include the first page, then select other pages with a fixed random seed.
   With the default candidate budget, four pages yield at most 2,000 unique candidates.
4. Sort their IDs, shuffle with the category-specific seed, then process that fixed order.
5. Stop when the category has 150 valid, unique images or its candidate list is exhausted.

This is **quota sampling from bounded search results**, not a uniform sample of the entire
collection. Including page zero, the 10,000-result window, museum indexing, and eligibility
filters all influence what is selected. Search responses and the actual ordered candidate
lists are saved, making this bias inspectable rather than hidden.

## Read these functions in order

| Function | File | What to understand |
|---|---|---|
| `discover` | `client.py` | Page limits, candidate bounds, deduplication, deterministic shuffling |
| `get_bytes` | `client.py` | Request pacing, timeouts, bounded retries, maximum response size |
| `cached_json` | `client.py` | Successful raw-response cache, retrieval timestamps, repair of invalid JSON |
| `category_matches` | `metadata.py` | Explicit source taxonomy mapping; no inferred labels |
| `normalize` | `metadata.py` | Whitespace, missing values, original dates, uncertain intervals |
| `inspect_image` | `images.py` | Structural verification, full decoding, dimensions, pixel hash |
| `obtain_image` | `images.py` | Reusing valid images and replacing corrupt files safely |
| `ingest` | `pipeline.py` | Eligibility gates, quotas, audit records, duplicate checks, export |
| `validate` | `pipeline.py` | Rechecking source records and image integrity offline |
| `analyze` | `eda.py` | Observed distributions, missingness, sample images, descriptive hypothesis |

The CLI only parses arguments and connects these functions. It contains no collection or
analysis logic. This makes the important decisions testable without live network requests.

## Important algorithms

**Missingness:** blank strings, whitespace, and a small explicit set of placeholders become
null. We do not fill culture from nationality, infer an artist from a title, or assign a
historical period from a date. `Anonymous` is retained as a catalog value, not treated as
the name of a reliably identified individual. Full source text remains in raw JSON.

**Dates:** numeric begin/end fields define an interval. A midpoint is computed only for
valid intervals, and the span is retained. Negative years remain negative. A `0/0` pair,
missing endpoint, or reversed interval is excluded from numeric date plots. A midpoint is
an EDA convenience, not a precise creation year or an inferred historical period.

**Image validation:** Pillow first checks the file structure, then reopens and decodes it.
Both sides must be at least 64 pixels. Source downloads are capped at 20 MB; decompression
bomb warnings are treated as failures. The source bytes are kept without re-encoding.
Orientation is normalized only for pixel hashing and thumbnails.

**Duplicates:** `object_id` prevents the same object appearing twice. A SHA-256 file hash
detects byte changes. A separate hash of oriented RGB pixels plus dimensions catches images
that decode identically even when file metadata differs. Keep near-duplicate and artwork-family
review as a required step before Phase 3 splits; exact hashes are insufficient for that task.

**Reproducibility:** a fixed seed alone does not freeze an API. Cached search results,
complete object records, the selected candidate order, config snapshot, package versions,
image hashes, and manifest checksum together identify the dataset actually analyzed.
Two runs can have different run timestamps and still produce the same manifest checksum.
Unsuccessful API responses are not cached: a previously unavailable object that recovers
may enter a later ingestion run. For exact reproduction, preserve the existing manifest
and run offline validation/EDA rather than rebuilding membership from the live API.

## First research hypothesis and success criteria

**H1, descriptive:** culture-field completeness differs by at least **20 percentage points**
between the most and least complete of the four selected categories. Assessment requires
at least 100 accepted artworks in each category; smaller runs are labeled pilot-only.

For category c:

```text
completeness(c) = 100 * artworks with nonmissing culture / accepted artworks in c
spread = maximum category completeness - minimum category completeness
```

The output reports the observed percentages and spread. We do not calculate a population
p-value for this non-probability sample or claim that catalog practice causes the difference.
This diagnostic helps decide whether culture is a feasible prediction target later.

**Engineering acceptance:** meet the 600-image target with zero quota shortfalls; verify
every accepted image and public-domain flag; retain source links; obtain zero repeated object
IDs and exact pixel hashes; run the tests; and confirm that a repeated successful cached
collection reuses images. If a quota cannot be met, preserve the smaller collection and
explain the shortfall before changing sampling rules.

**Research acceptance:** explain category balance, missingness, uncertain dates, source
bias, and remaining leakage risks. Do not equate balanced quotas with a representative dataset.

After this review, a later RQ1 hypothesis can ask whether CLIP improves Precision@5 over
simple color/texture retrieval under the same queries and relevance judgments. Catalog-label
agreement would only be a proxy; genuine visual relevance needs independent judgments.
There are no CLIP embeddings, models, splits, or retrieval experiments in Phase 1.

## Your review exercise

Run the commands in the README, then choose three manifest rows from different categories.
Trace each row back to its original JSON and museum URL. Explain why it passed the rights,
classification, and image checks. Find one missing field and one approximate date. Finally,
describe a pair of related artworks that exact image hashing might fail to group. These are
the key concepts to understand before proceeding to embeddings.
