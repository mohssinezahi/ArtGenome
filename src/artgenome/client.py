"""Bounded, rate-limited Met API access with immutable successful-response caches."""

import hashlib
import json
import logging
import math
import random
import time
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from pathlib import Path

import requests

from artgenome.storage import read_json, utc_now, write_json

API_BASE = "https://collectionapi.metmuseum.org/public/collection"
SEARCH_URL = f"{API_BASE}/v1.1/search"
LOG = logging.getLogger(__name__)


class MetClient:
    def __init__(self, root: Path, config: dict):
        self.root = root
        self.config = config
        self.session = requests.Session()
        self.session.headers["User-Agent"] = "ArtGenome/0.1 (educational dataset research)"
        self.last_request = 0.0
        self.network_requests = 0
        self.cache_hits = 0

    def close(self) -> None:
        self.session.close()

    def get_bytes(self, url: str, params: dict | None = None, max_bytes: int = 20_000_000) -> bytes:
        """Retry connection errors, truncated streams, 429 and 5xx; respect Retry-After."""
        for attempt in range(self.config["retries"] + 1):
            pause = self.config["request_interval_seconds"] - (time.monotonic() - self.last_request)
            if pause > 0:
                time.sleep(pause)
            self.last_request = time.monotonic()
            self.network_requests += 1
            retry_after = 0.0
            try:
                with self.session.get(
                    url, params=params, stream=True, timeout=self.config["timeout_seconds"]
                ) as response:
                    if response.status_code == 429 or response.status_code >= 500:
                        header = response.headers.get("Retry-After", "0")
                        try:
                            retry_after = float(header)
                        except ValueError:
                            try:
                                retry_after = (
                                    parsedate_to_datetime(header) - datetime.now(timezone.utc)
                                ).total_seconds()
                            except (ValueError, TypeError):
                                retry_after = 0
                    response.raise_for_status()
                    content = bytearray()
                    for chunk in response.iter_content(chunk_size=65536):
                        content.extend(chunk)
                        if len(content) > max_bytes:
                            raise ValueError(f"Response exceeds {max_bytes} bytes: {url}")
                    return bytes(content)
            except requests.RequestException as error:
                status = error.response.status_code if error.response is not None else None
                if status is not None and status != 429 and status < 500:
                    raise
                if attempt == self.config["retries"]:
                    raise
                delay = max(2**attempt, retry_after)
                LOG.warning("Request failed (%s); retry in %.1fs", type(error).__name__, delay)
                time.sleep(delay)
        raise RuntimeError("Unreachable retry state")

    def cached_json(self, path: Path, url: str, params: dict | None = None) -> dict:
        if path.exists():
            try:
                cached = read_json(path)
                if isinstance(cached.get("data"), dict):
                    self.cache_hits += 1
                    return cached
            except (ValueError, AttributeError, OSError):
                LOG.warning("Repairing unreadable JSON cache: %s", path)
        payload = json.loads(self.get_bytes(url, params))
        if not isinstance(payload, dict):
            raise ValueError(f"Expected a JSON object from {url}")
        result = {"url": url, "params": params, "fetched_at_utc": utc_now(), "data": payload}
        write_json(path, result)
        return result

    def object(self, object_id: int) -> dict:
        path = self.root / "data/raw/objects" / f"{object_id}.json"
        return self.cached_json(path, f"{API_BASE}/v1/objects/{object_id}")

    def search_page(self, medium: str, offset: int, limit: int) -> dict:
        params = {"medium": medium, "hasImages": "true", "offset": offset, "limit": limit}
        key = hashlib.sha256(json.dumps(params, sort_keys=True).encode()).hexdigest()[:20]
        return self.cached_json(self.root / "data/raw/search" / f"{key}.json", SEARCH_URL, params)

    def discover(self, category: dict, seed: int) -> dict:
        """Sample bounded pages across the reachable search window, then shuffle IDs."""
        size = self.config["page_size"]
        first = self.search_page(category["medium"], 0, size)["data"]
        total = first.get("total")
        if type(total) is not int or total < 0:
            raise ValueError("Search response has no valid total")
        reachable = min(total, 10000)
        page_count = math.ceil(reachable / size)
        budget = math.ceil(self.config["candidate_limit"] / size)
        rng = random.Random(seed)
        # Including page zero avoids wasting the discovery request. Sampling is not global random.
        pages = [0] if page_count else []
        pages += sorted(rng.sample(range(1, page_count), min(max(0, page_count - 1), budget - 1)))
        object_ids = set()
        for page in pages:
            payload = (
                first
                if page == 0
                else self.search_page(
                    category["medium"], page * size, min(size, 10000 - page * size)
                )["data"]
            )
            ids = payload.get("objectIDs") or []
            if not isinstance(ids, list) or any(
                type(value) is not int or value < 1 for value in ids
            ):
                raise ValueError("Search response contains invalid objectIDs")
            object_ids.update(ids)
        ordered = sorted(object_ids)
        rng.shuffle(ordered)
        return {
            "category": category["name"],
            "query_medium": category["medium"],
            "total_matches": total,
            "reachable_matches": reachable,
            "offsets": [page * size for page in pages],
            "seed": seed,
            "object_ids": ordered[: self.config["candidate_limit"]],
        }
