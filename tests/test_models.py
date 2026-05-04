"""Smoke tests for the Pydantic data contract.

These tests don't need a real video — they just lock the JSON shape so
the analyzer (Sprint 1+2) and generator (Sprint 3) can't drift apart
silently.
"""

from __future__ import annotations

from backend.models import (
    AnalysisResult,
    BoundingBox,
    DetectedObject,
    FrameAnalysis,
    Keyframe,
    TrackedObject,
    VideoMeta,
)


def _sample_result() -> AnalysisResult:
    obj = DetectedObject(
        id=0,
        frame_number=0,
        bbox=BoundingBox(x=120, y=80, w=200, h=150),
        area=30_000,
        color_hex="#E72B06",
        shape_type="rectangle",
    )
    frame = FrameAnalysis(
        frame_number=0,
        timestamp=0.0,
        frame_path="out/frames/frame_00001.jpg",
        objects=[obj],
    )
    return AnalysisResult(
        video_path="tests/test_v3.mp4",
        video_meta=VideoMeta(width=720, height=720, fps=30.0, duration=5.12, total_frames=150),
        background_color_hex="#F8F5F2",
        is_gradient_bg=False,
        frames=[frame],
        total_objects_detected=1,
    )


def test_analysis_result_roundtrip() -> None:
    result = _sample_result()
    payload = result.model_dump_json()
    restored = AnalysisResult.model_validate_json(payload)
    assert restored == result
    assert restored.tracked_objects == []  # Sprint 2 default


def test_tracked_object_with_keyframes() -> None:
    kf = Keyframe(
        frame_number=0, timestamp=0.0,
        x=120, y=80, w=200, h=150,
        opacity=0.0, easing_hint="ease_out",
        speed_in=0.0, speed_out=45.2,
    )
    tracked = TrackedObject(
        tracked_id=0,
        first_frame=0, last_frame=14,
        dominant_color_hex="#E72B06",
        shape_type="rectangle",
        keyframes=[kf],
        total_frames_visible=15,
    )
    payload = tracked.model_dump_json()
    restored = TrackedObject.model_validate_json(payload)
    assert restored == tracked
    assert restored.keyframes[0].influence_in == 33.0  # default carried through


def test_default_easing_hint_is_linear() -> None:
    kf = Keyframe(frame_number=0, timestamp=0.0, x=0, y=0, w=10, h=10, opacity=1.0)
    assert kf.easing_hint == "linear"
