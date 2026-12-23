from __future__ import annotations

import hashlib
from pathlib import Path

import numpy as np
from PIL import Image


def calculate_sha256(file_path: str) -> str:
    path = Path(file_path)
    if not path.exists():
        raise FileNotFoundError(f"File not found: {file_path}")
    sha256 = hashlib.sha256()
    with path.open("rb") as file:
        for chunk in iter(lambda: file.read(1024 * 1024), b""):
            sha256.update(chunk)
    return sha256.hexdigest()


def calculate_sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def calculate_dhash_from_image(pil_or_array, hash_size: int = 8) -> str | None:
    """Compute a 64-bit perceptual difference hash (dHash) as hex string."""
    try:
        if isinstance(pil_or_array, Image.Image):
            gray = pil_or_array.convert("L")
        else:
            arr = np.asarray(pil_or_array)
            if arr.ndim == 3:
                # OpenCV BGR or RGB -> grayscale luminance approximation
                gray = Image.fromarray(arr[:, :, :3].astype(np.uint8)).convert("L")
            else:
                gray = Image.fromarray(arr.astype(np.uint8))

        resample = getattr(Image, "Resampling", Image).LANCZOS
        resized = gray.resize((hash_size + 1, hash_size), resample)
        pixels = np.asarray(resized, dtype=np.int16)
        diff = pixels[:, 1:] > pixels[:, :-1]
        bits = diff.flatten()
        val = 0
        for b in bits:
            val = (val << 1) | int(b)
        hex_len = (hash_size * hash_size) // 4
        return f"{val:0{hex_len}x}"
    except Exception:
        return None


def calculate_dhash_from_path(file_path: str, hash_size: int = 8) -> str | None:
    try:
        with Image.open(file_path) as img:
            return calculate_dhash_from_image(img, hash_size=hash_size)
    except Exception:
        return None


def hamming_distance_hex(hash_a: str | None, hash_b: str | None) -> int | None:
    if not hash_a or not hash_b or len(hash_a) != len(hash_b):
        return None
    try:
        x = int(hash_a, 16) ^ int(hash_b, 16)
        return bin(x).count("1")
    except ValueError:
        return None
