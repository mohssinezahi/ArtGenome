"""Conservative metadata normalization; original API records remain on disk."""

import re

TEXT_FIELDS = {
    "accession_number": "accessionNumber",
    "title": "title",
    "object_name": "objectName",
    "department": "department",
    "artist": "artistDisplayName",
    "artist_role": "artistRole",
    "artist_prefix": "artistPrefix",
    "artist_bio": "artistDisplayBio",
    "artist_nationality": "artistNationality",
    "artist_begin_date": "artistBeginDate",
    "artist_end_date": "artistEndDate",
    "artist_wikidata_url": "artistWikidata_URL",
    "culture": "culture",
    "period": "period",
    "dynasty": "dynasty",
    "reign": "reign",
    "object_date": "objectDate",
    "medium": "medium",
    "classification": "classification",
    "country": "country",
    "dimensions": "dimensions",
    "credit_line": "creditLine",
    "source_url": "objectURL",
    "primary_image_url": "primaryImage",
    "small_image_url": "primaryImageSmall",
    "metadata_updated_at": "metadataDate",
}
MISSING_MARKERS = {"", "unknown", "n/a", "not known", "unidentified", "not available"}


def clean_text(value: object) -> str | None:
    if value is None:
        return None
    cleaned = " ".join(str(value).split())
    return cleaned if cleaned.casefold() not in MISSING_MARKERS else None


def category_matches(classification: object, roots: list[str]) -> bool:
    """Accept exact catalog classes and explicit dash-delimited subclasses only."""
    cleaned = clean_text(classification)
    if not cleaned:
        return False
    standardized = re.sub(r"\s*[-–—]\s*", "-", cleaned).casefold()
    return any(
        standardized == root.casefold() or standardized.startswith(root.casefold() + "-")
        for root in roots
    )


def catalog_year(value: object) -> int | None:
    if value is None or isinstance(value, bool):
        return None
    if isinstance(value, int):
        return value
    if isinstance(value, str) and re.fullmatch(r"-?\d+", value.strip()):
        return int(value)
    return None


def normalize(record: dict, category: str, fetched_at: str) -> dict:
    row = {field: clean_text(record.get(source)) for field, source in TEXT_FIELDS.items()}
    begin = catalog_year(record.get("objectBeginDate"))
    end = catalog_year(record.get("objectEndDate"))
    # 0/0 is commonly an unknown-date placeholder; do not present it as a precise year.
    valid_dates = begin is not None and end is not None and begin <= end and (begin, end) != (0, 0)
    row.update(
        {
            "object_id": record["objectID"],
            "category": category,
            "is_public_domain": record.get("isPublicDomain") is True,
            "date_begin": begin if valid_dates else None,
            "date_end": end if valid_dates else None,
            "date_midpoint": (begin + end) / 2 if valid_dates else None,
            "date_span": end - begin if valid_dates else None,
            "date_range_valid": valid_dates,
            "fetched_at_utc": fetched_at,
            "image_license": "CC0",
            "source": "The Metropolitan Museum of Art",
        }
    )
    return row
