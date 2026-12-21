"""Local image-to-image research retrieval. Similarity is not attribution."""

from __future__ import annotations

import argparse
import hashlib
import io
import json
import os
import re
import threading
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
from PIL import Image, ImageOps, UnidentifiedImageError

MODEL = "openai/clip-vit-base-patch32"
MAX_BYTES = 8 * 1024 * 1024
MAX_PIXELS = 24_000_000
Image.MAX_IMAGE_PIXELS = MAX_PIXELS
FIELDS = (
    "object_id",
    "title",
    "artist",
    "artist_prefix",
    "artist_role",
    "category",
    "culture",
    "object_date",
    "date_begin",
    "date_end",
    "medium",
    "dimensions",
    "department",
    "credit_line",
    "source_url",
    "image_license",
)


def unknown_artist(row):
    name = str(row.get("artist") or "").strip().casefold()
    return not name or bool(re.search(r"\b(anonymous|unknown|anonyme|inconnu)\b", name))


def clean_record(row):
    result = {key: row.get(key) for key in FIELDS}
    result["unidentified_artist"] = unknown_artist(row)
    return result


def decode_image(data):
    if not data or len(data) > MAX_BYTES:
        raise ValueError("Image vide ou trop volumineuse (maximum 8 Mo).")
    try:
        with Image.open(io.BytesIO(data)) as im:
            if im.format not in ("JPEG", "PNG", "WEBP"):
                raise ValueError("Formats acceptés : JPEG, PNG et WebP.")
            if im.width * im.height > MAX_PIXELS or min(im.size) < 32:
                raise ValueError("Image trop grande ou trop petite (32 pixels minimum).")
            im.load()
            return ImageOps.exif_transpose(im).convert("RGB")
    except (UnidentifiedImageError, OSError, Image.DecompressionBombError) as exc:
        raise ValueError("Le fichier ne contient pas une image lisible.") from exc


def rank_vectors(query, vectors, indices, k):
    if not len(indices):
        return []
    scores = np.clip(vectors[indices] @ query, -1, 1)
    order = np.argsort(-scores, kind="stable")[:k]
    return [(int(indices[i]), float(scores[i])) for i in order]


class ImageEncoder:
    def __init__(self, cache, offline=False, revision=None):
        import torch
        from transformers import CLIPImageProcessor, CLIPModel

        torch.set_num_threads(max(1, min(4, os.cpu_count() or 1)))
        options = dict(cache_dir=str(cache), local_files_only=offline)
        if revision:
            options["revision"] = revision
        self.processor = CLIPImageProcessor.from_pretrained(MODEL, **options)
        self.model = CLIPModel.from_pretrained(MODEL, **options).eval()
        self.revision = self.model.config._commit_hash
        self.torch = torch

    def encode(self, images):
        inputs = self.processor(images=images, return_tensors="pt")
        with self.torch.inference_mode():
            vectors = self.model.get_image_features(**inputs)
            vectors = vectors / vectors.norm(p=2, dim=-1, keepdim=True)
        return vectors.cpu().numpy().astype(np.float32)


class SimilarityEngine:
    def __init__(self, root):
        self.root = Path(root).resolve()
        raw = (self.root / "data/processed/manifest.jsonl").read_bytes()
        self.fingerprint = hashlib.sha256(raw).hexdigest()
        self.rows = [json.loads(line) for line in raw.decode("utf-8").splitlines() if line]
        self.rows = [r for r in self.rows if r.get("is_public_domain") is True]
        self.by_id = {int(r["object_id"]): i for i, r in enumerate(self.rows)}
        self.folder = self.root / "data/embeddings"
        self.cache = self.root / ".cache/models"
        self.encoder = None
        self.lock = threading.Lock()
        self.vectors = None
        self.metadata = {}
        self.load_index()

    def path(self, row):
        target = (self.root / row["image_path"]).resolve()
        if not target.is_relative_to((self.root / "data/images").resolve()):
            raise ValueError("Image hors du catalogue.")
        return target

    def load_index(self):
        meta = self.folder / "clip.json"
        data = self.folder / "clip.npz"
        if not meta.is_file() or not data.is_file():
            return
        metadata = json.loads(meta.read_text(encoding="utf-8"))
        if metadata.get("manifest_sha256") != self.fingerprint or metadata.get("model") != MODEL:
            return
        with np.load(data, allow_pickle=False) as archive:
            ids = archive["ids"]
            vectors = archive["vectors"]
        if list(ids) != [r["object_id"] for r in self.rows]:
            return
        if vectors.shape != (len(self.rows), 512) or not np.isfinite(vectors).all():
            return
        if not np.allclose(np.linalg.norm(vectors, axis=1), 1, atol=1e-4):
            return
        self.vectors = vectors
        self.metadata = metadata

    def status(self):
        return {
            "ready": self.vectors is not None,
            "model": MODEL,
            "indexed": len(self.rows) if self.vectors is not None else 0,
            "unidentified_artist_count": sum(unknown_artist(r) for r in self.rows),
            "model_loaded": self.encoder is not None,
            "metadata": self.metadata,
            "scope": "Similarité visuelle exploratoire ; aucune attribution automatique.",
        }

    def build(self, batch_size=8):
        self.encoder = ImageEncoder(self.cache)
        batches = []
        for start in range(0, len(self.rows), batch_size):
            images = [
                decode_image(self.path(r).read_bytes())
                for r in self.rows[start : start + batch_size]
            ]
            batches.append(self.encoder.encode(images))
            print(f"Indexed {min(start + batch_size, len(self.rows))}/{len(self.rows)}", flush=True)
        vectors = np.concatenate(batches)
        self.folder.mkdir(parents=True, exist_ok=True)
        temp = self.folder / "clip.tmp.npz"
        np.savez_compressed(
            temp, ids=np.array([r["object_id"] for r in self.rows]), vectors=vectors
        )
        temp.replace(self.folder / "clip.npz")
        metadata = {
            "model": MODEL,
            "revision": self.encoder.revision,
            "dimensions": 512,
            "manifest_sha256": self.fingerprint,
            "count": len(self.rows),
            "created_utc": datetime.now(timezone.utc).isoformat(),
            "distance": "cosine",
            "preprocessing": "CLIP resize / center crop / normalization",
            "training": "Pretrained CLIP; no training or artist classifier fitted on this corpus.",
        }
        temp_meta = self.folder / "clip.tmp.json"
        temp_meta.write_text(json.dumps(metadata, indent=2), encoding="utf-8")
        temp_meta.replace(self.folder / "clip.json")
        self.load_index()
        return self.status()

    def search(self, *, object_id=None, image=None, k=12, category=None, known_only=False):
        if self.vectors is None:
            raise RuntimeError(
                "Index absent ou obsolète. Exécuter python -m artgenome.similarity build."
            )
        if (object_id is None) == (image is None):
            raise ValueError("Choisir une œuvre OU une image.")
        if not 1 <= k <= 24:
            raise ValueError("k doit être compris entre 1 et 24.")
        source = None
        if object_id is not None:
            if object_id not in self.by_id:
                raise ValueError("Œuvre introuvable.")
            index = self.by_id[object_id]
            source = self.rows[index]
            query = self.vectors[index]
        else:
            decoded = decode_image(image)
            with self.lock:
                if self.encoder is None:
                    self.encoder = ImageEncoder(
                        self.cache, offline=True, revision=self.metadata["revision"]
                    )
                query = self.encoder.encode([decoded])[0]
        eligible = np.array(
            [
                i
                for i, row in enumerate(self.rows)
                if row["object_id"] != object_id
                and (not category or row["category"] == category)
                and (not known_only or not unknown_artist(row))
            ],
            dtype=int,
        )
        matches = []
        for i, score in rank_vectors(query, self.vectors, eligible, k):
            row = self.rows[i]
            facts = []
            if source:
                if row.get("category") == source.get("category"):
                    facts.append("Même catégorie dans le catalogue du musée.")
                if row.get("culture") and row.get("culture") == source.get("culture"):
                    facts.append("Même culture renseignée dans le catalogue.")
                if max(row["date_begin"], source["date_begin"]) <= min(
                    row["date_end"], source["date_end"]
                ):
                    facts.append("Les intervalles de datation du catalogue se recoupent.")
                else:
                    facts.append("Les intervalles de datation du catalogue ne se recoupent pas.")
            matches.append({**clean_record(row), "score": round(score, 6), "catalog_facts": facts})
        artists = Counter(r["artist"] for r in matches if not r["unidentified_artist"])
        return {
            "query": clean_record(source)
            if source
            else {"title": "Image importée", "object_id": None},
            "matches": matches,
            "searched_count": len(eligible),
            "model": MODEL,
            "index_created_utc": self.metadata["created_utc"],
            "artist_references": [{"name": n, "count": c} for n, c in artists.most_common(6)],
            "interpretation": (
                "Le score cosinus mesure une proximité visuelle CLIP, pas une "
                "probabilité d’auteur. Les noms cités appartiennent aux "
                "références, pas à l’œuvre étudiée."
            ),
            "limitations": [
                "600 œuvres provenant d’un seul musée : couverture limitée.",
                (
                    "Ressemblances possibles de sujet, composition ou couleur ; pas de "
                    "preuve de provenance."
                ),
                "Recadrage central du modèle : les bords et détails fins peuvent être perdus.",
                "Aucun auteur prédit ; expertise et sources documentaires nécessaires.",
            ],
        }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("command", choices=["build", "status"])
    parser.add_argument("--root", type=Path, default=Path.cwd())
    args = parser.parse_args()
    engine = SimilarityEngine(args.root)
    print(json.dumps(engine.build() if args.command == "build" else engine.status(), indent=2))


if __name__ == "__main__":
    main()
