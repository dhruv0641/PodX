"""
PodX Kokoro-82M Model Provider
High-performance, studio-grade speech synthesis via Kokoro ONNX.
Produces 24 kHz broadcast-ready audio with low memory footprint (~300 MB).
"""
import os
import json
import hashlib
from pathlib import Path
from typing import Dict, Any, Tuple, Optional
import numpy as np
import scipy.signal
from model_providers.base import BaseTTSProvider

class KokoroTTSProvider(BaseTTSProvider):
    provider_name: str = "kokoro"
    sample_rate: int = 24000

    @staticmethod
    def _sha256(path: Path) -> str:
        checksum = hashlib.sha256()
        with path.open("rb") as source:
            for block in iter(lambda: source.read(1024 * 1024), b""):
                checksum.update(block)
        return checksum.hexdigest()

    def __init__(self, model_dir: Optional[str] = None):
        if model_dir is None:
            model_dir = str(Path(__file__).resolve().parent.parent / "models" / "kokoro")
        self.model_dir = Path(model_dir)
        self.onnx_path = self.model_dir / "kokoro-v1.0.onnx"
        self.voices_bin = self.model_dir / "voices-v1.0.bin"
        self.voices_path = self.voices_bin
        self._kokoro_instance = None
        self.is_loaded = False

    def load(self) -> bool:
        if self.is_loaded and self._kokoro_instance is not None:
            return True
        try:
            import kokoro_onnx
            if not self.onnx_path.exists() or not self.voices_path.exists():
                print("[KokoroTTSProvider] Missing matching v1.0 assets. Run scripts/install_kokoro_model.ps1")
                return False
            digest = self._sha256(self.onnx_path)
            if digest != "beb0d1848dee9a49da392cc3df26958d46cfa35d321edf434f52949153f0df3a":
                raise RuntimeError("Kokoro v1.0 model checksum mismatch")
            digest = self._sha256(self.voices_bin)
            if digest != "bca610b8308e8d99f32e6fe4197e7ec01679264efed0cac9140fe9c29f1fbf7d":
                raise RuntimeError("Kokoro v1.0 voice bank checksum mismatch")
            
            self._kokoro_instance = kokoro_onnx.Kokoro(
                model_path=str(self.onnx_path),
                voices_path=str(self.voices_path)
            )
            self.is_loaded = True
            return True
        except Exception as e:
            print(f"[KokoroTTSProvider] Load failure: {e}")
            self.is_loaded = False
            return False

    def unload(self) -> None:
        self._kokoro_instance = None
        self.is_loaded = False

    def synthesize(
        self,
        text: str,
        voice_id: str = "am_adam",
        speed: float = 1.0,
        pitch: float = 0.0,
        emotion: str = "neutral"
    ) -> Tuple[np.ndarray, int]:
        if not self.is_loaded:
            success = self.load()
            if not success:
                raise RuntimeError("Kokoro v1.0 is unavailable; run scripts/install_kokoro_model.ps1")

        valid_voices = {"af_bella", "af_sarah", "af_nicole", "af_sky", "af_alloy", "af_heart", "af_jessica", "af_kore", "am_adam", "am_eric", "am_michael", "am_fenrir", "am_liam", "am_onyx", "am_puck", "bf_emma", "bf_isabella", "bf_alice", "bm_george", "bm_lewis", "hf_alpha", "hf_beta", "hm_omega", "hm_psi"}
        if voice_id not in valid_voices:
            raise ValueError(f"Unknown Kokoro voice: {voice_id}")
        chosen_voice = voice_id
        language = "hi" if voice_id.startswith(("hf_", "hm_")) else "en-us"

        # Generate audio using Kokoro
        samples, sr = self._kokoro_instance.create(
            text=text,
            voice=chosen_voice,
            speed=speed,
            lang=language
        )
        audio = np.array(samples, dtype=np.float32)

        return audio, sr

    def get_memory_footprint_mb(self) -> Dict[str, float]:
        return {
            "vram_mb": 250.0 if self.is_loaded else 0.0,
            "ram_mb": 350.0 if self.is_loaded else 0.0
        }
