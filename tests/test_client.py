import json
from unittest.mock import Mock

import pytest
import requests

from artgenome.client import MetClient


def test_json_cache_reuses_response_and_recovers_corruption(tmp_path, config):
    client = MetClient(tmp_path, config)
    client.get_bytes = Mock(return_value=b'{"objectID": 1}')
    path = tmp_path / "record.json"
    first = client.cached_json(path, "https://example.test/1")
    assert client.cached_json(path, "https://example.test/1") == first
    assert client.get_bytes.call_count == 1
    path.write_text("broken", encoding="utf-8")
    assert client.cached_json(path, "https://example.test/1")["data"]["objectID"] == 1
    assert client.get_bytes.call_count == 2
    client.close()


def test_pagination_is_bounded_and_seeded(tmp_path, config):
    config.update(candidate_limit=1200, page_size=500)
    client = MetClient(tmp_path, config)

    def page(medium, offset, limit):
        assert offset + limit <= 10000
        assert limit <= 500
        return {"data": {"total": 20000, "objectIDs": list(range(offset + 1, offset + limit + 1))}}

    client.search_page = Mock(side_effect=page)
    first = client.discover(config["categories"][0], 42)
    second = client.discover(config["categories"][0], 42)
    assert first == second
    assert len(first["object_ids"]) == len(set(first["object_ids"])) == 1200
    assert first["total_matches"] == 20000
    assert first["reachable_matches"] == 10000
    assert len(first["offsets"]) == 3
    client.close()


def test_empty_search_results(tmp_path, config):
    client = MetClient(tmp_path, config)
    client.search_page = Mock(return_value={"data": {"total": 0, "objectIDs": None}})
    assert client.discover(config["categories"][0], 42)["object_ids"] == []
    client.close()


class Response:
    def __init__(self, status, body=b"ok", headers=None):
        self.status_code = status
        self.body = body
        self.headers = headers or {}

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False

    def raise_for_status(self):
        if self.status_code >= 400:
            response = requests.Response()
            response.status_code = self.status_code
            raise requests.HTTPError("test HTTP failure", response=response)

    def iter_content(self, chunk_size):
        yield self.body


def test_rate_limit_retry_and_size_limit(tmp_path, config, monkeypatch):
    client = MetClient(tmp_path, config)
    sleeps = []
    monkeypatch.setattr("artgenome.client.time.sleep", sleeps.append)
    client.session.get = Mock(
        side_effect=[Response(429, headers={"Retry-After": "2"}), Response(200)]
    )
    assert client.get_bytes("https://example.test") == b"ok"
    assert client.network_requests == 2
    assert 2.0 in sleeps
    client.session.get = Mock(return_value=Response(200, b"1234"))
    with pytest.raises(ValueError, match="exceeds"):
        client.get_bytes("https://example.test", max_bytes=3)
    client.close()


def test_nonretryable_http_error(tmp_path, config):
    client = MetClient(tmp_path, config)
    client.session.get = Mock(return_value=Response(403))
    with pytest.raises(requests.HTTPError):
        client.get_bytes("https://example.test")
    assert client.network_requests == 1
    client.close()


def test_search_uses_current_endpoint_and_explicit_paging(tmp_path, config):
    client = MetClient(tmp_path, config)
    client.get_bytes = Mock(return_value=json.dumps({"total": 0, "objectIDs": []}).encode())
    client.search_page("Paintings", 500, 100)
    url, params = client.get_bytes.call_args.args
    assert url.endswith("/v1.1/search")
    assert params == {"medium": "Paintings", "hasImages": "true", "offset": 500, "limit": 100}
    client.close()
