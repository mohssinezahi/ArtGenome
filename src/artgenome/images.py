"""Download source images without re-encoding; verify decoded pixels and content hashes."""

import hashlib
import warnings
from pathlib import Path
from urllib.parse import urlparse

from PIL import Image, ImageOps

from artgenome.client import MetClient
from artgenome.storage import digest


def inspect_image(path: Path, min_side: int) -> dict:
    with warnings.catch_warnings():
        warnings.simplefilter("error", Image.DecompressionBombWarning)
        with Image.open(path) as image:
            image.verify()
        with Image.open(path) as image:
            image.load()
            rgb = ImageOps.exif_transpose(image).convert("RGB")
            width, height = rgb.size
            if min(width, height) < min_side:
                raise ValueError(f"Image smaller than {min_side}px on its shortest side")
            pixel_hash = hashlib.sha256(f"{width}x{height}:".encode() + rgb.tobytes()).hexdigest()
            return {
                "image_width": width,
                "image_height": height,
                "image_format": image.format,
                "image_sha256": digest(path),
                "pixel_sha256": pixel_hash,
                "image_bytes": path.stat().st_size,
            }


def obtain_image(client: MetClient, object_id: int, url: str) -> tuple[dict, bool]:
    parsed = urlparse(url)
    if parsed.scheme != "https" or parsed.hostname != "images.metmuseum.org":
        raise ValueError(f"Expected an official HTTPS Met image URL, got {url}")
    path = client.root / "data/images" / f"{object_id}.jpg"
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        try:
            return inspect_image(path, client.config["min_image_side"]), True
        except (OSError, ValueError, Image.DecompressionBombError, Image.DecompressionBombWarning):
            pass  # Replace a corrupt local copy only after validating its replacement.
    temporary = path.with_suffix(".part")
    try:
        temporary.write_bytes(client.get_bytes(url, max_bytes=client.config["max_image_bytes"]))
        details = inspect_image(temporary, client.config["min_image_side"])
        temporary.replace(path)
        return details, False
    finally:
        temporary.unlink(missing_ok=True)
