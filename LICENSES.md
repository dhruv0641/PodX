# PodX — Open Source Licenses & Attributions

PodX currently uses a local Kokoro ONNX speech model and FFmpeg for output. The installed v1.0 ONNX model and voice bank match the SHA-256 hashes in the [official ONNX model release](https://github.com/thewh1teagle/kokoro-onnx/releases/tag/model-files-v1.1). Check license notices for the exact distribution before bundling the weights or FFmpeg binary with an installer.

---

## 1. Audio Engines & Models

- **Kokoro-82M upstream model**: Apache License 2.0 ([official model card](https://huggingface.co/hexgrad/Kokoro-82M)). Local inference uses the matching v1.0 ONNX file and Hindi voice bank from the [official ONNX model release](https://github.com/thewh1teagle/kokoro-onnx/releases/tag/model-files-v1.1).
- **Faster-Whisper Base conversion**: MIT ([official model card](https://huggingface.co/Systran/faster-whisper-base)). Downloaded for QA evaluation, but Windows Application Control blocks the required local runtime libraries, so it is not active in PodX.

Qwen3-TTS, MOSS-TTS and Edge-TTS are not active production providers in this release.

---

## 2. Backend & Digital Signal Processing

- **PodX intro, transition and outro motifs**: Generated locally from oscillator code in `audio_engine/music.py`; no third-party music recording is bundled or required.

- **FastAPI**: MIT License (Copyright (c) Sebastián Ramírez)
- **SQLite**: Public Domain (Dedicated to the public domain by D. Richard Hipp)
- **PyLoudnorm**: MIT License (ITU-R BS.1770-4 implementation by Christian Steinmetz)
- **SoundFile**: BSD 3-Clause License (Copyright (c) Bastian Bechtold)
- **SciPy & NumPy**: BSD 3-Clause Licenses (Copyright (c) SciPy and NumPy Developers)
- **FFmpeg**: Licensing depends on the installed binary and its build options; verify the exact binary before redistribution.

---

## 3. Frontend & User Interface

- **React**: MIT License (Copyright (c) Meta Platforms, Inc.)
- **Vite**: MIT License (Copyright (c) VoidZero Inc. & Vite Contributors)
- **Tailwind CSS**: MIT License (Copyright (c) Tailwind Labs, Inc.)
- **WaveSurfer.js**: BSD 3-Clause License (Copyright (c) katspaugh)
- **Lucide Icons**: ISC License (Copyright (c) Lucide Contributors)
