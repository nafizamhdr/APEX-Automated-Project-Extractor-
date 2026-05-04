"""Pydantic data models shared across the APEX pipeline.

These models mirror the structure documented in CLAUDE.md and are the
single source of truth for the JSON contract between the analyzer
(Sprint 1+2+4) and the generator (Sprint 3+4).

Coordinate system: every (x, y, w, h) is in TOP-LEFT origin, pixels.
Conversion to After Effects' center-origin happens in the generator.
"""

from __future__ import annotations

from pydantic import BaseModel, Field


class VideoMeta(BaseModel):
    width: int
    height: int
    fps: float
    duration: float
    total_frames: int


class BoundingBox(BaseModel):
    x: float
    y: float
    w: float
    h: float


class DetectedObject(BaseModel):
    id: int
    frame_number: int
    bbox: BoundingBox
    area: float
    color_hex: str
    shape_type: str  # "rectangle" | "circle" | "irregular"


class FrameAnalysis(BaseModel):
    frame_number: int
    timestamp: float
    frame_path: str
    objects: list[DetectedObject]


class Keyframe(BaseModel):
    frame_number: int
    timestamp: float
    x: float
    y: float
    w: float
    h: float
    opacity: float
    easing_hint: str = "linear"
    speed_in: float = 0.0
    speed_out: float = 0.0
    influence_in: float = 33.0
    influence_out: float = 33.0


class TrackedObject(BaseModel):
    tracked_id: int
    first_frame: int
    last_frame: int
    dominant_color_hex: str
    shape_type: str
    keyframes: list[Keyframe]
    total_frames_visible: int


class AnalysisResult(BaseModel):
    video_path: str
    video_meta: VideoMeta
    background_color_hex: str
    is_gradient_bg: bool
    frames: list[FrameAnalysis]
    total_objects_detected: int
    tracked_objects: list[TrackedObject] = Field(default_factory=list)
