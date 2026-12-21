"""Synthetic unit fixtures for retrieval contracts; no model download in unit tests."""

import hashlib
import io
import json

import numpy as np
import pytest
from fastapi.testclient import TestClient
from PIL import Image

from artgenome import similarity_api
from artgenome.similarity import MAX_BYTES, MODEL, SimilarityEngine, decode_image, unknown_artist


@pytest.fixture
def engine(tmp_path):
    folder = tmp_path / "data/processed"
    folder.mkdir(parents=True)
    rows = [
        {
            "object_id": i + 1,
            "title": f"Fixture {i}",
            "artist": artist,
            "category": category,
            "is_public_domain": True,
            "date_begin": 1800,
            "date_end": 1810,
            "culture": "",
            "image_path": f"data/images/{i + 1}.jpg",
        }
        for i, (artist, category) in enumerate(
            [
                ("", "Paintings"),
                ("Test Artist", "Paintings"),
                ("Anonymous French", "Drawings"),
                ("Second Artist", "Sculpture"),
            ]
        )
    ]
    raw = "\n".join(json.dumps(r) for r in rows).encode()
    (folder / "manifest.jsonl").write_bytes(raw)
    index = tmp_path / "data/embeddings"
    index.mkdir()
    vectors = np.zeros((4, 512), dtype=np.float32)
    vectors[:, :2] = [[1, 0], [0.9, 0.1], [0.5, 0.5], [0, 1]]
    vectors /= np.linalg.norm(vectors, axis=1, keepdims=True)
    np.savez_compressed(index / "clip.npz", ids=np.array([1, 2, 3, 4]), vectors=vectors)
    (index / "clip.json").write_text(
        json.dumps(
            {
                "model": MODEL,
                "revision": "fixture",
                "manifest_sha256": hashlib.sha256(raw).hexdigest(),
                "created_utc": "fixture",
            }
        )
    )
    return SimilarityEngine(tmp_path)


def test_visual_rank_excludes_query_and_orders_by_cosine(engine):
    result = engine.search(object_id=1)
    assert [r["object_id"] for r in result["matches"]] == [2, 3, 4]
    scores = [r["score"] for r in result["matches"]]
    assert scores == sorted(scores, reverse=True)
    assert not any("image_path" in r for r in result["matches"])


def test_known_artist_and_category_filters(engine):
    assert [r["object_id"] for r in engine.search(object_id=1, known_only=True)["matches"]] == [
        2,
        4,
    ]
    assert [
        r["object_id"] for r in engine.search(object_id=1, category="Paintings")["matches"]
    ] == [2]
    assert engine.search(object_id=1, category="Drawings", known_only=True)["matches"] == []


def test_unknown_means_missing_or_explicitly_anonymous():
    assert unknown_artist({"artist": ""})
    assert unknown_artist({"artist": "Anonymous French"})
    assert not unknown_artist({"artist": "Known Artist", "artist_prefix": "Attributed to"})


def test_metadata_does_not_drive_image_ranking(engine):
    before = engine.search(object_id=1)["matches"]
    for r in engine.rows:
        r["title"] = "Same new title"
        r["artist"] = "Same new name"
    after = engine.search(object_id=1)["matches"]
    assert [(r["object_id"], r["score"]) for r in before] == [
        (r["object_id"], r["score"]) for r in after
    ]


def test_stale_index_refused(engine):
    manifest = engine.root / "data/processed/manifest.jsonl"
    manifest.write_bytes(manifest.read_bytes() + b"\n")
    stale = SimilarityEngine(engine.root)
    assert not stale.status()["ready"]
    with pytest.raises(RuntimeError):
        stale.search(object_id=1)


@pytest.mark.parametrize(
    "kwargs",
    [
        {},
        {"object_id": 999},
        {"object_id": 1, "k": 0},
        {"object_id": 1, "k": 25},
        {"object_id": 1, "image": b"a"},
    ],
)
def test_invalid_queries(engine, kwargs):
    with pytest.raises(ValueError):
        engine.search(**kwargs)


@pytest.mark.parametrize(
    "data",
    [b"", b"not an image", b"x" * (MAX_BYTES + 1)],
    ids=["empty", "invalid", "oversized"],
)
def test_invalid_upload_bytes(data):
    with pytest.raises(ValueError):
        decode_image(data)


def test_upload_is_encoded_and_not_persisted(engine):
    class Encoder:
        def encode(self, images):
            assert images[0].mode == "RGB"
            return engine.vectors[[0]]

    engine.encoder = Encoder()
    image = io.BytesIO()
    Image.new("RGB", (64, 64), "red").save(image, format="PNG")
    before = set(engine.root.rglob("*"))
    result = engine.search(image=image.getvalue())
    assert result["matches"][0]["object_id"] == 1
    assert set(engine.root.rglob("*")) == before


def test_api_validation_and_origin(engine, monkeypatch):
    monkeypatch.setattr(similarity_api, "engine", lambda: engine)
    client = TestClient(similarity_api.app)
    assert client.get("/status").json()["indexed"] == 4
    assert len(client.get("/cases").json()["cases"]) == 2
    assert client.post("/search", json={"object_id": 1}).status_code == 200
    assert client.post("/search", json={"object_id": 1, "invented": True}).status_code == 422
    assert client.post("/upload", content=b"bad").status_code == 422
    assert client.post("/upload", content=b"x" * (MAX_BYTES + 1)).status_code == 413
    assert (
        client.post(
            "/search", json={"object_id": 1}, headers={"Origin": "https://example.com"}
        ).status_code
        == 403
    )
