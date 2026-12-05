"""Exercise disk-backed mastering for a 20-minute episode without rerunning TTS."""
import json
import sys
import tempfile
import threading
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import psutil
import soundfile as sf

from backend.core.config import settings
from workflows.podcast_workflow import PodcastProductionWorkflow


def main():
    clip = settings.PREVIEWS_DIR / "hinglish_benchmark" / "male_roman.wav"
    if not clip.is_file():
        raise FileNotFoundError("Run scripts/benchmark_hinglish.py first")
    info = sf.info(clip)
    repetitions = int(1200 / (info.duration + 0.45)) + 1
    chunks = [{"index": i, "speaker": "Male", "text": "Mastering stress clip.",
               "audio_path": str(clip), "pause_after": 0.45} for i in range(repetitions)]
    process = psutil.Process()
    peak_rss = 0
    stop = threading.Event()

    def watch_memory():
        nonlocal peak_rss
        while not stop.wait(0.2):
            peak_rss = max(peak_rss, process.memory_info().rss)

    with tempfile.TemporaryDirectory(prefix="podx_stress_") as temporary:
        previous = settings.EXPORTS_DIR
        settings.EXPORTS_DIR = Path(temporary)
        monitor = threading.Thread(target=watch_memory, daemon=True)
        monitor.start()
        started = time.perf_counter()
        try:
            workflow = PodcastProductionWorkflow("stress")
            workflow._validate_continuity(chunks)
            result = workflow._master_and_export(chunks)
            final = {"duration_seconds": result["duration_seconds"],
                     "integrated_lufs": result["integrated_lufs"],
                     "true_peak_dbtp": result["true_peak_dbtp"],
                     "elapsed_seconds": round(time.perf_counter() - started, 2),
                     "peak_python_rss_mb": round(peak_rss / 1048576, 1),
                     "wav_bytes": Path(result["wav"]).stat().st_size}
        finally:
            stop.set()
            monitor.join()
            settings.EXPORTS_DIR = previous
        print(json.dumps(final, indent=2))
        assert final["duration_seconds"] >= 1200
        assert final["peak_python_rss_mb"] < 2048


if __name__ == "__main__":
    main()
