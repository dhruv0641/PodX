# PodX: local Hinglish podcast engineering plan

Prepared: 5 December 2026. This document records the initial audit and delivery plan. See [implementation status](../IMPLEMENTATION_STATUS.md) for fixes and verification completed after the audit. Model training has not been performed.

Model selection update: the [official Qwen3-TTS 0.6B CustomVoice card](https://huggingface.co/Qwen/Qwen3-TTS-12Hz-0.6B-CustomVoice) does not list Hindi, so it is not a Hinglish upgrade candidate. The currently installed Kokoro v1.0 model and voice bank are SHA-256 verified; [the current comparison](../MODEL_COMPARISON.md) distinguishes tested providers from research candidates.

## 1. Agreed outcome and constraints

Paste a complete Hinglish script once and receive a coherent podcast with one stable male host and one stable female host, natural delivery, correctly interpreted nonspoken directions, and audio suitable for a YouTube editing workflow.

Confirmed user choices:

- Language: Hinglish, including Hindi mixed with English.
- Voices: select two natural existing model voices; no personal voice cloning requirement.
- Execution: all inference, transcription, processing, and any training must run on this PC. No cloud GPU or speech service fallback.
- Sequence: understand the system and produce this plan before implementation.

Verified hardware: NVIDIA RTX 3050 Laptop GPU, 4,096 MiB VRAM; approximately 15.69 GiB physical RAM. Model and dependency downloads may be needed during installation; after provisioning, production must work with external networking blocked. Downloads are preparation, not remote inference.

The achievable target is a measured, reliable production workflow. Perfect emotion recognition, arbitrary-script interpretation, or a universal zero-OOM guarantee cannot be honestly promised. Ambiguity and failed quality checks must be visible and recoverable.

## 2. Current system: evidence rather than advertised status

Reviewed the parser, all model providers, workflow, API routers, both database implementations, mastering/export logic, frontend generation and editing flows, settings and monitoring, training UI/API, configuration, launchers, CI, existing tests, and project documentation. This was a source and runtime audit, not a complete browser interaction or listening certification.

### Checks performed

| Check | Observed result | Meaning |
| --- | --- | --- |
| Existing backend tests | 12 passed; one FastAPI/Starlette client deprecation warning | Existing narrow checks pass; they miss the failures below |
| Frontend TypeScript check and Vite production build | Passed; build written to a temporary directory | Compiles successfully; does not prove that visible controls work |
| Local Kokoro male synthesis | `am_adam`, 24 kHz, 5.38 seconds of audio in 1.89 seconds after load | Actual English synthesis works |
| Local Kokoro female synthesis | `af_bella`, 24 kHz, 5.74 seconds of audio in 1.82 seconds after load | Actual English synthesis works |
| Network guard during those two samples | Python socket connections blocked; no connection attempts observed | These short samples used the local provider; not a full application offline certification |
| Model load | 1.57 seconds for the installed Kokoro assets | One measurement, not a long-form performance promise |
| Local virtual environment | Only pip and setuptools installed | Documented `.venv` is not the working runtime |
| System Python | Python 3.11.9; Kokoro ONNX and API/audio dependencies present | Current working installation depends on global packages |
| Advanced dependencies | Torch, qwen-tts, faster-whisper, PEFT and LangGraph absent in system Python | Advanced model, training, ASR and graph claims are not established |
| Training implementation | `finetuning/` contains no files | Training needs implementation |

API/database tests and fault probes used temporary databases and storage. No production episode was intentionally created or edited. The pre-existing change to `models/.gitkeep` was left untouched. No new model weights were downloaded during this review.

### Reproduced failures

| Priority | Finding | Evidence and consequence |
| --- | --- | --- |
| P0 | `Female:` receives a male voice | `audio_engine/script_parser.py:279` falls back based on whether the label contains `M`; both `Male` and `Female` map to `M01` |
| P0 | `Host 1:` / `Host 2:` dialogue disappears | Header matching at parser line 38 treats both dialogue lines as metadata; probe returned no segments |
| P0 | Inline pause can delete speech or be spoken | `M01: Hi [pause: 1s] there.` returned no segments; a longer line retained `[pause: 1s]` in speech text |
| P0 | Failure status is overwritten | Workflow catches an error, writes `failed`, then `_notify` writes `generating`; injected failure ended with `status=generating`, stage `Failed`, and no error message |
| P0 | Resume destroys its checkpoints | `DatabaseManager.set_episode_segments` deletes and recreates all segments; re-persisting rendered content reset it to pending with no audio path |
| P0 | Audio QA fabricates completeness | `_run_quality_audit` accepted zero duration with fabricated compliant meter values and reported 100% completeness; dynamic range is hardcoded true |
| P0 | Training is simulated | Training endpoint writes epoch 1, loss 1.452 and progress 20%; empty dataset with consent false was accepted by job launch in an isolated probe |
| P1 | Inline emotion is ignored | `M01: [excited] This is wonderful!` became neutral; only directions next to the speaker label affect emotion |
| P1 | Markdown speaker formatting fails | `**Male:** ...` and `**Female:** ...` merged into one narrator turn |
| P1 | Asterisk parsing is incomplete | `Hello **do not read** world.` leaves stray `**` in speech |
| P1 | Legitimate parenthetical speech is lost | `(WHO)` disappears from `World Health Organization (WHO)` |
| P1 | Unknown names silently get incorrect casting | `Rahul` and `Priya` both became `F01`; names are not reliable gender declarations |
| P1 | Regeneration leaves the master stale | Regeneration updates a segment WAV, but does not rebuild the final master, subtitles, or transcript; supplied edits are not persisted into segment text/voice fields |
| P1 | Segment counters are not idempotent | Marking one segment rendered twice increments rendered count twice |
| P1 | Voice design fails and ignores requested gender | `str(tags)` is saved where JSON is expected, producing JSONDecodeError; both genders use male underlying voice IDs |
| P1 | Offline behavior is not enforced | Provider manager silently falls back to online Edge TTS; configuration saying fallback is Kokoro does not control this code |

### Further source-level gaps

- `model_providers/kokoro_provider.py` forces `lang="en-us"`. Its allowed voice list excludes all Hindi voices, although the local voice bank contains `hf_alpha`, `hf_beta`, `hm_omega`, and `hm_psi`. Hindi capability of the installed model/voice combination is still unverified; filenames mix an older ONNX model and a v1.0 voice bank.
- Kokoro receives an emotion argument but does not use it for native emotional conditioning. Its pitch operation changes playback duration and skips/repeats samples; that is not a high-quality, duration-preserving pitch shifter.
- Qwen3 provider raises `NotImplementedError`; model status nevertheless reports it installed. No Chatterbox or MOSS provider exists.
- Configured voice speed and pitch offsets are used in previews but omitted in episode generation; multiple profiles also share underlying voice IDs. Twenty-four labels do not prove twenty-four distinct voices.
- Continuity validation only resamples audio. It does not verify identity, repeated words, missing words, or acoustic drift.
- No ASR comparison, bounded quality retry loop, enforced memory scheduler, durable background worker, or LangGraph execution is present. In-process FastAPI background tasks are not a persistent queue.
- All segment waveforms and multiple full-episode arrays are kept in RAM. Mastering includes a Python loop per sample.
- Reported true peak is a sample-peak measurement. WAV/FLAC use the workflow's 24 kHz mono audio despite documentation claiming 48 kHz stereo. MP3 failure is disguised by returning the WAV path as MP3.
- The current EQ operation subtracts a notch-filtered signal; its response needs measurement before describing it as de-essing. Stereo axes are inconsistent across DSP routines.
- Settings Save only changes React state; the agent monitor uses static Online labels. Quality modes are stored but do not select distinct production behavior. Chat does not reuse returned conversation IDs on subsequent submissions.
- `Settings` does not load the documented environment variables. Native SQLite and SQLAlchemy define diverging schemas; no migration history reconciles them.
- Requirements omit `kokoro-onnx` and `edge-tts`, while the installed global NumPy version is outside the requirements range. Clean installation is not reproducible.
- CORS allows every origin; SPA fallback joins an untrusted path without an explicit containment check. These need local-app request and path tests, not assumptions about safety from localhost binding alone.
- README, implementation status, training guide, model comparison and test report overstate verified functionality. Existing model ratings and speed claims have no benchmark evidence inspected in this audit.

## 3. Intended user workflow

1. Paste or import the whole script in a dedicated Generate Podcast view.
2. Detect turns, show the two host assignments, and display the exact spoken-text preview alongside unspoken directions.
3. Use saved male/female defaults automatically when labels are unambiguous. Resolve unknown labels once in the preview; preserve the mapping for the project.
4. Generate a short audition from actual script lines when choosing the host pair. After defaults are saved, normal scripts require no repeated casting step.
5. Start one durable production job. Show real stages, completed turns, elapsed time and a measured estimate of remaining time.
6. Review only flagged lines if needed. Listen, adjust delivery, or regenerate an individual turn.
7. Download the complete mastered WAV, MP3, subtitles, transcript and QA summary. Updating a segment automatically produces a new consistent master revision.

### Supported input contract

```text
TITLE: AI ko samajhna
LANGUAGE: Hinglish

Male [warm]: Namaste dosto! Aaj hum AI aur human creativity ke baare mein baat karenge.
Female [curious]: Lekin kya AI sach mein creative ho sakta hai?
Male: *takes a breath* Achha sawaal hai. [pause: 0.6s] Chaliye ek example dekhte hain.
Female [excited]: Haan! Yeh example kaafi interesting hai.
```

Also accept `M01/F01`, explicit named-speaker declarations, formatted labels such as `**Male:**`, multiline dialogue, Hindi names, Devanagari dialogue, and a documented JSON schema.

Rules:

- Text inside `*...*`, `**...**`, and supported asterisk direction blocks is nonspoken, as requested. A formatted speaker prefix is structural and handled before this rule. Literal asterisks need an escape convention. Malformed delimiters produce a location-specific warning.
- `[curious]`, `[sad]`, `[warm]`, and supported equivalents are metadata, never spoken words. Unknown bracket directives remain nonspoken and generate a warning.
- `[pause: 0.6s]` creates silence at that exact position, once. Validate finite bounded durations; reject negative, malformed and excessive values.
- `*laughs*` must never be spoken as the word “laughs.” It can affect delivery where supported; adding audible laughter is an explicit optional behavior, not the default.
- Preserve ordinary parenthetical information. Only recognized stage directions, such as `(laughs)`, become metadata; ambiguity is shown in preview.
- Do not infer male/female identity from arbitrary names or the letters in them. Use explicit roles, declared mappings and saved project preferences.
- A plain paragraph with no speaker information cannot reveal the intended two-person turn structure reliably. Require mapping/turn clarification; optional dialogue rewriting would be a separate feature and permission.
- Preserve dialogue and order. Strict mode prohibits silently paraphrasing, adding fillers, or removing meaningful words.

## 4. Hinglish language processing

Maintain separate representations: original source, display dialogue, pronunciation-oriented TTS text, and normalized QA reference. Every transformation retains source offsets and a reason; subtitles preserve the user's wording.

Implement a local normalization layer for Romanized Hindi, Devanagari Hindi, and English within the same turn. Do not send Romanized Hindi blindly through an English phonemizer. Compare mixed-script input with selective Roman-Hindi-to-Devanagari conversion on the benchmark corpus. Never translate or transliterate the entire script indiscriminately.

Handle ambiguous Roman words with context and a correction dictionary: `main` may mean Hindi “मैं” or English “main”; `is`, `to`, and `par` can also be ambiguous. Preserve English technical words such as API, GPU, machine learning, and YouTube. Expand numbers, rupees, dates, percentages, units, abbreviations and names according to context. Keep original orthography in transcripts and expose pronunciation overrides.

Sentence boundaries must handle Hindi danda, ellipses, abbreviations, decimals, quotes and punctuation-free long lines. Prefer complete clauses and short turns over chopping every sentence into isolated speech. Start with an experimental 8–20-second chunk target, bounded by each provider's actual token and duration limits; tune it from listening and memory measurements.

Do not alternate Hindi and English voice identities within a sentence. Language routing must preserve the same host conditioning. If language-specific phonemization or subchunks are necessary, measure joins and identity continuity explicitly.

## 5. Model selection for this PC

Choose by measured Hinglish quality, stable hosts and memory use. No winner has been benchmarked for Hinglish in this review.

| Candidate | Proposed role | Decision gate |
| --- | --- | --- |
| Compatible Kokoro multilingual checkpoint and runtime | First local baseline; audition Hindi male/female presets | Correct Roman/Devanagari Hindi, English terms, no identity changes, tolerable expression |
| Indic Parler-TTS | Main expressive preset-voice candidate; audition Rohit and Divya, with alternatives | CPU/GPU memory and speed fit this PC; mixed-language and emotional delivery pass listening tests |
| Chatterbox Multilingual / Hindi variant | Secondary research candidate if primary candidates fail quality | A suitable distributable two-voice setup exists without requiring user voice cloning; local resource use passes |
| Qwen3-TTS | Excluded from the primary Hinglish route | Official listed languages do not include Hindi; do not assume English quality transfers to Hinglish |
| MOSS-TTS | Deferred comparison only | Revisit only if the smaller candidates cannot meet the target and a specific local variant is viable |

Kokoro documents Hindi female voices `hf_alpha`/`hf_beta` and male voices `hm_omega`/`hm_psi`; its Hindi voice grades also indicate that listening validation matters. Their presence in a voice bank is not evidence that the installed older checkpoint supports them correctly. [Official Kokoro voice inventory](https://huggingface.co/hexgrad/Kokoro-82M/blob/main/VOICES.md).

Indic Parler supports Hindi and English, named speakers and separate speech-description conditioning. Its model card recommends Rohit/Divya for Hindi, but lists Hindi outside the languages with extensively tested emotion-specific support. Mixed Hinglish expression remains our own benchmark question. [Official Indic Parler model card](https://huggingface.co/ai4bharat/indic-parler-tts).

Chatterbox documents multilingual Hindi support and expressive controls. These do not themselves establish a ready-made two-preset host workflow or 4 GB compatibility. [Official Chatterbox repository](https://github.com/resemble-ai/chatterbox).

Qwen differentiates Base, CustomVoice and VoiceDesign variants; instruction control is not identical across sizes. Its official fine-tuning guide currently describes single-speaker Base-model tuning. Those facts make the existing generic Qwen/LoRA claims especially misleading for this Hinglish task. [Qwen model capabilities](https://github.com/QwenLM/Qwen3-TTS), [Qwen training guide](https://github.com/QwenLM/Qwen3-TTS/blob/main/finetuning/README.md).

### Benchmark protocol

- Freeze at least 60 short evaluation turns across Romanized Hindi, Devanagari, mixed English terminology, questions, emotional contrasts, names, numbers, abbreviations and challenging punctuation. Render each with both host candidates.
- Keep separate tuning and evaluation material; include a continuous 3–5-minute dialogue to expose changing accents, awkward turn boundaries and drift.
- Record exact checkpoint revision/checksum, runtime version, device, precision, language processing, voice ID, controls and seed where supported.
- Measure startup time, per-turn latency, real-time factor (render seconds / output seconds), peak RAM, peak VRAM, failures, retry rate, pronunciation errors and human preference.
- Score naturalness, pronunciation, host distinction, tone and continuity separately. Do not invent MOS numbers from a developer impression.
- Select one model and two host identities for an episode. Do not switch provider silently after a failed line.
- Confirm code, weights, voice assets and any later datasets have suitable licenses and required attribution. License tags are a starting point, not a completed asset audit.

## 6. Architecture and implementation boundaries

```mermaid
flowchart TD
    A[Whole script] --> B[Parse turns and nonspoken directions]
    B --> C[Validate two host mappings]
    C --> D[Hinglish pronunciation and delivery plan]
    D --> E[Persistent local production job]
    E --> F[Generate bounded audio chunks]
    F --> G[Local ASR and audio checks]
    G -->|Repairable failure: at most 2 retries| F
    G -->|Unresolved| H[Review required]
    G -->|Accepted| I[Assemble timeline and master audio]
    I --> J[Measure exports and align captions]
    J --> K[Publish consistent local artifacts]
```

Use deterministic code for parsing, casting, normalization, file handling and state transitions. The twelve runtime agent roles from AGENTS.md should be real observable workflow stages, not twelve separate large models consuming memory. Implement the specified LangGraph orchestration with durable checkpoint integration; SQLite job/segment records remain the application source of truth, with one owner for state transitions.

Proposed modules:

- `audio_engine/script_parser.py` plus tokenizer/schema helpers: source-aware parsed turns, spans, pause events, diagnostics and strict preservation.
- `audio_engine/text/`: Hinglish language handling, transliteration adapters, pronunciation dictionary and QA normalization.
- `audio_engine/prosody/`: canonical emotion vocabulary, scope, strength and provider control translation.
- `model_providers/`: capability-aware providers with truthful readiness and per-provider voice bindings.
- `backend/jobs/`: persistent worker, locks/leases, cancellation, restart recovery and resource scheduling.
- `workflows/podcast_workflow.py`: durable graph transitions and bounded retries.
- `audio_engine/qa/`: ASR, text comparison, duration/silence/identity checks and evidence reports.
- `audio_engine/mastering/`: file-oriented assembly, DSP, metering and exports.
- `finetuning/`: dataset validation, preparation, trainer adapters, evaluation, checkpoint registry and promotion.

Provider contracts must report supported languages, voice inventory, native sample rate, style controls, reference-audio requirements, training capability, online/offline requirements and bounded chunk limits. Unsupported controls must be reported as unsupported, not silently treated as implemented.

Persist immutable script revisions, source spans, host mappings, normalization versions, model revisions, generation parameters, actual provider/device, segment attempts, audio hashes, QA evidence and export revisions. Consolidate database ownership and add versioned migrations with backup/restore validation.

## 7. Tone and conversation direction

Explicit tags override inferred delivery; inferred delivery overrides a conservative host default. Support turn-level and inline scope, so a mid-turn `[serious]` applies from that point without rewriting the words.

Begin with a compact vocabulary: neutral, warm, curious, excited, serious, sad, reassuring, playful and whisper. Add Hindi/Hinglish aliases through a versioned mapping. Separate emotion from pace, emphasis and pause instructions. Unknown or conflicting tags become diagnostics.

For untagged text, use punctuation and bounded context rules first. A local semantic classifier is optional only if it improves benchmark results and fits the machine; it may return annotations with source ranges, never replacement dialogue. Low-confidence inference should stay neutral.

Map delivery to native conditioning where the chosen model supports it. Preserve the named speaker component of style descriptions. Avoid heavy pitch manipulation as an emotion substitute. If a duration-preserving pitch operation is retained, test its artifacts and keep its range small.

Plan pauses by syntax and turn intent. The existing 300–800 ms conversational range is an initial tuning range, not a compulsory gap after every sentence. Respect explicit pauses, avoid duplicated pauses, retain natural breaths, and do not automatically add music, laughter or filler words.

## 8. Reliable long-form production on limited hardware

- One heavy inference or training task at a time. Serialize preview, episode generation, ASR and training through a shared resource scheduler.
- Measure actual available memory before loading and during generation. Treat 3.4 GiB GPU use as an initial admission budget with adjustable display headroom, not proof that an allocation can never fail. Reserve RAM for Windows and the browser; use measured limits rather than filling 16 GB.
- Prefer CPU execution for small models when it is competitive. CPU fallback must retain the same model and host identity and be benchmarked. If no viable local execution exists, fail clearly; never call Edge TTS.
- Keep waveform files on disk and only bounded working chunks in memory. Stream assembly and mastering or use FFmpeg file pipelines. Avoid concatenating many full-length arrays.
- Generate content-addressed cache keys from script span/text, normalized TTS text, host, provider/checkpoint, language, prosody, seed and relevant pipeline versions.
- Upsert segments without deleting completed work. Verify cached file hashes and audio headers before reuse. Changed text or voice invalidates only affected segments and dependent outputs.
- Use atomic file writes, transactional completion, worker leases and startup reconciliation of interrupted jobs. Keep error details; progress notifications must not mutate terminal states.
- Regeneration creates a new segment revision, persists all edits, revalidates that segment, then rebuilds the master and all dependent captions/metadata. Keep the prior master playable until replacement is complete.
- Persist progress events for SSE reconnection. Support cancel/resume, duplicate-submit protection, bounded retries and disk-space checks. Compute counts from state transitions or queries rather than repeated increments.

No execution-time promise should be published before the Hinglish benchmark. The short English samples above are not a 30-minute throughput estimate.

## 9. Genuine fine-tuning plan

### What tuning can and cannot address

Parsing directions, assigning male/female roles, implementing pause events and ensuring complete exports are software responsibilities. Training the speech model cannot repair those bugs.

For the chosen preset voices, first measure whether model selection, language normalization and native delivery controls meet the target. Fine-tuning is a separate quality experiment for persistent pronunciation, accent, expression or continuity deficiencies. Selecting presets avoids collecting personal voice-cloning samples, but does not supply a training corpus automatically.

A script alone is insufficient for supervised speech fine-tuning. Real improvement requires aligned audio/transcripts, and expression learning additionally requires useful delivery descriptions or labels. Adapting on unrelated speakers may change the chosen preset identities. Do not train on arbitrary recordings and claim the original host voices were preserved.

### Dataset gate

1. Select an appropriately licensed Hindi–English speech dataset with documented speakers and, ideally, real mixed-language utterances. If no suitable source exists, mark data acquisition as unresolved rather than fabricating training examples or consent.
2. Record source, license, permitted uses, speaker/provenance information, file hashes, transcript, language spans, style annotations and preprocessing version.
3. Preserve raw audio. Prepare model-specific copies at the checkpoint's required sample rate; do not force every model to 24 kHz.
4. Reject corrupt, clipped, overlapping-speaker and music-contaminated samples. Use conservative VAD trimming, retaining consonants and breaths. Estimate SNR where meaningful and manually inspect borderline samples; automatic SNR estimates are not ground truth.
5. Start with roughly 3–12-second aligned utterances, adjusted to the selected training recipe. Verify English terms, Hindi spellings and mixed-language boundaries against the recording.
6. Split by recording/session and source to prevent near-duplicate leakage. If adapting a fixed speaker, retain that speaker in separate recording splits; use held-out speakers only for a generalization experiment. A provisional 80/10/10 split is reasonable if each group has sufficient coverage.
7. A 30–60-minute clean subset per target voice/style is a pilot planning range, not a promise of adequate final quality. Expand only after measuring deficiencies. Preserve a fixed real-audio evaluation set independent of generated training material.

### Training feasibility gate: this PC only

Parler provides an upstream training path with audio, transcript and description inputs. That is a basis for investigation, not proof that the current Indic checkpoint plus a LoRA modification fits 4 GB. [Official Parler training documentation](https://github.com/huggingface/parler-tts/blob/main/training/README.md).

- Choose a trainer compatible with the winning model and license; pin its upstream revision. The current ONNX inference file is not itself a trainable PyTorch checkpoint.
- Evaluate PEFT/LoRA only after inspecting actual module structure and verifying gradient flow, target layers, checkpoint save/load and inference compatibility. Do not assume universal PEFT support.
- For a supported adapter experiment, begin with microbatch 1, short samples, cached audio codes/embeddings where appropriate, frozen codec/text encoder where the recipe allows, gradient accumulation and checkpointing. Rank 4/8 is a feasibility experiment, not a guaranteed setting.
- Choose FP16/BF16/CPU precision from tested hardware and operator support. Quantization and offload are model-specific experiments; Windows support and quality must be tested.
- Run a small overfit/sanity experiment, then a 100–300-step pilot. Measure forward/backward/optimizer peak memory, numerical stability, step time and checkpoint reload.
- Disable online experiment logging and automatic uploads. Store logs, metrics and checkpoints locally.
- If GPU training does not fit, evaluate supported CPU/offload execution with measured RAM and a time estimate. If neither is viable, report local fine-tuning as unavailable for that model. Do not claim completion, change the cloud constraint, or hide failure behind simulated progress.

### Training and promotion

Once feasibility and data gates pass, use controlled experiments with a fixed baseline, model-specific learning rates, early stopping and held-out evaluation. Validate Hindi, English and Hinglish separately to catch forgetting. Evaluate both hosts, including unseen texts and explicit emotional contrasts.

Record actual loss/gradient metrics, seed, configuration, dataset version, optimizer/scheduler state and model hashes. Resume from real checkpoints. If separate adapters are needed, keep one per host and bind them explicitly; never leak an adapter from one voice into the other.

Promote a checkpoint only when pronunciation or delivery improves without unacceptable regressions in identity, intelligibility, naturalness, resource use or English/Hindi coverage. Training loss alone is insufficient. A checkpoint must reload in a clean worker and produce verified audio; retain one-click rollback to the original preset model.

The plan includes building honest training support and evaluating feasibility. Actual successful fine-tuning remains dependent on a suitable dataset and a viable local recipe; neither has been established today.

## 10. Audio mastering and YouTube deliverables

Keep native model audio for segment caches. Resample once at final assembly to a 48 kHz editing master; upsampling is compatibility conversion and cannot recover missing detail.

Use conservative processing: boundary fades that do not cut speech, optional measured rumble filtering, modest voice leveling, genuine dynamic sibilance control where needed, mild compression, then measured loudness normalization and true-peak limiting. Preserve voice distinction and natural dynamics. Music and ducking are optional later features, not a release dependency for a clean dialogue podcast.

Use the project's -16 LUFS stereo / -19 LUFS mono targets as explicit output presets, with a -1 dBTP maximum and approximately ±1 LU integrated tolerance as a proposed acceptance gate. Measure after channel conversion; duplicating mono into stereo changes loudness. Keep voices centered rather than placing one host hard left and the other hard right.

Correct the documentation: -16 LUFS is not the EBU R128 broadcast target. EBU R128 specifies -23 LUFS. We are choosing a podcast delivery preset, not claiming a universal YouTube requirement. [EBU R128 recommendation](https://tech.ebu.ch/publications/r128/).

Use independently verified oversampled true-peak measurement and two-pass file loudness processing where appropriate. FFmpeg `loudnorm` supports integrated loudness, loudness range and maximum true peak; explicitly set the output sample rate. Check decoded lossy exports for peak overshoot and adjust encoding headroom if needed. [FFmpeg loudnorm documentation](https://ffmpeg.org/ffmpeg-filters.html#loudnorm).

Required outputs: 48 kHz 24-bit PCM WAV, real MP3, SRT/VTT, original-wording transcript JSON, and a machine-readable quality/production report. Optional FLAC and aligned per-host stems improve editing. Report failed formats individually; never label WAV bytes as MP3. Time captions from accepted audio and pauses, with alignment refinement, readable line lengths and correct Hindi rendering.

## 11. Quality assurance and release criteria

Use local multilingual ASR after synthesis, scheduled separately from heavyweight TTS. Keep original, normalized and recognized texts. Compute WER/CER with explicit Hindi/English normalization and transliteration-equivalence rules; ASR mistakes are possible, especially on names and code-switching, so discrepancies require acoustic review rather than automatic script changes.

| Area | Proposed release gate |
| --- | --- |
| Parser | All curated edge cases pass; spoken tokens and source spans preserved except documented direction removal and pronunciation transforms |
| Directions | No metadata strings reach provider speech input; listening checks find no spoken directions in the acceptance corpus |
| Casting | Exactly the configured two hosts; no accidental swaps, invalid IDs or silent defaults |
| Hinglish | All critical names, numbers and terms correct on the acceptance script; every unexplained omission/repetition reviewed |
| ASR | Calibrated language-specific thresholds; provisional normalized WER ≤5% on clean benchmark material, with stricter review for numbers/names and no claim that WER proves perfection |
| Naturalness | Both hosts average at least 4/5 on a defined listening rubric, with recorded human ratings and no unacceptable individual turn |
| Expression | Explicit tags produce appropriate audible differences while preserving identity; unsupported effects are reported |
| Long form | 5-minute pilot, then at least one 20–30-minute Hinglish episode and a longer stress case without missing/reordered turns |
| Recovery | Kill/restart during rendering and export; valid completed segments reused, terminal errors retained, no duplicate segment counts |
| Editing | Regenerate an early/middle/late turn; master, duration, subtitles and transcript all reflect the new revision |
| Audio | Finite nonempty audio; expected duration; no unrequested long silences; measured loudness/true peak within chosen preset |
| Resources | No unhandled OOM in the benchmark/stress corpus; memory/time telemetry retained; graceful local failure/recovery tested |
| Offline | Entire generation and QA flow tested with external network disabled; no Edge/service fallback or hidden model download |
| Installation | Clean pinned environment, launchers, backend tests, frontend build and smoke workflow pass |
| Fine-tuning | Real optimizer updates, useful held-out comparison, saved/reloaded checkpoint and measured local feasibility; otherwise explicitly unavailable |

Add regression tests for every reproduced failure, property/fuzz tests for malformed markup and bounded input, provider contract tests, durable-worker failure injection, cache invalidation, export codec/rate/channel checks, and frontend end-to-end tests for submission, failure, refresh, editing and download. Include disk-full, missing-model, corrupt-cache and concurrent-preview scenarios.

Retries are capped at two per defective segment. Adjust only controls the provider actually supports. Deterministic engines need a meaningful parameter or chunking change; repeating identical input is not a recovery strategy. Unresolved segments lead to Review required rather than a false Passed label.

## 12. Ordered implementation milestones

| Phase | Work and primary ownership | Exit evidence |
| --- | --- | --- |
| 1 | QA / orchestration: capture regressions and correct capability/status claims | Reproduction corpus and truthful status matrix |
| 2 | DevOps / security: pinned local environments, config loading, safe paths/origins, enforce offline routing | Clean installation and no-network smoke test |
| 3 | Backend / script intelligence: source-aware parser and two-host mapping | Parser/casting regression suite; spoken-text preview |
| 4 | ML / research: compatible Hindi baseline and Indic Parler audition | Versioned local Hinglish benchmark and selected host pair |
| 5 | ML / pronunciation: Roman Hindi and mixed-language normalization | Validated pronunciation corpus and override UI |
| 6 | Audio / direction: native style controls, tag scope, pauses and stable identity | Emotion comparison samples and continuity review |
| 7 | Architecture / backend: durable jobs, migrations, graph states, cancel/resume, disk cache | Restart/failure-injection evidence |
| 8 | QA / recovery: local ASR, audio diagnostics and bounded repair | Traceable discrepancies and honest review states |
| 9 | Audio / performance: streaming assembly, mastering and consistent exports | Independent metering and format/timeline verification |
| 10 | Frontend / UX: functional casting, settings, telemetry and segment editing | End-to-end user journey and master revision tests |
| 11 | Dataset / fine-tuning: licensed data preparation and local trainer feasibility | Dataset report, pilot memory/time results, go/no-go decision |
| 12 | Fine-tuning / QA: controlled adaptation if feasible and release validation | Baseline comparison, reloadable checkpoint or explicit unsupported status; long-form acceptance episode |
| 13 | Documentation / DevOps: update guides, launcher, CI and release artifacts | Evidence-linked release report, reproducible local delivery |

Dependencies: parser, baseline model and Hinglish normalization precede expressive evaluation; durable jobs precede reliable long runs; QA precedes automated repair and checkpoint promotion. The initial usable preset-voice release can ship after phases 1–10 and the production acceptance tests. Training must not block that release when data or hardware feasibility is unresolved, and the release must not claim a fine-tuned model in that case.

The engineering roles in AGENTS.md provide ownership boundaries. Their deliverables should be concrete code, tests and artifacts; static agent cards do not establish execution. Estimates for model rendering and training should be added after phase 4 and phase 11 measurements, not guessed now.

## 13. Immediate implementation batch

First implement the regressions and the smallest useful local path: fix role casting, metadata versus dialogue parsing, inline direction/pause handling, failed status preservation, destructive resume, truthful model/training/QA status, and online fallback. Establish an isolated reproducible runtime and a spoken-text preview.

Next benchmark a compatible Hindi Kokoro path and Indic Parler on the same Hinglish corpus; lock the best feasible host pair. Only after that invest in detailed prosody tuning, ASR repair and a real local fine-tuning pilot.

Remaining product detail: Romanized Hinglish, Devanagari plus English, or both. This plan supports both and includes them in evaluation, so the decision does not block foundational implementation. A representative real script will improve later pronunciation and listening acceptance.
