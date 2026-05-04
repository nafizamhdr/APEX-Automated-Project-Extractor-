"""APEX command-line interface.

Sprint 1 only wires up ``analyze`` (video → analysis.json). The
``generate`` subcommand is registered as a stub so the help text shows
the eventual shape; it raises NotImplementedError until Sprint 3 lands.

Usage::

    python -m backend.cli analyze tests/test_v3.mp4 -o out/analysis.json
    python -m backend.cli analyze tests/test_v3.mp4 -o out/analysis.json --frames-dir out/frames
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from backend.analyzer.background_detector import detect_background
from backend.analyzer.frame_extractor import (
    SAMPLE_FPS,
    extract_frames,
    probe_video,
)
from backend.analyzer.object_detector import detect_objects
from backend.models import AnalysisResult, FrameAnalysis


def _cmd_analyze(args: argparse.Namespace) -> int:
    video_path = Path(args.video).resolve()
    output_path = Path(args.output).resolve()
    frames_dir = (
        Path(args.frames_dir).resolve()
        if args.frames_dir
        else output_path.parent / "frames"
    )
    output_path.parent.mkdir(parents=True, exist_ok=True)

    print(f"[analyze] probing {video_path.name} …")
    meta = probe_video(video_path)
    print(
        f"          {meta.width}x{meta.height} @ {meta.fps:.2f} fps, "
        f"{meta.duration:.2f}s ({meta.total_frames} frames)"
    )

    print(f"[analyze] extracting frames @ {args.sample_fps} fps → {frames_dir}")
    extracted = extract_frames(video_path, frames_dir, sample_fps=args.sample_fps)
    print(f"          {len(extracted)} frames sampled.")

    if not extracted:
        print("[analyze] no frames extracted — aborting.", file=sys.stderr)
        return 2

    print("[analyze] detecting background colour …")
    bg_hex, is_gradient = detect_background([f.path for f in extracted])
    print(f"          background = {bg_hex} (gradient={is_gradient})")

    print("[analyze] detecting objects per frame …")
    frames: list[FrameAnalysis] = []
    total_objects = 0
    for ef in extracted:
        objs = detect_objects(ef.path, ef.frame_number, bg_hex)
        total_objects += len(objs)
        frames.append(
            FrameAnalysis(
                frame_number=ef.frame_number,
                timestamp=ef.timestamp,
                frame_path=str(ef.path),
                objects=objs,
            )
        )

    avg_per_frame = total_objects / len(frames) if frames else 0.0
    print(
        f"          {total_objects} objects across {len(frames)} frames "
        f"(avg {avg_per_frame:.2f}/frame)"
    )

    result = AnalysisResult(
        video_path=str(video_path),
        video_meta=meta,
        background_color_hex=bg_hex,
        is_gradient_bg=is_gradient,
        frames=frames,
        total_objects_detected=total_objects,
    )
    output_path.write_text(result.model_dump_json(indent=2), encoding="utf-8")
    print(f"[analyze] wrote {output_path}")
    return 0


def _cmd_generate(args: argparse.Namespace) -> int:
    raise NotImplementedError(
        "generate is a Sprint 3 deliverable — not yet implemented."
    )


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="backend.cli",
        description="APEX — video → After Effects (.aepx) reconstruction.",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    analyze = sub.add_parser("analyze", help="Analyze a video into analysis.json.")
    analyze.add_argument("video", help="Path to input .mp4 (or other ffmpeg-readable format).")
    analyze.add_argument(
        "-o", "--output", required=True,
        help="Path for the resulting analysis.json.",
    )
    analyze.add_argument(
        "--frames-dir", default=None,
        help="Where to dump extracted JPG frames. Defaults to <output dir>/frames.",
    )
    analyze.add_argument(
        "--sample-fps", type=float, default=SAMPLE_FPS,
        help=f"Frame sampling rate (default: {SAMPLE_FPS}).",
    )
    analyze.set_defaults(func=_cmd_analyze)

    generate = sub.add_parser("generate", help="(Sprint 3) Generate .aepx from analysis.json.")
    generate.add_argument("analysis", help="Path to analysis.json.")
    generate.add_argument("-o", "--output", required=True, help="Path for the resulting .aepx.")
    generate.set_defaults(func=_cmd_generate)

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
