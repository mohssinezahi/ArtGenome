"""Small filesystem helpers; interrupted writes never replace completed files."""

import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def digest(path: Path) -> str:
    with path.open("rb") as handle:
        return hashlib.file_digest(handle, "sha256").hexdigest()


def write_json(path: Path, value: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(json.dumps(value, ensure_ascii=False, indent=2), encoding="utf-8")
    temporary.replace(path)


def read_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def load_config(path: Path) -> dict:
    config = read_json(path)
    for key in (
        "per_category",
        "candidate_limit",
        "page_size",
        "min_image_side",
        "max_image_bytes",
        "timeout_seconds",
    ):
        if type(config.get(key)) is not int or config[key] < 1:
            raise ValueError(f"{key} must be a positive integer")
    if config["per_category"] > 250:
        raise ValueError("Phase 1 is capped at 250 artworks per category")
    if config["page_size"] > 500 or config["candidate_limit"] > 10000:
        raise ValueError("Met search permits pages <=500 and a search window <=10000")
    if config["candidate_limit"] < config["per_category"]:
        raise ValueError("candidate_limit must be at least per_category")
    if config.get("request_interval_seconds", 0) < 0.1:
        raise ValueError("Use at most 10 requests/second for this small project")
    if type(config.get("retries")) is not int or not 0 <= config["retries"] <= 5:
        raise ValueError("retries must be an integer from 0 to 5")
    if type(config.get("seed")) is not int:
        raise ValueError("seed must be an integer")
    categories = config.get("categories", [])
    if not 1 <= len(categories) <= 4:
        raise ValueError("Select one to four categories")
    names = [category["name"] for category in categories]
    if len(set(names)) != len(names):
        raise ValueError("Category names must be unique")
    for category in categories:
        if not category.get("medium") or not category.get("classification_roots"):
            raise ValueError("Each category needs a medium and classification_roots")
    return config
