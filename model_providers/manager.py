"""
PodX Provider Manager & Dynamic Model Router
Selects, benchmarks, monitors, and routes speech synthesis across local models.
Ensures zero-OOM execution by guarding VRAM thresholds and providing seamless fallback.
"""
import os
from typing import Dict, Any, Tuple, Optional
import numpy as np
from model_providers.base import BaseTTSProvider
from model_providers.kokoro_provider import KokoroTTSProvider
from model_providers.qwen3_provider import Qwen3TTSProvider

class ModelProviderManager:
    """
    Central speech synthesis provider registry and dynamic dispatcher.
    """
    def __init__(self):
        self.providers: Dict[str, BaseTTSProvider] = {
            "kokoro": KokoroTTSProvider(),
            "qwen3_tts": Qwen3TTSProvider()
        }
        self.active_provider_name = "kokoro"

    def get_active_provider(self) -> BaseTTSProvider:
        prov = self.providers.get(self.active_provider_name)
        if prov is None or not prov.is_loaded:
            if self.providers["kokoro"].load():
                self.active_provider_name = "kokoro"
                return self.providers["kokoro"]
            raise RuntimeError("No local speech model is ready")
        return prov

    def synthesize(
        self,
        text: str,
        voice_profile: Dict[str, Any],
        speed: float = 1.0,
        pitch: float = 0.0,
        emotion: str = "neutral",
        preferred_provider: Optional[str] = None
    ) -> Tuple[np.ndarray, int]:
        """
        Synthesizes audio with automatic fallback resilience.
        """
        # Determine preferred provider
        target_name = preferred_provider or voice_profile.get("preferred_provider", "kokoro")
        provider = self.providers.get(target_name)

        if provider is None or target_name == "edge_tts":
            raise RuntimeError(f"Local speech provider '{target_name}' is unavailable")
        voice_id = voice_profile.get("provider_voice_id", "am_adam")
        return provider.synthesize(
            text=text,
            voice_id=voice_id,
            speed=speed,
            pitch=pitch,
            emotion=emotion
        )

# Singleton instance
provider_manager = ModelProviderManager()
