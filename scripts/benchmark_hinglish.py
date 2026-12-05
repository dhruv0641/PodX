"""Create reproducible local audition clips for the two Hinglish host presets."""
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import numpy as np
import psutil
import soundfile as sf

from backend.core.config import settings
from model_providers.kokoro_provider import KokoroTTSProvider


SAMPLES = [
    ("male_devanagari", "hm_omega", "नमस्ते दोस्तों, आज हम AI के बारे में बात करेंगे।"),
    ("female_devanagari", "hf_alpha", "लेकिन क्या AI सच में creative हो सकता है?"),
    ("male_roman", "hm_omega", "Namaste dosto, aaj hum machine learning samjhenge."),
    ("female_roman", "hf_alpha", "Haan, lekin model ko train karne ke liye data chahiye."),
    ("male_technical", "hm_omega", "GPU memory sirf four gigabytes hai, isliye hum short segments banayenge."),
    ("female_technical", "hf_alpha", "Podcast ke subtitles ko audio ke saath synchronize karna zaroori hai."),
]


def main():
    output = settings.PREVIEWS_DIR / "hinglish_benchmark"
    output.mkdir(parents=True, exist_ok=True)
    provider = KokoroTTSProvider(str(settings.MODELS_DIR / "kokoro"))
    if not provider.load():
        raise RuntimeError("Local Kokoro model cannot be loaded")
    process = psutil.Process()
    results = []
    for name, voice, text in SAMPLES:
        start = time.perf_counter()
        audio, rate = provider.synthesize(text, voice)
        wall = time.perf_counter() - start
        if audio.size == 0 or not np.isfinite(audio).all():
            raise RuntimeError(f"Invalid synthesis result for {name}")
        path = output / f"{name}.wav"
        sf.write(path, audio, rate, subtype="PCM_24")
        results.append({
            "name": name, "voice": voice, "text": text, "file": str(path),
            "sample_rate": rate, "duration_seconds": round(len(audio) / rate, 3),
            "render_seconds": round(wall, 3),
            "real_time_factor": round(wall / (len(audio) / rate), 3),
            "process_rss_mb": round(process.memory_info().rss / 1048576, 1),
        })
    manifest = output / "manifest.json"
    manifest.write_text(json.dumps(results, indent=2, ensure_ascii=False), encoding="utf-8")
    print(manifest)
    for result in results:
        print(result["name"], result["voice"], result["duration_seconds"], result["real_time_factor"])


if __name__ == "__main__":
    main()
