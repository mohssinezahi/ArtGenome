"""Orchestrate ingestion and audit the exact collection used by later phases."""

import json
import logging
import platform
from collections import Counter
from importlib.metadata import version
from pathlib import Path
from uuid import uuid4

import pandas as pd
import requests
from PIL import Image

from artgenome.client import MetClient
from artgenome.images import inspect_image, obtain_image
from artgenome.metadata import category_matches, normalize
from artgenome.storage import digest, read_json, utc_now, write_json

LOG = logging.getLogger(__name__)


def export_manifest(root: Path, rows: list[dict]) -> Path:
    output = root / "data/processed"
    output.mkdir(parents=True, exist_ok=True)
    ordered = sorted(rows, key=lambda row: row["object_id"])
    json_path = output / "manifest.jsonl"
    temporary = json_path.with_suffix(".jsonl.tmp")
    temporary.write_text(
        "".join(json.dumps(row, ensure_ascii=False) + "\n" for row in ordered), encoding="utf-8"
    )
    temporary.replace(json_path)
    csv_path = output / "manifest.csv"
    temporary = csv_path.with_suffix(".csv.tmp")
    pd.DataFrame(ordered).to_csv(temporary, index=False, encoding="utf-8-sig")
    temporary.replace(csv_path)
    return json_path


def ingest(root: Path, config: dict) -> dict:
    client = MetClient(root, config)
    run_id = uuid4().hex[:12]
    started = utc_now()
    run_dir = root / "reports/runs" / run_id
    run_dir.mkdir(parents=True, exist_ok=True)
    write_json(run_dir / "config.json", config)
    rows, discoveries = [], []
    seen_ids, seen_pixels = set(), set()
    counts, outcomes = Counter(), Counter()
    reused_images = 0
    consecutive_errors = 0
    fatal_error = None
    try:
        with (run_dir / "attempts.jsonl").open("w", encoding="utf-8") as audit:
            for index, category in enumerate(config["categories"]):
                name = category["name"]
                LOG.info("Discovering %s candidates", name)
                discovery = client.discover(category, config["seed"] + index)
                discoveries.append(discovery)
                write_json(run_dir / "candidates.json", discoveries)
                for object_id in discovery["object_ids"]:
                    if counts[name] >= config["per_category"]:
                        break
                    reason, detail = "accepted", None
                    try:
                        if object_id in seen_ids:
                            reason = "repeated_object_id"
                        else:
                            wrapped = client.object(object_id)
                            record = wrapped["data"]
                            if record.get("objectID") != object_id:
                                reason = "invalid_object_record"
                            elif record.get("isPublicDomain") is not True:
                                reason = "not_explicitly_public_domain"
                            elif not category_matches(
                                record.get("classification"), category["classification_roots"]
                            ):
                                reason = "unsupported_or_missing_classification"
                            elif not record.get("primaryImageSmall") and not record.get(
                                "primaryImage"
                            ):
                                reason = "missing_image_url"
                            elif not record.get("objectURL"):
                                reason = "missing_source_url"
                            else:
                                url = record.get("primaryImageSmall") or record["primaryImage"]
                                details, reused = obtain_image(client, object_id, url)
                                reused_images += int(reused)
                                if details["pixel_sha256"] in seen_pixels:
                                    reason = "duplicate_pixels"
                                else:
                                    row = normalize(record, name, wrapped["fetched_at_utc"])
                                    row.update(details)
                                    row["downloaded_image_url"] = url
                                    row["image_path"] = f"data/images/{object_id}.jpg"
                                    row["raw_metadata_path"] = f"data/raw/objects/{object_id}.json"
                                    row["raw_metadata_sha256"] = digest(
                                        root / row["raw_metadata_path"]
                                    )
                                    rows.append(row)
                                    seen_ids.add(object_id)
                                    seen_pixels.add(details["pixel_sha256"])
                                    counts[name] += 1
                                    if (
                                        counts[name] % 25 == 0
                                        or counts[name] == config["per_category"]
                                    ):
                                        LOG.info(
                                            "%s: %s/%s validated images",
                                            name,
                                            counts[name],
                                            config["per_category"],
                                        )
                    except requests.RequestException as error:
                        reason, detail = "request_failed", str(error)
                        status = error.response.status_code if error.response is not None else None
                        consecutive_errors = 0 if status == 404 else consecutive_errors + 1
                    except (
                        OSError,
                        ValueError,
                        Image.DecompressionBombError,
                        Image.DecompressionBombWarning,
                    ) as error:
                        reason, detail = "invalid_image_or_metadata", str(error)
                    if reason != "request_failed":
                        consecutive_errors = 0
                    outcomes[reason] += 1
                    audit.write(
                        json.dumps(
                            {
                                "object_id": object_id,
                                "category": name,
                                "outcome": reason,
                                "detail": detail,
                            }
                        )
                        + "\n"
                    )
                    audit.flush()
                    if consecutive_errors >= 5:
                        raise RuntimeError(
                            "Five consecutive service failures; rerun to resume from cache"
                        )
                LOG.info("%s finished: %s/%s", name, counts[name], config["per_category"])
    except (requests.RequestException, OSError, ValueError, RuntimeError) as error:
        fatal_error = str(error)
        LOG.error("Ingestion stopped: %s", error)
    finally:
        client.close()
    # A zero-row failed run must not erase an earlier valid dataset.
    manifest = export_manifest(root, rows) if rows else None
    shortfalls = {
        cat["name"]: max(0, config["per_category"] - counts[cat["name"]])
        for cat in config["categories"]
    }
    summary = {
        "run_id": run_id,
        "started_at_utc": started,
        "finished_at_utc": utc_now(),
        "status": "complete" if not any(shortfalls.values()) and not fatal_error else "partial",
        "requested_total": config["per_category"] * len(config["categories"]),
        "accepted_total": len(rows),
        "category_counts": dict(counts),
        "shortfalls": shortfalls,
        "attempt_outcomes": dict(outcomes),
        "fatal_error": fatal_error,
        "network_requests": client.network_requests,
        "json_cache_hits": client.cache_hits,
        "reused_images": reused_images,
        "manifest_sha256": digest(manifest) if manifest else None,
        "config_sha256": digest(run_dir / "config.json"),
        "candidates_sha256": digest(run_dir / "candidates.json") if discoveries else None,
        "python": platform.python_version(),
        "packages": {
            name: version(name)
            for name in ("artgenome", "pandas", "numpy", "Pillow", "plotly", "requests")
        },
    }
    write_json(run_dir / "summary.json", summary)
    write_json(root / "reports/latest_ingestion.json", summary)
    return summary


def read_manifest(root: Path) -> pd.DataFrame:
    path = root / "data/processed/manifest.jsonl"
    if not path.exists():
        raise ValueError("No manifest yet. Run the ingest command first.")
    rows = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line]
    if not rows:
        raise ValueError("Manifest is empty")
    # Construct directly to preserve accession numbers and catalog date strings.
    return pd.DataFrame(rows)


def validate(root: Path, config: dict) -> dict:
    frame = read_manifest(root)
    errors = []
    for column in ("object_id", "pixel_sha256"):
        if frame[column].duplicated().any():
            errors.append(f"Duplicate {column} values")
    for row in frame.to_dict("records"):
        object_id = row["object_id"]
        try:
            image_path = (root / row["image_path"]).resolve()
            raw_path = (root / row["raw_metadata_path"]).resolve()
            if not image_path.is_relative_to(root.resolve()) or not raw_path.is_relative_to(
                root.resolve()
            ):
                raise ValueError("Manifest paths must stay inside the project")
            wrapped = read_json(raw_path)
            raw = wrapped["data"]
            if row["is_public_domain"] is not True or raw.get("isPublicDomain") is not True:
                raise ValueError("Public-domain status must be explicitly true")
            if raw.get("objectID") != object_id:
                raise ValueError("Raw object ID does not match manifest")
            if digest(raw_path) != row["raw_metadata_sha256"]:
                raise ValueError("Raw metadata changed after ingestion")
            expected_metadata = normalize(raw, row["category"], wrapped["fetched_at_utc"])
            for field, expected in expected_metadata.items():
                actual = row[field]
                if expected is None:
                    matches = pd.isna(actual)
                else:
                    matches = actual == expected
                if not matches:
                    raise ValueError(f"Cleaned metadata differs from source: {field}")
            category = next(
                (cat for cat in config["categories"] if cat["name"] == row["category"]), None
            )
            if not category or not category_matches(
                raw.get("classification"), category["classification_roots"]
            ):
                raise ValueError("Catalog classification does not match selected category")
            if row["downloaded_image_url"] not in (
                raw.get("primaryImageSmall"),
                raw.get("primaryImage"),
            ):
                raise ValueError("Image URL does not match raw source metadata")
            if row["source_url"] != raw.get("objectURL"):
                raise ValueError("Object source URL does not match raw metadata")
            actual = inspect_image(image_path, config["min_image_side"])
            if any(actual[key] != row[key] for key in actual):
                raise ValueError("Image content or dimensions changed after ingestion")
        except (
            OSError,
            ValueError,
            KeyError,
            Image.DecompressionBombError,
            Image.DecompressionBombWarning,
        ) as error:
            errors.append(f"Object {object_id}: {error}")
    result = {
        "valid": not errors,
        "rows": len(frame),
        "errors": errors,
        "checked_at_utc": utc_now(),
        "manifest_sha256": digest(root / "data/processed/manifest.jsonl"),
    }
    write_json(root / "reports/validation.json", result)
    return result
