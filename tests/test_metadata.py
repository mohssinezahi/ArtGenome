import pytest

from artgenome.metadata import category_matches, clean_text, normalize


@pytest.mark.parametrize("value", [None, "", "  ", "Unknown", "N/A"])
def test_missing_metadata_stays_missing(value):
    assert clean_text(value) is None


def test_classification_requires_explicit_supported_root():
    assert category_matches("Sculpture-Stone", ["Sculpture"])
    assert category_matches(" Paintings ", ["Paintings"])
    assert category_matches("Wood-Sculpture", ["Sculpture", "Wood-Sculpture"])
    assert not category_matches("Wood-Furniture", ["Sculpture", "Wood-Sculpture"])
    assert not category_matches("Paintings|Drawings", ["Paintings"])
    assert not category_matches("", ["Paintings"])
    assert not category_matches("Photographs", ["Paintings"])


@pytest.mark.parametrize(
    "begin,end,valid,midpoint",
    [
        (-500, -400, True, -450),
        (1800, 1850, True, 1825),
        (0, 0, False, None),
        (1900, 1800, False, None),
        (None, 1800, False, None),
        (False, 2, False, None),
    ],
)
def test_date_ranges_preserve_bce_and_reject_unknown_or_reversed(begin, end, valid, midpoint):
    row = normalize(
        {
            "objectID": 1,
            "objectBeginDate": begin,
            "objectEndDate": end,
            "objectDate": "  ca. 1800  ",
            "accessionNumber": "001.02",
        },
        "Paintings",
        "2026-11-18T00:00:00+00:00",
    )
    assert row["date_range_valid"] is valid
    assert row["date_midpoint"] == midpoint
    assert row["object_date"] == "ca. 1800"
    assert row["accession_number"] == "001.02"
