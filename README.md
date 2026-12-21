# ArtGenome — investigation visuelle des œuvres

Importez une œuvre sans auteur connu, retrouvez des références visuellement proches,
comparez leurs sources et construisez un dossier d'investigation. Le moteur CLIP local
compare réellement les images avec un corpus de 600 œuvres du Metropolitan Museum of Art.
Il propose des pistes visuelles, sans attribuer d'auteur ni authentifier une œuvre.

## Lancer l'application complète

```powershell
Set-Location 'D:\Projects\artgenome'
& '.\.venv\Scripts\python.exe' start_research.py
```

Ouvrir **http://127.0.0.1:3010** : importer une image ou sélectionner un des 120 cas
avec artiste absent/anonyme, puis cliquer sur **Rechercher les ressemblances**.
La galerie secondaire reste disponible sur `/collection`.

[Guide de l'investigation, installation du modèle et tests](docs/VISUAL_INVESTIGATION.md).
[Architecture frontend](frontend/README.md).

Le corpus original reste inchangé : 150 peintures, 150 dessins, 150 estampes et
150 sculptures. Les sections suivantes documentent la collecte et l'analyse initiales.
Pour une nouvelle installation, installer d'abord la base ci-dessous, puis les dépendances
de similarité et l'index décrits dans le guide d'investigation.

## Start on this Windows computer

An isolated `.venv` was created using the working Python 3.11 runtime already present in
the sibling Airbnb project. Activation is optional; using its interpreter directly avoids
PowerShell execution-policy problems and the broken Windows Store Python alias.

```powershell
Set-Location 'D:\Projects\artgenome'
& '.\.venv\Scripts\python.exe' -m pytest -q
& '.\.venv\Scripts\python.exe' -m artgenome validate
& '.\.venv\Scripts\python.exe' -m artgenome eda
Start-Process '.\reports\eda\index.html'
Start-Process '.\reports\eda\contact_sheet.jpg'
```

The full collection is complete: **600 validated artworks, 150 per category**, with zero
quota shortfalls. The final EDA and contact sheet are available in `reports/eda/`.
Read [PROJECT_NOTES.md](PROJECT_NOTES.md) for the verified state of this checkout.
The [Phase 1 walkthrough](docs/PHASE1_GUIDE.md) explains the code and research decisions.

## Install in a fresh checkout

Install a working Python 3.11 interpreter first. Python 3.11 is the environment tested here.
The project declares support for Python 3.11–3.13; other supported versions have not been
verified in this checkout. From the project directory:

```powershell
py -3.11 -m venv .venv
& '.\.venv\Scripts\python.exe' -m pip install -r requirements.lock
& '.\.venv\Scripts\python.exe' -m pip install --no-deps -e .
& '.\.venv\Scripts\python.exe' -m pytest -q
```

To recreate the environment specifically in this existing workspace, the working interpreter is:

```powershell
& '..\AIRBNB project\.runtime\python\cpython-3.11-windows-x86_64-none\python.exe' -m venv .venv
& '.\.venv\Scripts\python.exe' -m pip install -r requirements.lock
& '.\.venv\Scripts\python.exe' -m pip install --no-deps -e .
```

Direct dependencies are pinned in `pyproject.toml`. `requirements.lock` additionally records
the exact installed transitive and test dependencies. The lock is version-based, not a
cryptographic package lock. Each collection run also records its Python and library versions.

## Run Phase 1

For a **fresh dataset**, first collect a 20-artwork pilot:

```powershell
& '.\.venv\Scripts\python.exe' -m artgenome run --per-category 5
```

Then expand it to the default 600-artwork target:

```powershell
& '.\.venv\Scripts\python.exe' -m artgenome run
```

The same raw cache and image directory are reused. Successful responses are cached;
valid downloaded images are not downloaded again. A smaller `--per-category` value
rebuilds the current manifest with a smaller sample, so do not rerun the pilot over a
completed collection unless that is intentional. Prior run audit logs remain available.

The default rate is one request per second, with sequential downloads. Allow tens of
minutes for a new collection; the actual duration depends on rejected candidates and
the museum service. The pipeline examines at most 2,000 candidate IDs per category and
does not download the entire museum collection. Use one ingestion process per project directory.

Individual steps are also available:

```powershell
& '.\.venv\Scripts\python.exe' -m artgenome ingest
& '.\.venv\Scripts\python.exe' -m artgenome validate
& '.\.venv\Scripts\python.exe' -m artgenome eda
```

`run` executes all three in that order. `eda` validates the current manifest before making charts.
Paths are relative to the project root, which defaults to the current directory. From another
directory, pass `--root 'D:\Projects\artgenome'`.

## Recognize successful output

For a full collection meeting all quotas, the output includes:

```text
Paintings: 150/150 validated images
Drawings: 150/150 validated images
Prints: 150/150 validated images
Sculpture: 150/150 validated images
```

The ingestion JSON should report `"status": "complete"`, `"accepted_total": 600`, and zero
shortfalls. Validation should report `"valid": true`, `"rows": 600`, and `"errors": []`.
These are acceptance criteria, not guaranteed results from a future API run.

Exit codes: **0** = requested command succeeded, **1** = validation/configuration error,
**2** = incomplete collection. A partial collection can still produce a valid exploratory
report; inspect the ingestion status separately. A run with zero accepted rows preserves
any existing manifest and does not regenerate EDA from that older dataset automatically.

## Files and architecture

```text
artgenome/
├── configs/phase1.json       # quotas, mapping, seed, request and image limits
├── src/artgenome/
│   ├── client.py             # API access, paging, retries, raw JSON cache
│   ├── images.py             # real image downloads, decoding, hashes
│   ├── metadata.py           # missing values, taxonomy, uncertain dates
│   ├── pipeline.py           # collection, audit log, manifest, validation
│   ├── eda.py                # descriptive statistics, charts, sample sheet
│   ├── storage.py            # atomic JSON writes, config, checksums
│   └── cli.py                # four independently executable commands
├── tests/                    # offline tests using clearly synthetic fixtures
├── data/
│   ├── raw/search/           # cached paginated API responses
│   ├── raw/objects/          # complete original catalog records
│   ├── images/               # validated source images, keyed by object ID
│   └── processed/            # manifest.csv and canonical manifest.jsonl
├── reports/
│   ├── runs/<run_id>/        # config, candidates, attempts, summary
│   ├── latest_ingestion.json
│   ├── validation.json
│   └── eda/                  # standalone HTML, CSV tables, actual image samples
├── docs/PHASE1_GUIDE.md
├── docs/DATASET_CARD.md
├── PROJECT_NOTES.md
├── pyproject.toml
└── requirements.lock
```

```mermaid
flowchart LR
    A[Met paginated search] --> B[Bounded seeded candidate sample]
    B --> C[Cached original object records]
    C --> D[Public domain and classification checks]
    D --> E[Image download and Pillow validation]
    E --> F[Exact pixel duplicate checks]
    F --> G[CSV and JSONL manifest]
    G --> H[Offline validation and EDA]
```

The visual investigation application now includes pretrained CLIP image embeddings and cosine-similarity retrieval. No author-attribution model is trained. See docs/VISUAL_INVESTIGATION.md for the implemented workflow and its limits.

## Inspect the reference dataset

1. Read `reports/validation.json` and `reports/latest_ingestion.json` together.
2. Open `reports/eda/index.html` and inspect category counts, missing values, dates,
   cultures, artists, media, and image dimensions. Plotly is embedded for offline use.
3. Open `reports/eda/contact_sheet.jpg`. Follow a few `source_url` values in
   `data/processed/manifest.csv` and compare each image with its museum page.
4. Inspect `reports/eda/completeness_by_category.csv`. Understand why missing culture
   is not evidence of cultural neutrality or an invitation to invent a label.
5. Read `docs/DATASET_CARD.md`, especially sampling bias and remaining near-duplicates.

The first descriptive hypothesis is that culture-field completeness differs by at least
20 percentage points across the four selected categories. Its threshold was specified
before the pilot, and its assessment requires at least 100 valid artworks per category.
It is a sample diagnostic, not a claim about the whole museum or a significance test.

## Failure handling and reproducibility

- HTTP 429, 5xx, and connection/stream failures have bounded exponential retries.
  A server `Retry-After` delay takes precedence. HTTP 403/404 are not retried immediately.
- Five consecutive service failures stop the run. Inspect the audit log and resume later
  if access recovers. Do not increase concurrency to work around denied requests.
- Missing rights, missing images, unsupported labels, corrupt images, undersized images,
  and repeated pixels are logged as explicit rejection reasons.
- Downloads use temporary files. A corrupt local copy is replaced only after a replacement
  validates. The manifest contains source-file and decoded-pixel SHA-256 hashes.
- The cache freezes successful records and search responses. Failed requests are attempted
  again, so recovering candidates can change membership on a later ingestion run. A fresh
  API run may also differ because the museum updates its data. The exact dataset is the
  archived config, candidate list, raw responses, images, and manifest together. Use
  `validate` and `eda` to reproduce analysis of that frozen manifest offline.
- Image hashes catch identical decoded images, not alternate crops, different photos of
  the same object, workshop copies, or editions. These need review before model splits.
- Generated data and large HTML reports are ignored by Git. Do not commit `.venv` or the
  collection accidentally. Small verified summaries can be copied into documentation.

Run local checks with:

```powershell
& '.\.venv\Scripts\python.exe' -m pytest -q
& '.\.venv\Scripts\python.exe' -m ruff check src tests
```

## Sources and credits

Source: **The Metropolitan Museum of Art, New York**. Original credit lines and object-page
URLs are retained for every accepted artwork. Cleaned fields and category groupings are
ArtGenome transformations; the raw metadata remains available for comparison.

- [Official API documentation](https://metmuseum.github.io/): paginated search uses
  `/public/collection/v1.1/search`; details use `/public/collection/v1/objects/{objectID}`.
- [Official Open Access CSV](https://github.com/metmuseum/openaccess): an alternative
  metadata source; it does not include the image files. This implementation uses the API.
- [The Met Open Access initiative](https://www.metmuseum.org/hubs/open-access): source
  information about public-domain images and collection data.

Images are downloaded only when the source object's `isPublicDomain` value is the boolean
`true`. Their manifest license is recorded as CC0 under the Met's Open Access policy.
This educational project is independent and does not imply museum endorsement.
