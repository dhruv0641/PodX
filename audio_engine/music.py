"""Original, deterministic short music cues for local podcast production.

Every sample is synthesized here from oscillators; no third-party recording or
cloud music service is used. Cues are short standalone beds between turns.
"""
import numpy as np


def _tone(frequency: float, time_axis: np.ndarray, start: float, length: float,
          amplitude: float = 1.0) -> np.ndarray:
    relative = time_axis - start
    active = (relative >= 0) & (relative < length)
    envelope = np.zeros_like(time_axis)
    if not np.any(active):
        return envelope
    local = relative[active]
    attack = np.minimum(1.0, local / 0.045)
    decay = np.exp(-1.8 * local / max(length, 0.1))
    release = np.minimum(1.0, (length - local) / 0.18)
    wave = (np.sin(2 * np.pi * frequency * local) +
            0.22 * np.sin(2 * np.pi * frequency * 2 * local) +
            0.08 * np.sin(2 * np.pi * frequency * 3 * local)) / 1.3
    envelope[active] = amplitude * attack * decay * release * wave
    return envelope


def render_music_cue(kind: str, duration_seconds: float,
                     sample_rate: int = 24000) -> np.ndarray:
    """Return a stereo ambient motif with bounded peak and soft edges."""
    if kind not in {"intro", "transition", "outro", "background"}:
        raise ValueError(f"Unsupported music cue: {kind}")
    if not 0 < duration_seconds <= 30:
        raise ValueError("Music duration must be 0-30 seconds")
    count = round(duration_seconds * sample_rate)
    timeline = np.arange(count, dtype=np.float64) / sample_rate
    left = np.zeros(count, dtype=np.float64)
    right = np.zeros(count, dtype=np.float64)

    # A compact C-minor/A-flat-major motif with a soft suspended ending.
    chords = {
        "intro": (261.63, 311.13, 392.00, 587.33),
        "transition": (207.65, 261.63, 311.13, 466.16),
        "outro": (207.65, 261.63, 392.00, 466.16),
        "background": (261.63, 311.13, 392.00, 587.33),
    }
    notes = chords[kind]
    for index, note in enumerate(notes):
        onset = index * min(0.22, duration_seconds / 9)
        tone = _tone(note, timeline, onset, duration_seconds - onset,
                     amplitude=0.075 if index < 3 else 0.045)
        left += tone * (0.9 if index % 2 else 1.0)
        right += tone * (1.0 if index % 2 else 0.9)
    for index, fraction in enumerate((0.08, 0.38, 0.68)):
        onset = duration_seconds * fraction
        if onset + 0.2 >= duration_seconds:
            continue
        chime = _tone(notes[(index + 1) % 4] * 2, timeline, onset,
                      min(0.8, duration_seconds - onset), amplitude=0.045)
        left += chime * (0.75 if index % 2 else 1.0)
        right += chime * (1.0 if index % 2 else 0.75)
    fade_in = np.minimum(1.0, timeline / min(0.12, duration_seconds / 4))
    fade_out = np.minimum(1.0, (duration_seconds - timeline) /
                          min(0.55, duration_seconds / 3))
    output = np.column_stack((left, right)) * (fade_in * fade_out)[:, None]
    peak = float(np.max(np.abs(output)))
    if peak > 0.35:
        output *= 0.35 / peak
    return output.astype(np.float32)
