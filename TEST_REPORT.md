# PodX Comprehensive Test Report

## Video layout editor check — 9 December 2026

- Python suite: **35 passed** (one dependency deprecation warning). Five new layout tests validate bounds, reject malformed layer orders and image paths, verify layer visibility/order, and decode actual landscape, portrait, and square MP4 files to check image placement, background dimming, resolution, and duration. The right-photo-only input case is covered.
- Frontend: TypeScript and Vite production build passed.
- Browser checks: drag, corner resize, keyboard movement, lock/unlock, show/hide, undo/redo, editable host names, background upload, saved-design reload, and all three formats at 1536 × 900, 1280 × 600, and 390 × 844 passed.
- End-to-end export: uploaded four-second audio and SRT; generated customized previews in all three formats with moved photos, background images, and edited names. Exported `design.json` matches the submitted layout. Switching between rendered video and editing preserves audio playback. Viewing an earlier render retains that render's aspect ratio.
- Visual inspection: compared canvas and decoded MP4 frames. Corrected libass/CSS font sizing and waveform visibility. Browser and FFmpeg text shaping and audio visualizers remain different implementations; the rendered preview is the final appearance check.
- Scope: short render and UI regression checks, not a new full-length episode or audio-naturalness evaluation. Existing caption-transcription Windows Application Control limitation is unchanged; episode captions and SRT import are available.

> **Current check (5 December 2026):** 30 Python tests pass and the frontend builds. The supplied script rendered with network sockets blocked using the matching Kokoro v1.0 model and voice bank. A 23:16 full-generation stress run passed its 204-chunk, audio, and memory assertions; its process exited with a temporary SQLite cleanup error. Explicit connection closure and a small cleanup regression test now pass, but the full stress run has not been repeated. A separate 20-minute disk-backed master stress run passed. The new two-host setup has preview and saved-mapping regression tests and was visually checked at wide and narrow desktop sizes. Live hardware polling now avoids a PowerShell subprocess, and GPU and FFmpeg helpers are launched without console windows on Windows. A live segment edit created new segment and master revisions while preserving the previous ones. Injected export and QA failures prevented publication and restored the old segment record. The detailed 12-test table below is historical and does not certify naturalness, ASR, fine-tuning or restart resilience. See [IMPLEMENTATION_STATUS.md](IMPLEMENTATION_STATUS.md).

**Execution Date**: 2026-11-24  
**Harness**: Pytest 9.2.0, Python 3.11.9, Windows AMD64  
**Status**: **12 / 12 Tests Passed (100% Pass Rate)**

---

## 1. Test Execution Summary

| Test Module | Tests Executed | Passed | Failed | Status |
| :--- | :--- | :--- | :--- | :--- |
| `tests/test_api.py` | 4 | 4 | 0 | **PASSED** |
| `tests/test_audio_mastering.py` | 2 | 2 | 0 | **PASSED** |
| `tests/test_database.py` | 3 | 3 | 0 | **PASSED** |
| `tests/test_script_parser.py` | 3 | 3 | 0 | **PASSED** |
| **Total** | **12** | **12** | **0** | **ALL PASSED** |

---

## 2. Detailed Test Case Results

### A. API & Router Integration (`tests/test_api.py`)
- `test_health_check`: Validated `/api/health` returns HTTP 200 with healthy state.
- `test_get_voices`: Verified all 24 seeded voice profiles are returned with required metadata (`M01`–`M12`, `F01`–`F12`).
- `test_hardware_status`: Verified `/api/system/hardware` returns live CPU, RAM, and GPU telemetry.
- `test_chat_conversational_response`: Verified conversational queries return intelligent studio guidance without falsely triggering a background generation job.

### B. Digital Signal Processing & Mastering (`tests/test_audio_mastering.py`)
- `test_high_pass_filter`: Confirmed 80 Hz high-pass Butterworth filter attenuates low-frequency DC rumble (30 Hz) by over 85% while preserving voice formants.
- `test_true_peak_limiting_and_lufs`: Verified brickwall peak limiter strictly clamps signal peaks below -1.0 dBTP ceiling and normalizes loudness within EBU R128 bounds.

### C. Persistent Storage Subsystem (`tests/test_database.py`)
- `test_wal_mode_enabled`: Verified SQLite database initializes with `PRAGMA journal_mode=WAL;`.
- `test_create_and_retrieve_project`: Confirmed project creation, script storage, and schema integrity.
- `test_episode_lifecycle`: Validated status transitions (`pending` -> `generating` -> `completed`), metric updates (LUFS, Peak dBTP), and export artifact persistence.

### D. Script Intelligence & Direction Stripping (`tests/test_script_parser.py`)
- `test_script_header_parsing`: Confirmed parser extracts `TITLE`, `MODE`, `QUALITY`, and speaker tags.
- `test_direction_stripping_and_pause_extraction`: Proved that bracketed directions (`[calm, thoughtful]`), inline laughter `(laughs)`, and asterisks `*whispering*` are completely stripped from spoken speech, while translating `[pause: 1.5s]` into digital silence.
- `test_strict_script_preservation`: Confirmed verbatim preservation of spoken dialogue without unauthorized additions or omissions.

---

## 3. Frontend Production Build Audit

- **Toolchain**: Vite v5.4.21, TypeScript 5.6.3, Tailwind CSS 3.4.15
- **Modules Transformed**: 1,590 modules
- **Bundle Output**:
  - `dist/index.html`: 0.86 kB
  - `dist/assets/index-DTducuxa.css`: 22.80 kB (gzipped: 4.93 kB)
  - `dist/assets/index-DRkLPwev.js`: 259.80 kB (gzipped: 74.77 kB)
- **Status**: **Clean Compilation with Zero TypeScript Errors**
