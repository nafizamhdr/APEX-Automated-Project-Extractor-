"""Background colour detection.

Strategy: motion-graphics videos in our test set use a solid (or
near-solid) background and animated shapes that mostly stay away from
the frame border. So we sample the outer ``BORDER_RATIO`` strip of each
frame, pool those pixels across all sampled frames, and take the median
in BGR space. The median is robust to occasional shape intrusions into
the border region.

For the gradient flag we compare the *spatial* mean of the top strip
vs the bottom strip in Lab space. A solid background — even one with
JPEG noise — has near-identical means top vs bottom, while a true
gradient has a measurable shift. This is more robust than per-pixel
std, which gets fooled by compression noise on a flat colour.
"""

from __future__ import annotations

from pathlib import Path

import cv2
import numpy as np

BORDER_RATIO: float = 0.05
GRADIENT_LAB_DIFF_THRESHOLD: float = 8.0


def _bgr_to_hex(bgr: tuple[int, int, int]) -> str:
    b, g, r = bgr
    return f"#{r:02X}{g:02X}{b:02X}"


def _border_pixels(frame_bgr: np.ndarray, border_ratio: float) -> np.ndarray:
    """Return an (N, 3) array of BGR pixels from the frame's outer strip."""
    h, w = frame_bgr.shape[:2]
    bw = max(1, int(w * border_ratio))
    bh = max(1, int(h * border_ratio))
    top = frame_bgr[:bh, :, :].reshape(-1, 3)
    bottom = frame_bgr[-bh:, :, :].reshape(-1, 3)
    left = frame_bgr[bh:-bh, :bw, :].reshape(-1, 3) if h > 2 * bh else np.empty((0, 3), dtype=frame_bgr.dtype)
    right = frame_bgr[bh:-bh, -bw:, :].reshape(-1, 3) if h > 2 * bh else np.empty((0, 3), dtype=frame_bgr.dtype)
    return np.concatenate([top, bottom, left, right], axis=0)


def _strip_mean_lab(frame_bgr: np.ndarray, strip: np.ndarray) -> np.ndarray:
    """Return mean Lab triplet for a (N, 3) BGR pixel strip."""
    if strip.size == 0:
        return np.zeros(3, dtype=np.float32)
    bgr = strip.reshape(-1, 1, 3).astype(np.uint8)
    lab = cv2.cvtColor(bgr, cv2.COLOR_BGR2LAB).reshape(-1, 3).astype(np.float32)
    return lab.mean(axis=0)


def detect_background(
    frame_paths: list[Path],
    border_ratio: float = BORDER_RATIO,
) -> tuple[str, bool]:
    """Return (background_color_hex, is_gradient_bg) from a sample of frames.

    Reads up to ``MAX_SAMPLE_FRAMES`` frames evenly spaced across the
    input list to keep memory bounded on long videos.
    """
    MAX_SAMPLE_FRAMES = 30
    if not frame_paths:
        raise ValueError("frame_paths is empty — cannot detect background.")

    if len(frame_paths) > MAX_SAMPLE_FRAMES:
        step = len(frame_paths) / MAX_SAMPLE_FRAMES
        sampled = [frame_paths[int(i * step)] for i in range(MAX_SAMPLE_FRAMES)]
    else:
        sampled = frame_paths

    border_pools: list[np.ndarray] = []
    top_means: list[np.ndarray] = []
    bottom_means: list[np.ndarray] = []
    for path in sampled:
        img = cv2.imread(str(path), cv2.IMREAD_COLOR)
        if img is None:
            continue
        h, _ = img.shape[:2]
        bh = max(1, int(h * border_ratio))
        top_strip = img[:bh, :, :].reshape(-1, 3)
        bottom_strip = img[-bh:, :, :].reshape(-1, 3)
        border_pools.append(_border_pixels(img, border_ratio))
        top_means.append(_strip_mean_lab(img, top_strip))
        bottom_means.append(_strip_mean_lab(img, bottom_strip))

    if not border_pools:
        raise RuntimeError("Failed to read any frames for background detection.")

    pixels = np.concatenate(border_pools, axis=0)
    median_bgr = np.median(pixels, axis=0).astype(int)
    bgr_tuple = (int(median_bgr[0]), int(median_bgr[1]), int(median_bgr[2]))

    top_mean = np.mean(top_means, axis=0)
    bottom_mean = np.mean(bottom_means, axis=0)
    lab_diff = float(np.linalg.norm(top_mean - bottom_mean))
    is_gradient = lab_diff > GRADIENT_LAB_DIFF_THRESHOLD

    return _bgr_to_hex(bgr_tuple), is_gradient
