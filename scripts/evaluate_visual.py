"""Real-model smoke/recovery evaluation, not an author-attribution benchmark."""

import io
import json
import time
from pathlib import Path

from PIL import Image, ImageEnhance, ImageOps

from artgenome.similarity import SimilarityEngine, unknown_artist


def main():
    root = Path(__file__).resolve().parents[1]
    engine = SimilarityEngine(root)
    assert engine.status()["indexed"] == 600
    # Fixed, spread-out queries across the saved manifest; no model training.
    trials = []
    for i in [0, 30, 70, 120, 160, 220, 280, 340, 410, 470, 530, 590]:
        row = engine.rows[i]
        with Image.open(engine.path(row)) as original:
            image = ImageOps.exif_transpose(original).convert("RGB")
            w, h = image.size
            image = image.crop((int(w * 0.04), int(h * 0.04), int(w * 0.96), int(h * 0.96)))
            image = ImageEnhance.Brightness(image).enhance(0.85)
            data = io.BytesIO()
            image.save(data, format="JPEG", quality=82)
        start = time.perf_counter()
        result = engine.search(image=data.getvalue(), k=5)
        ids = [r["object_id"] for r in result["matches"]]
        trials.append(
            {
                "object_id": row["object_id"],
                "top_ids": ids,
                "source_rank": ids.index(row["object_id"]) + 1 if row["object_id"] in ids else None,
                "seconds": round(time.perf_counter() - start, 3),
            }
        )
    case = next(r for r in engine.rows if unknown_artist(r))
    case_result = engine.search(object_id=case["object_id"], k=6, known_only=True)
    assert all(
        r["object_id"] != case["object_id"] and not r["unidentified_artist"]
        for r in case_result["matches"]
    )
    evidence = {
        "status": "completed",
        "model": engine.metadata,
        "protocol": "12 fixed catalogue images: 4% border crop, brightness 0.85, JPEG quality 82. Source images remain in the index.",
        "scope": "Known-source recovery / integration check only. No attribution accuracy or generalization claim.",
        "trials": trials,
        "top1_recovery": sum(t["source_rank"] == 1 for t in trials) / len(trials),
        "top5_recovery": sum(t["source_rank"] is not None for t in trials) / len(trials),
        "anonymous_case": case_result,
    }
    folder = root / "reports/visual-search"
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "evaluation.json").write_text(
        json.dumps(evidence, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    print(
        json.dumps(
            {k: v for k, v in evidence.items() if k not in ("trials", "anonymous_case", "model")},
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
