# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

# APEX — Video → After Effects Reconstruction Engine

> Context brief ini dibuat dari dokumen `ContextBrief_ForOpus4.docx` v2.0 (Mei 2026).
> Baca tuntas sebelum mengerjakan sprint apapun.

---

## Status & Bahasa

- **Status saat ini (2026-05-04):** Sprint 0 selesai. Sprint 1 berikutnya — belum ada code Python di repo.
  - Yang sudah ada: `backend/generator/templates/comp.aepx.j2`, `reference/aepx_structure_notes.md`, `reference/sample_simple.aepx` (198 KB, hasil manual Nafiza).
  - Belum ada: `backend/main.py`, `backend/models.py`, `backend/cli.py`, `backend/analyzer/*`, `backend/generator/aepx_generator.py`, `tests/`, `requirements.txt`, venv.
- **Bahasa komunikasi:** default **Bahasa Indonesia** untuk diskusi/jawaban. Identifier kode, docstring, dan commit message tetap Bahasa Inggris.

---

## Apa yang Dibangun

Tools yang menganalisis **video motion grafik yang sudah di-render** dan menghasilkan
**file `.aepx` (After Effects XML project)** yang dapat langsung dibuka dan diedit di Adobe After Effects.

**Masalah yang diselesaikan:** Motion designer punya video MP4 hasil render tapi tidak punya
file `.aep` aslinya. Tools ini mengotomasi proses rekonstruksi secara approximate.

---

## Peran dalam Project

| Aktor | Peran |
|---|---|
| **Nafiza (Owner)** | Project Owner + Tester — menyediakan video test, menjalankan Sprint 0 manual, memvalidasi output |
| **Sonnet 4.6 (PM)** | Project Manager — menyusun context brief & sprint prompts |
| **Opus 4 / Claude Code (Engineer)** | Lead Engineer — mengeksekusi sprint, menulis kode lengkap & runnable |

---

## Aturan Wajib (Jangan Dilanggar)

- Output akhir adalah **`.aepx` (XML)** — BUKAN `.jsx` ExtendScript, BUKAN binary `.aep`
- Semua Python: **type hints wajib**, **module docstring wajib**, gunakan **`pathlib.Path`** bukan `os.path`
- Setiap fungsi harus **COMPLETE dan RUNNABLE** — tidak ada `# implement this later` atau `pass`
- Jika ada ambiguitas, buat asumsi yang masuk akal, dokumentasikan di comment, lanjutkan
- Tujuan: **working approximation**, BUKAN pixel-perfect reconstruction
- Sprint 0 adalah langkah **manual oleh Nafiza** — tidak bisa dikerjakan Claude
- **Tick conversion (After Effects 2026, 30fps):** `TICKS_PER_SECOND = 24000`, jadi `ticks = int((frame / fps) * 24000)` (= 800 ticks/frame pada 30fps). Konstanta ini dipakai di semua keyframe binary `ldat`.

---

## Output File: Format `.aepx`

`.aepx` adalah format XML human-readable milik Adobe — resmi didukung untuk automation workflows.
Bisa dibuka langsung di After Effects seperti file `.aep` biasa.

**Tools untuk generate:** Jinja2 template engine + lxml XML builder
**Template file:** `backend/generator/templates/comp.aepx.j2`

---

## Arsitektur Sistem (3 Layer)

```
L1 FRONTEND   → React 18 + Vite + TailwindCSS
L2 ANALYSIS   → Python 3.11 + FastAPI + OpenCV + scikit-image + FFmpeg + NumPy + Pydantic
L3 GENERATOR  → Python + Jinja2 + lxml → output: .aepx
```

### Data Flow

```
INPUT: video.mp4 (720×720, 30fps)
  ↓
[L2] FFmpeg           → frame JPGs (3fps sampling)
[L2] BG Detector      → background_color_hex
[L2] Object Detector  → per-frame bounding boxes + dominant color
[L2] Motion Tracker   → persistent tracked_id per object (IoU matching)
[L2] Keyframe Detect  → keyframes {timestamp, x, y, w, h, opacity, easing}
[L2] OCR (Sprint 4)   → text regions (optional)
  ↓
analysis.json  (intermediate structured representation)
  ↓
[L3] AEPX Generator   → Jinja2 template + lxml
OUTPUT: reconstructed.aepx  → buka langsung di After Effects
```

---

## Struktur Folder Project

```
C:\Project\APEX\
├── backend/
│   ├── main.py                          # FastAPI (Sprint 5)
│   ├── models.py                        # Pydantic data models
│   ├── cli.py                           # CLI entry point
│   ├── analyzer/
│   │   ├── frame_extractor.py           # Sprint 1
│   │   ├── background_detector.py       # Sprint 1
│   │   ├── object_detector.py           # Sprint 1
│   │   ├── motion_tracker.py            # Sprint 2
│   │   ├── keyframe_detector.py         # Sprint 2
│   │   ├── opacity_analyzer.py          # Sprint 2
│   │   └── text_detector.py             # Sprint 4 (optional)
│   └── generator/
│       ├── aepx_generator.py            # Sprint 3
│       ├── aepx_builder.py              # Sprint 3
│       └── templates/
│           └── comp.aepx.j2             # Sprint 0 + Sprint 3
├── frontend/
│   └── src/                             # Sprint 6
├── reference/
│   ├── sample_simple.aepx               # Sprint 0 output (manual by Nafiza)
│   └── aepx_structure_notes.md          # Sprint 0 output (analisis Claude)
└── tests/
    ├── test_v1.mp4  (medium-high complexity)
    ├── test_v2.mp4  (paling kompleks)
    └── test_v3.mp4  ← START HERE — paling sederhana
```

---

## Sistem Koordinat — WAJIB DIPAHAMI

```
analysis.json  → origin TOP-LEFT  (seperti koordinat layar biasa)
After Effects  → origin CENTER of composition
```

**Konversi wajib dilakukan di `aepx_generator.py` (Sprint 3):**

```python
# Position (center-origin untuk AE)
ae_x = bbox.x + (bbox.w / 2)
ae_y = bbox.y + (bbox.h / 2)

# Scale sebagai persentase
ae_scale_x = (bbox.w / comp_width)  * 100
ae_scale_y = (bbox.h / comp_height) * 100

# Opacity:
#   - DISPLAY value di After Effects UI = 0–100 (jadi *100 saat menampilkan)
#   - BINARY value di keyframe `ldat`/`cdat` = IEEE754 double 0.0–1.0 big-endian
#     (mis. 0%=0x0000000000000000, 100%=0x3ff0000000000000)
# Sprint 3 generator menulis IEEE754 0.0–1.0 ke binary; konversi *100 hanya
# relevan jika menulis nilai display di tempat lain (jarang).
```

---

## Data Models (Pydantic) — Final State Setelah Sprint 2

```python
# models.py
from pydantic import BaseModel
from typing import Optional

class VideoMeta(BaseModel):
    width: int
    height: int
    fps: float
    duration: float
    total_frames: int

class BoundingBox(BaseModel):
    x: float   # top-left origin (pixels)
    y: float
    w: float
    h: float

class DetectedObject(BaseModel):
    id: int
    frame_number: int
    bbox: BoundingBox
    area: float
    color_hex: str        # dominant color e.g. "#E72B06"
    shape_type: str       # "rectangle" | "circle" | "irregular"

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
    opacity: float                  # 0.0 – 1.0
    easing_hint: str                # "ease_in" | "ease_out" | "ease_in_out" | "linear"
    speed_in:  float = 0.0          # px/sec
    speed_out: float = 0.0
    influence_in:  float = 33.0     # bezier influence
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
    tracked_objects: list[TrackedObject] = []   # populated in Sprint 2
```

---

## Test Case Videos

| ID | Resolusi | FPS | Durasi | Prioritas | Karakteristik |
|---|---|---|---|---|---|
| **V3** | 720×720 | 30 | 5.12s | 🎯 **START HERE** | Avg 4.6 obj/frame, BG `#F8F5F2`, Accent `#E72B06` |
| V1 | 720×720 | 30 | 5.12s | Test kedua | Avg 3.2 obj/frame, BG `#F9F6F2`, Accent `#EA2A04` |
| V2 | 720×720 | 30 | 5.12s | Test terakhir | Avg 7.5 obj/frame, dark mono + blue accents |

Semua video adalah "Replit Launch" motion graphics — professional motion design dengan
background solid, shape animasi, teks, dan logo reveal.

---

## Sprint Overview & Dependencies

| Sprint | Nama | Goal | Dependencies |
|---|---|---|---|
| **S0** | Format Recon | Pahami struktur .aepx XML | **Manual oleh Nafiza** (butuh AE) |
| **S1** | Analysis Core | Frame extraction + object detection | S0 complete |
| **S2** | Motion Tracker | Tracking + keyframe detection | S1 output |
| **S3** | AEPX Core | Generate .aepx dari JSON (basic) | **S0 + S1 + S2** wajib selesai |
| **S4** | AEPX Advanced | Easing + OCR text + z-order | S3 |
| **S5** | Backend API | FastAPI wrap seluruh pipeline | S1–S4 |
| **S6** | Frontend | React web UI | S5 running |

> ⚠️ **Sprint 0 wajib dilakukan Nafiza secara manual di Adobe After Effects sebelum Sprint 3 bisa dimulai.**
> Tanpa output Sprint 0, Sprint 3 tidak bisa menghasilkan .aepx yang valid.

### Langkah Sprint 0 (Manual — Nafiza):
1. Buka After Effects → New project → Composition 720×720, 30fps, 5 detik
2. Tambah 2 Solid layer warna berbeda
3. Set beberapa keyframe: Position, Scale, Opacity
4. Tambah 1 Text layer
5. File → Save As → ganti ekstensi jadi `.aepx`
6. Buka `.aepx` di text editor → copy isinya
7. Paste ke Sprint 0 prompt untuk dianalisa Claude

---

## Commands (akan diisi seiring sprint berjalan)

> Belum ada `requirements.txt` atau venv di repo. Saat Sprint 1 dimulai, buat dulu:

```powershell
# Setup environment (Windows PowerShell)
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt   # belum dibuat — Sprint 1 task
```

**Pipeline (target setelah Sprint 1–3):**
```powershell
# 1. Analyze video → analysis.json (Sprint 1+2)
python -m backend.cli analyze tests/test_v3.mp4 -o out/analysis.json

# 2. Generate .aepx dari analysis.json (Sprint 3)
python -m backend.cli generate out/analysis.json -o out/recon.aepx

# 3. End-to-end (Sprint 5: FastAPI)
uvicorn backend.main:app --reload --port 8000
```

**Test (target setelah Sprint 1):**
```powershell
pytest                                    # all tests
pytest tests/test_keyframe_detector.py    # single file
pytest -k "test_iou_match" -v             # single test by pattern
pytest --cov=backend --cov-report=term    # with coverage
```

> ⚠️ **Sebelum menambah lib baru**, update `requirements.txt` dan dokumentasikan alasannya di commit.
> Cek tabel "Referensi Teknis & Library" di bawah — pakai library yang sudah disetujui sebelum mencari alternatif.

---

## Referensi Teknis & Library

| Library/Tool | Kegunaan |
|---|---|
| `opencv-python-headless` | Computer vision, object detection, CSRT tracker |
| `lxml` | Generate/validate XML `.aepx` |
| `jinja2` | Template engine untuk `comp.aepx.j2` |
| `fastapi` | REST API wrapper (Sprint 5) |
| `pydantic` | Data models & validation |
| `ffmpeg` | Frame extraction dari video |
| `scikit-image` | Image analysis |
| `numpy` | Numerical operations |
| `aep-parser` | Memahami struktur internal .aep/.aepx |

**Tracking method:** IoU matching + `cv2.TrackerCSRT_create()`

**Referensi akademik:** Stanford Motion Vectorization (Zhang et al., SIGGRAPH Asia 2023)
→ pipeline kita mengadopsi konsep shape_bank + motion tracking dari paper ini

---

## CAN vs CANNOT

| ✅ Bisa | ❌ Tidak Bisa |
|---|---|
| Generate .aepx yang langsung buka di AE | Tulis binary .aep RIFX |
| Rekonstruksi posisi & skala sebagai keyframe | Recovery easing curve yang persis sama |
| Deteksi warna dominan per objek → solid layer | Recovery gradient fill yang kompleks |
| Multi-layer comp dengan timing dan z-order | Mengetahui plugin AE yang dipakai |
| Opacity animation per layer | Recovery shape path pixel-perfect |
| Text layer via OCR (Sprint 4, opsional) | Recovery font yang persis sama |
| Background layer (full-frame solid) | Recovery pre-comp nesting structure |

---

## Sample `analysis.json` (Referensi Struktur)

```json
{
  "video_path": "tests/test_v3.mp4",
  "video_meta": {
    "width": 720, "height": 720, "fps": 30.0,
    "duration": 5.12, "total_frames": 150
  },
  "background_color_hex": "#F8F5F2",
  "is_gradient_bg": false,
  "frames": [
    {
      "frame_number": 0, "timestamp": 0.0,
      "objects": [
        {
          "id": 0,
          "bbox": {"x": 120, "y": 80, "w": 200, "h": 150},
          "area": 30000,
          "color_hex": "#E72B06",
          "shape_type": "rectangle"
        }
      ]
    }
  ],
  "tracked_objects": [
    {
      "tracked_id": 0, "first_frame": 0, "last_frame": 14,
      "dominant_color_hex": "#E72B06",
      "shape_type": "rectangle",
      "total_frames_visible": 15,
      "keyframes": [
        {
          "frame_number": 0, "timestamp": 0.0,
          "x": 120, "y": 80, "w": 200, "h": 150,
          "opacity": 0.0, "easing_hint": "ease_out",
          "speed_in": 0.0, "speed_out": 45.2
        },
        {
          "frame_number": 9, "timestamp": 0.97,
          "x": 200, "y": 200, "w": 200, "h": 150,
          "opacity": 1.0, "easing_hint": "ease_in_out",
          "speed_in": 43.1, "speed_out": 5.2
        }
      ]
    }
  ]
}
```

---

*Generated from ContextBrief_ForOpus4.docx v2.0 — Mei 2026*
*Project folder: C:\Project\APEX*
