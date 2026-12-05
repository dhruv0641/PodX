"""Offline 20+ minute TTS, checkpoint and mastering stress test.

Repeats the supplied turns for load testing only. The resulting episode is
temporary and is not a listening or content-quality sample.
"""
import json
import socket
import sys
import tempfile
import threading
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import psutil

from backend.core.config import settings
from database.db_manager import DatabaseManager
from workflows import podcast_workflow


def deny_network(*_args, **_kwargs):
    raise RuntimeError("Network access is disabled during stress generation")


def main():
    source = (Path(__file__).resolve().parent.parent /
              "tests/fixtures/user_hinglish_sample.txt").read_text(encoding="utf-8")
    script = "LANGUAGE: Hinglish\n[INTRO MUSIC - 3 seconds]\n" + source * 6
    memory_peak = 0
    stop = threading.Event()
    process = psutil.Process()

    def watch_memory():
        nonlocal memory_peak
        while not stop.wait(0.2):
            memory_peak = max(memory_peak, process.memory_info().rss)

    original_audio = settings.AUDIO_DIR
    original_exports = settings.EXPORTS_DIR
    original_db = podcast_workflow.db_manager
    with tempfile.TemporaryDirectory(prefix="podx_full_stress_", dir=settings.STORAGE_DIR) as temporary:
        root = Path(temporary).resolve()
        if not root.is_relative_to(settings.STORAGE_DIR.resolve()):
            raise RuntimeError("Stress directory escaped PodX storage")
        audio_dir = root / "audio"
        export_dir = root / "exports"
        audio_dir.mkdir()
        export_dir.mkdir()
        settings.AUDIO_DIR = audio_dir
        settings.EXPORTS_DIR = export_dir
        db = DatabaseManager(str(root / "stress.db"))
        db.seed_default_voices(str(settings.BASE_DIR / "configs/voice_profiles.json"))
        podcast_workflow.db_manager = db
        project = db.create_project("Repeated script stress", script)
        episode = db.create_episode(project["id"], "Repeated script stress")
        socket.socket.connect = deny_network
        socket.socket.connect_ex = deny_network
        socket.create_connection = deny_network
        monitor = threading.Thread(target=watch_memory, daemon=True)
        monitor.start()
        started = time.perf_counter()
        try:
            result = podcast_workflow.PodcastProductionWorkflow(episode["id"]).execute()
            elapsed = time.perf_counter() - started
            report = result["qa_report"]
            summary = {
                "duration_seconds": result["duration_seconds"],
                "dialogue_chunks": db.get_episode(episode["id"])["total_segments"],
                "rendered_chunks": db.get_episode(episode["id"])["rendered_segments"],
                "wall_seconds": round(elapsed, 1),
                "peak_python_rss_mb": round(memory_peak / 1048576, 1),
                "lufs": report["integrated_lufs"],
                "true_peak_dbtp": report["true_peak_dbtp"],
                "qa_status": report["status"],
                "duration_delta_seconds": report["checks"]["duration_delta_seconds"],
                "raw_clipped_segments": report["checks"]["raw_clipped_segments"],
            }
            print(json.dumps(summary, indent=2), flush=True)
            assert summary["duration_seconds"] >= 1200
            assert summary["dialogue_chunks"] == summary["rendered_chunks"]
            assert summary["peak_python_rss_mb"] < 2048
            assert not summary["raw_clipped_segments"]
        finally:
            stop.set()
            monitor.join()
            settings.AUDIO_DIR = original_audio
            settings.EXPORTS_DIR = original_exports
            podcast_workflow.db_manager = original_db


if __name__ == "__main__":
    main()
