"""Per-frame object detection.

Pipeline (kept deliberately simple — Sprint 1 needs a working approximation):

1. Build TWO foreground masks and OR them:
   - **Colour mask** — Lab-space distance from the known background.
     Catches saturated shapes (red squares, black cards, coloured logos).
   - **Edge mask** — Canny on grayscale, dilated, holes filled. Catches
     low-contrast shapes whose colour is close to the background
     (e.g. white card on cream bg) but whose outline is crisp.
2. Morphological open then close on the unioned mask to remove speckle
   and seal small gaps.
3. Erode by a few pixels to break thin connectors (e.g. a squiggle
   joining two distinct cards) before contour extraction.
4. ``cv2.findContours`` with RETR_EXTERNAL → bounding box per blob.
5. Drop blobs below ``MIN_AREA_RATIO * frame_area``.
6. For each surviving blob: compute dominant colour (median of pixels
   inside the contour on the *original* frame, not the eroded mask)
   and classify shape via circularity and bbox-fill ratio.

Returns a list of :class:`DetectedObject` with a local 0..N-1 id per
frame; the CLI re-IDs nothing — Sprint 2 motion tracker assigns the
persistent ``tracked_id`` cross-frame.
"""

from __future__ import annotations

from pathlib import Path

import cv2
import numpy as np

from backend.models import BoundingBox, DetectedObject

MIN_AREA_RATIO: float = 0.001
COLOUR_DISTANCE_THRESHOLD: float = 14.0  # Lab units
CANNY_LOW: int = 30
CANNY_HIGH: int = 90
EDGE_DILATE_ITERS: int = 2
CONNECTOR_EROSION_ITERS: int = 2
CIRCULARITY_THRESHOLD: float = 0.78
RECT_FILL_THRESHOLD: float = 0.70


def _hex_to_bgr(hex_str: str) -> tuple[int, int, int]:
    s = hex_str.lstrip("#")
    r = int(s[0:2], 16)
    g = int(s[2:4], 16)
    b = int(s[4:6], 16)
    return (b, g, r)


def _bgr_to_hex(bgr: tuple[int, int, int]) -> str:
    b, g, r = bgr
    return f"#{r:02X}{g:02X}{b:02X}"


def _colour_mask(frame_bgr: np.ndarray, bg_color_hex: str) -> np.ndarray:
    lab = cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2LAB).astype(np.float32)
    bg_bgr = np.uint8([[list(_hex_to_bgr(bg_color_hex))]])
    bg_lab = cv2.cvtColor(bg_bgr, cv2.COLOR_BGR2LAB).astype(np.float32)[0, 0]
    diff = lab - bg_lab[None, None, :]
    distance = np.sqrt(np.sum(diff * diff, axis=2))
    return (distance > COLOUR_DISTANCE_THRESHOLD).astype(np.uint8) * 255


def _edge_mask(frame_bgr: np.ndarray) -> np.ndarray:
    """Canny edges → dilate → fill enclosed regions.

    Catches low-contrast objects (e.g. white-on-cream cards) whose
    outline is sharp even when the bulk colour difference is small.
    """
    gray = cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2GRAY)
    edges = cv2.Canny(gray, CANNY_LOW, CANNY_HIGH)
    kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (3, 3))
    edges = cv2.dilate(edges, kernel, iterations=EDGE_DILATE_ITERS)

    # Flood-fill from frame border to mark "outside" regions, then
    # invert: anything not reachable from the border (i.e. enclosed by
    # an edge ring) is foreground.
    h, w = edges.shape
    flood = edges.copy()
    pad = np.zeros((h + 2, w + 2), dtype=np.uint8)
    cv2.floodFill(flood, pad, (0, 0), 255)
    interior = cv2.bitwise_not(flood)
    return cv2.bitwise_or(edges, interior)


def _foreground_mask(frame_bgr: np.ndarray, bg_color_hex: str) -> np.ndarray:
    """Combined colour + edge mask, cleaned and split at thin connectors."""
    mask = cv2.bitwise_or(
        _colour_mask(frame_bgr, bg_color_hex),
        _edge_mask(frame_bgr),
    )

    kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (5, 5))
    mask = cv2.morphologyEx(mask, cv2.MORPH_OPEN, kernel, iterations=1)
    mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, kernel, iterations=2)

    # Erode to break thin necks (e.g. squiggle connectors) without
    # destroying the bounding-box information of the originals.
    erode_kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (3, 3))
    mask = cv2.erode(mask, erode_kernel, iterations=CONNECTOR_EROSION_ITERS)
    return mask


def _classify_shape(contour: np.ndarray, bbox_area: float) -> str:
    area = float(cv2.contourArea(contour))
    perimeter = float(cv2.arcLength(contour, True))
    if perimeter <= 0 or area <= 0:
        return "irregular"

    circularity = 4.0 * np.pi * area / (perimeter * perimeter)
    if circularity > CIRCULARITY_THRESHOLD:
        return "circle"

    fill_ratio = area / bbox_area if bbox_area > 0 else 0.0
    if fill_ratio > RECT_FILL_THRESHOLD:
        # Rounded rectangles produce many polygon vertices, so we rely
        # on bbox-fill ratio rather than vertex count for the rect class.
        return "rectangle"

    return "irregular"


def _dominant_colour(frame_bgr: np.ndarray, contour: np.ndarray) -> str:
    mask = np.zeros(frame_bgr.shape[:2], dtype=np.uint8)
    cv2.drawContours(mask, [contour], -1, 255, thickness=cv2.FILLED)
    pixels = frame_bgr[mask > 0]
    if pixels.size == 0:
        return "#000000"
    median = np.median(pixels, axis=0).astype(int)
    return _bgr_to_hex((int(median[0]), int(median[1]), int(median[2])))


def detect_objects(
    frame_path: Path,
    frame_number: int,
    background_color_hex: str,
) -> list[DetectedObject]:
    """Detect foreground objects in a single frame."""
    frame = cv2.imread(str(frame_path), cv2.IMREAD_COLOR)
    if frame is None:
        raise RuntimeError(f"Failed to read frame: {frame_path}")

    h, w = frame.shape[:2]
    min_area = MIN_AREA_RATIO * (h * w)

    mask = _foreground_mask(frame, background_color_hex)
    contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)

    detected: list[DetectedObject] = []
    next_id = 0
    for contour in contours:
        area = float(cv2.contourArea(contour))
        if area < min_area:
            continue
        x, y, bw, bh = cv2.boundingRect(contour)
        bbox_area = float(bw * bh)
        if bbox_area <= 0:
            continue
        shape_type = _classify_shape(contour, bbox_area)
        color_hex = _dominant_colour(frame, contour)
        detected.append(
            DetectedObject(
                id=next_id,
                frame_number=frame_number,
                bbox=BoundingBox(x=float(x), y=float(y), w=float(bw), h=float(bh)),
                area=area,
                color_hex=color_hex,
                shape_type=shape_type,
            )
        )
        next_id += 1
    return detected
