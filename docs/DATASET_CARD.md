# ArtGenome Phase 1 dataset card

## Identity and intended use

This is a derived, bounded sample of The Metropolitan Museum of Art's public-domain artwork
images and catalog metadata. It is intended for educational data engineering, EDA, and later
controlled retrieval/classification experiments. It is not a comprehensive art-history
reference or an authoritative source of newly inferred historical relationships.

Default target: 600 artworks, 150 per selected category. **Actual** counts and eligibility
outcomes are in `reports/latest_ingestion.json`; EDA statistics are in `reports/eda/summary.json`.
The manifest, rather than the number of files in `data/images`, defines dataset membership.
Older runs and rejected duplicates may leave additional cached files on disk.

## Verified snapshot (19 November 2026)

Run `f1d025550dfa` contains 600 validated artworks, 150 per category, with no quota
shortfalls or repeated object IDs/pixel hashes. The manifest SHA-256 is
`c03973baf18ef9d3788ae5ea7a423db8aff79456534469a27ad7424b53ed94c9`.
Offline validation and EDA were rerun after relocation to `D:\Projects\artgenome`.

Culture completeness is 93.3% for sculpture (140/150) and 0% for each other category.
The descriptive hypothesis is supported within this selected sample. Culture labels
are therefore unsuitable as a four-category prediction target in this snapshot.
There are 261 distinct nonmissing artist strings and 48 distinct nonmissing culture
strings; these counts do not establish distinct real-world identities.

Visual review identified related decorative paintings 189433 and 189434 (members of
a set) and an extreme-aspect-ratio painting 185934 (599 x 81 pixels). These are retained
source records, not validation errors. Related-work grouping and image preprocessing
remain necessary before future modeling.

## Provenance and rights

- Official API: <https://metmuseum.github.io/>
- Official CSV alternative: <https://github.com/metmuseum/openaccess>
- Open Access information: <https://www.metmuseum.org/hubs/open-access>
- Data source credit: The Metropolitan Museum of Art, New York.

Every downloaded image must come from an API record with `isPublicDomain` equal to the
boolean `true`. Blank, absent, false, or string values are rejected. Image URLs must be
HTTPS URLs on `images.metmuseum.org`. We prefer the API's smaller primary image for CPU
work and storage economy, falling back to the full primary image only if the smaller URL
is absent. Both catalog URLs are retained. Source images are not replaced with placeholders.

The manifest records CC0 for accepted Open Access images, the museum credit line, the
object page, and original API retrieval time. It is a snapshot of the source's statement
at collection time; successful cached records are not automatically refreshed.

## Schema

| Field group | Main columns | Interpretation |
|---|---|---|
| Identity | `object_id`, `accession_number`, `title`, `object_name` | Object ID is the primary key; accession number remains a string |
| Source labels | `classification`, `medium`, `department` | Cleaned catalog text; medium is not automatically a single material |
| Derived label | `category` | Explicit project grouping based on source classification |
| Artist | `artist`, `artist_role`, `artist_prefix`, `artist_bio`, `artist_nationality`, `artist_begin_date`, `artist_end_date`, `artist_wikidata_url` | Attribution may be anonymous, qualified, or uncertain; nationality is not culture |
| Context | `culture`, `country`, `period`, `dynasty`, `reign` | Retained as provided; missing values remain null |
| Dates | `object_date`, `date_begin`, `date_end`, `date_midpoint`, `date_span`, `date_range_valid` | Display string preserved; midpoint/span are derived only for valid ranges |
| Attribution | `credit_line`, `source`, `source_url`, `image_license`, `is_public_domain` | Traceable object-level credit and rights |
| Images | `primary_image_url`, `small_image_url`, `downloaded_image_url`, `image_path` | Original URLs and project-relative local path |
| Integrity | `image_width`, `image_height`, `image_format`, `image_bytes`, `image_sha256`, `pixel_sha256` | Decoded image quality and duplicate/integrity checks |
| Snapshot | `raw_metadata_path`, `raw_metadata_sha256`, `fetched_at_utc`, `metadata_updated_at` | Cached source provenance, distinct retrieval and source-update times |

Complete raw JSON retains other source fields, including tags, constituent identities,
additional-image URLs, and measurements. Those fields are not flattened prematurely.
The canonical manifest is UTF-8 JSONL with explicit nulls. The CSV copy uses UTF-8 with BOM
for Windows spreadsheet compatibility; empty cells represent missing values. Prefer JSONL
when exact types matter, especially for accession numbers and date strings.

## Inclusion, exclusions, and sampling

The bounded seeded search procedure and category mapping are documented in
`PHASE1_GUIDE.md`. Only one primary image per object is included. Eligibility requires an
explicit public-domain flag, supported classification, source page, usable image URL,
successful decoding, minimum image dimensions, and no duplicate accepted pixel hash.

Each run saves candidate IDs and per-candidate outcomes. Counts of rejected records describe
the attempted candidates, not all search matches. Candidates beyond a fulfilled quota
are not inspected. A fresh API response can change the selected sample even with the same seed.
Failed requests are reattempted on later runs; recovered records can change membership even
when the previously successful records are cached. The archived manifest identifies the
exact sample used for a given analysis.

## Limitations and future evaluation risks

1. The museum collection, its acquisition history, and digitization decisions are selective.
   Public-domain status and available images further restrict coverage of modern works.
2. Search is bounded to the first 10,000 results per query. The first page is always included;
   other pages are sampled. Quotas and classification filtering create additional selection bias.
3. Museum departments use different classification conventions. The explicit sculpture
   grouping combines several source labels; it is a project transformation, not a universal taxonomy.
4. Missing classification is an exclusion criterion. Missingness within the selected set
   cannot estimate missing classification in the full museum catalog.
5. Culture, period, country, and artist attribution can be missing, qualified, or disputed.
   Empty culture does not imply an artwork has no cultural origin. Artist nationality
   does not substitute for culture. Anonymous and workshop attributions need careful handling.
6. Catalog date intervals can be broad. Midpoint plots lose uncertainty, so range-width
   plots accompany them. There is no automatic mapping to labels such as Renaissance.
7. Museum backgrounds, image color, borders, grayscale reproductions, and viewpoints may
   predict categories without demonstrating understanding of the artwork itself.
8. Exact pixel deduplication does not group related prints, alternate crops, copies, sets,
   or multiple photos of the same object. Before modeling, review near-duplicates, accession
   families, artist/constituent identities, and appropriate group-disjoint splits.
9. A classification metric is not a visual-similarity metric. Catalog labels used as
   retrieval relevance proxies must be identified as proxies. Human judgments need their
   own documented protocol.
10. Future metadata prediction must use image-only features for image-only claims. Future
    multimodal retrieval must exclude the evaluation target and direct synonyms from
    metadata inputs when those fields define relevance. Splits and relevance labels do
    not yet exist in this phase.

## Maintenance

Freeze the raw cache, images, config snapshot, candidate list, and manifest together before
later experiments. Create a separate dataset snapshot for refreshed source records, rather
than silently modifying an evaluated dataset. Do not run multiple collectors in the same
project directory. Inspect all `partial` runs and avoid treating a smaller replacement
manifest as the previous complete dataset.
