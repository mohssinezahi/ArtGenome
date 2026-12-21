from io import BytesIO
from unittest.mock import Mock

import pytest
from PIL import Image

from artgenome.client import MetClient
from artgenome.eda import analyze
from artgenome.images import obtain_image
from artgenome.pipeline import export_manifest, ingest, read_manifest, validate
from artgenome.storage import read_json, write_json


def image_bytes(color):
    buffer = BytesIO()
    Image.new("RGB", (96, 80), color).save(buffer, format="JPEG")
    return buffer.getvalue()


def fake_ingestion(tmp_path, config, monkeypatch):
    # These synthetic records exist only under pytest's temporary directory.
    config = {**config, "categories": config["categories"][:1], "per_category": 2}
    client = MetClient(tmp_path, config)
    client.discover = Mock(return_value={"object_ids": list(range(1, 10))})

    def object_record(object_id):
        record = {
            "objectID": object_id,
            "isPublicDomain": True,
            "classification": "Paintings",
            "primaryImageSmall": f"https://images.metmuseum.org/test/{object_id}.jpg",
            "objectURL": f"https://www.metmuseum.org/art/collection/search/{object_id}",
            "title": "Synthetic test only",
            "objectBeginDate": -100,
            "objectEndDate": -50,
        }
        if object_id == 2:
            record["isPublicDomain"] = False
        elif object_id == 3:
            record["primaryImageSmall"] = ""
        elif object_id == 4:
            record["classification"] = ""
        elif object_id == 7:
            record["isPublicDomain"] = None
        elif object_id == 8:
            record["isPublicDomain"] = "true"
        wrapped = {"data": record, "fetched_at_utc": "2026-11-18T00:00:00+00:00"}
        write_json(tmp_path / "data/raw/objects" / f"{object_id}.json", wrapped)
        return wrapped

    def download(url, **kwargs):
        if url.endswith("/5.jpg"):
            return b"not an image"
        return image_bytes("blue" if url.endswith("/9.jpg") else "red")

    client.object = object_record
    client.get_bytes = Mock(side_effect=download)
    monkeypatch.setattr("artgenome.pipeline.MetClient", lambda *args: client)
    return ingest(tmp_path, config), client, config


def test_ingestion_gates_rights_images_labels_and_duplicates(tmp_path, config, monkeypatch):
    summary, client, config = fake_ingestion(tmp_path, config, monkeypatch)
    assert summary["status"] == "complete"
    assert summary["accepted_total"] == 2
    assert summary["attempt_outcomes"]["not_explicitly_public_domain"] == 3
    assert summary["attempt_outcomes"]["duplicate_pixels"] == 1
    assert summary["attempt_outcomes"]["invalid_image_or_metadata"] == 1
    assert read_manifest(tmp_path)["object_id"].tolist() == [1, 9]
    requested_urls = [call.args[0] for call in client.get_bytes.call_args_list]
    assert all(not url.endswith(("/2.jpg", "/7.jpg", "/8.jpg")) for url in requested_urls)
    assert validate(tmp_path, config)["valid"]
    assert not list((tmp_path / "data/images").glob("*.part"))


def test_validation_detects_modified_image(tmp_path, config, monkeypatch):
    _, _, config = fake_ingestion(tmp_path, config, monkeypatch)
    (tmp_path / "data/images/1.jpg").write_bytes(image_bytes("green"))
    result = validate(tmp_path, config)
    assert not result["valid"]
    assert any("changed" in error for error in result["errors"])


def test_validation_detects_modified_catalog_labels(tmp_path, config, monkeypatch):
    _, _, config = fake_ingestion(tmp_path, config, monkeypatch)
    rows = read_manifest(tmp_path).to_dict("records")
    rows[0]["culture"] = "Invented culture"
    export_manifest(tmp_path, rows)
    result = validate(tmp_path, config)
    assert not result["valid"]
    assert any("culture" in error for error in result["errors"])


def test_exhausted_candidates_report_shortfall(tmp_path, config, monkeypatch):
    client = MetClient(tmp_path, config)
    client.discover = Mock(return_value={"object_ids": []})
    monkeypatch.setattr("artgenome.pipeline.MetClient", lambda *args: client)
    summary = ingest(tmp_path, config)
    assert summary["status"] == "partial"
    assert summary["accepted_total"] == 0
    assert all(value == 150 for value in summary["shortfalls"].values())
    assert summary["manifest_sha256"] is None
    assert not (tmp_path / "data/processed/manifest.jsonl").exists()


def test_image_cache_and_corruption_repair(tmp_path, config):
    client = MetClient(tmp_path, config)
    client.get_bytes = Mock(return_value=image_bytes("red"))
    url = "https://images.metmuseum.org/test/1.jpg"
    first, reused = obtain_image(client, 1, url)
    assert not reused
    second, reused = obtain_image(client, 1, url)
    assert reused and first == second and client.get_bytes.call_count == 1
    (tmp_path / "data/images/1.jpg").write_bytes(b"corrupt")
    repaired, reused = obtain_image(client, 1, url)
    assert repaired == first and not reused and client.get_bytes.call_count == 2
    with pytest.raises(ValueError, match="official HTTPS"):
        obtain_image(client, 2, "https://unrelated.example/image.jpg")
    client.close()


def test_eda_handles_missing_fields_and_marks_pilot(tmp_path, config, monkeypatch):
    fake_ingestion(tmp_path, config, monkeypatch)
    summary = analyze(tmp_path)
    assert summary["rows"] == 2
    assert summary["unique_cultures_nonmissing"] == 0
    assert summary["hypothesis_status"] == "pilot_only_insufficient_category_counts"
    assert (tmp_path / "reports/eda/index.html").exists()
    assert (tmp_path / "reports/eda/contact_sheet.jpg").exists()
    assert read_json(tmp_path / "reports/eda/summary.json")["valid_date_ranges"] == 2
