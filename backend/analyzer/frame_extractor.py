"""Frame extraction via system ffmpeg/ffprobe.

We sample frames at ``SAMPLE_FPS`` (default 3 fps) per the data flow in
CLAUDE.md. Source fps is preserved separately in :class:`VideoMeta`.
ffmpeg is invoked as a subprocess — we deliberately avoid pulling in a
Python wrapper (ffmpeg-python, imageio-ffmpeg) to keep the dep tree thin.

Frame numbering: ``frame_number`` here is the SAMPLED frame index
(0, 1, 2, …) — NOT the original video frame index. ``timestamp`` is the
absolute time in seconds within the source video, derived from the
sampled fps.
"""

from __future__ import annotations

import json
import shutil
import subprocess
from dataclasses import dataclass
from pathlib import Path

from backend.models import VideoMeta

SAMPLE_FPS: float = 3.0


@dataclass
class ExtractedFrame:
    """A single sampled frame on disk."""

    frame_number: int
    timestamp: float
    path: Path


def _ensure_binary(name: str) -> str:
    """Resolve a binary on PATH or raise a helpful error."""
    resolved = shutil.which(name)
    if resolved is None:
        raise RuntimeError(
            f"`{name}` not found on PATH. Install FFmpeg "
            f"(https://ffmpeg.org/download.html) and ensure both "
            f"`ffmpeg` and `ffprobe` are reachable from the shell."
        )
    return resolved


def probe_video(video_path: Path) -> VideoMeta:
    """Read width/height/fps/duration via ffprobe.

    Uses ``avg_frame_rate`` because ``r_frame_rate`` can be a
    container-declared maximum that does not match the actual stream.
    """
    if not video_path.exists():
        raise FileNotFoundError(f"Video not found: {video_path}")

    ffprobe = _ensure_binary("ffprobe")
    cmd = [
        ffprobe,
        "-v", "error",
        "-select_streams", "v:0",
        "-show_entries",
        "stream=width,height,avg_frame_rate,nb_frames,duration:format=duration",
        "-of", "json",
        str(video_path),
    ]
    result = subprocess.run(cmd, capture_output=True, text=True, check=True)
    payload = json.loads(result.stdout)
    stream = payload["streams"][0]

    num_str, den_str = stream["avg_frame_rate"].split("/")
    num, den = int(num_str), int(den_str)
    fps = float(num) / den if den else 0.0

    duration = float(
        stream.get("duration")
        or payload.get("format", {}).get("duration")
        or 0.0
    )

    nb_frames_raw = stream.get("nb_frames")
    if nb_frames_raw and nb_frames_raw != "N/A":
        total_frames = int(nb_frames_raw)
    else:
        total_frames = int(round(duration * fps))

    return VideoMeta(
        width=int(stream["width"]),
        height=int(stream["height"]),
        fps=fps,
        duration=duration,
        total_frames=total_frames,
    )


def extract_frames(
    video_path: Path,
    output_dir: Path,
    sample_fps: float = SAMPLE_FPS,
) -> list[ExtractedFrame]:
    """Extract frames as JPGs at ``sample_fps`` into ``output_dir``.

    Existing files in ``output_dir`` are removed first to ensure the
    returned indices align with the on-disk filenames.
    """
    if not video_path.exists():
        raise FileNotFoundError(f"Video not found: {video_path}")

    ffmpeg = _ensure_binary("ffmpeg")

    if output_dir.exists():
        for old in output_dir.glob("frame_*.jpg"):
            old.unlink()
    output_dir.mkdir(parents=True, exist_ok=True)

    pattern = output_dir / "frame_%05d.jpg"
    cmd = [
        ffmpeg,
        "-y",
        "-loglevel", "error",
        "-i", str(video_path),
        "-vf", f"fps={sample_fps}",
        "-q:v", "2",
        str(pattern),
    ]
    subprocess.run(cmd, capture_output=True, text=True, check=True)

    frames: list[ExtractedFrame] = []
    # ffmpeg's image2 muxer indexes from 1; we re-index to 0-based.
    for path in sorted(output_dir.glob("frame_*.jpg")):
        ffmpeg_index = int(path.stem.split("_")[1])
        idx = ffmpeg_index - 1
        timestamp = idx / sample_fps
        frames.append(ExtractedFrame(frame_number=idx, timestamp=timestamp, path=path))
    return frames
