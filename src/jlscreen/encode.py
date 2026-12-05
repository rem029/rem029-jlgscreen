"""Turn a captured desktop image into a JPEG the panel accepts (rotated, under the size limit)."""
from __future__ import annotations

import io

import numpy as np
from PIL import Image

MAX_JPEG = 90 * 1024


def to_jpeg(rgb: np.ndarray, rotation: int = 90, quality: int = 85) -> bytes:
    """rgb: HxWx3 uint8 (1920 wide x 462 high). rotation: counter-clockwise degrees (90 fits this panel)."""
    if rotation:
        rgb = np.rot90(rgb, k=rotation // 90)
    img = Image.fromarray(np.ascontiguousarray(rgb), "RGB")
    q = quality
    while True:
        buf = io.BytesIO()
        img.save(buf, "JPEG", quality=q, subsampling=2)  # baseline 4:2:0
        data = buf.getvalue()
        if len(data) <= MAX_JPEG or q <= 20:
            return data
        q -= 10


def bgrx_to_rgb(buf: np.ndarray) -> np.ndarray:
    """XRGB8888 little-endian (bytes B,G,R,X), the usual Linux/Windows desktop format."""
    return buf[:, :, 2::-1]
