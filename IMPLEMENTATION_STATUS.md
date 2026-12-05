# PodX implementation status

Updated 5 December 2026. See [the Hinglish engineering plan](docs/HINGLISH_PODCAST_PLAN.md) for the full audit and remaining work. Earlier versions of this file overstated what the application had verified.

| Capability | Current state |
| --- | --- |
| Local two-host speech | Full supplied script rendered with checksum-verified Kokoro v1.0, `hm_omega` and `hf_alpha`, while Python socket connections were blocked |
| Voice casting | New episode setup offers left/right male/female voice choices in each language mode. A short Hinglish render with the new M13/F13 profiles preserved both selected IDs through synthesis and export; listener quality review remains open. |
| Full-script Hinglish input | Parser accepts explicit male/female labels, host labels, declared names, Devanagari and Roman dialogue; broad-script coverage still needs testing |
| Nonspoken directions | Asterisk content and bracket directions are removed from speech input; valid inline pauses become silence; intro/transition/outro music cues generate original local motifs |
| Emotion | Direction tags alter rate; model-native expressive control and listening validation are pending |
| Resume | Segment rows are preserved on reparse; startup reconciliation and manual resume endpoint added; process-kill acceptance test pending |
| Segment editing | The live API regenerated a line into new segment and master revisions, kept the previous files playable, and rebuilt subtitles with matching duration and meters; a failed rebuild restores the prior segment record |
| Audio master | The final 34-segment script exported 48 kHz, 24-bit stereo WAV, MP3, FLAC and subtitles at about -15.85 LUFS / -1.0 dBTP; disk-backed stitching avoids full-episode NumPy arrays |
| Speech QA | Master release is gated on measured audio, clipping, silence, duration, speaker assignment and music checks; level outliers and unresolved numbers are flagged. ASR transcript verification is blocked on this PC by Windows Application Control rejecting PyAV and CTranslate2 DLLs; report remains `warning` |
| Fine-tuning | Not implemented. API returns 501 rather than simulated progress; no usable dataset or training checkpoint exists |
| Advanced models | Qwen provider is a placeholder; Indic Parler and Chatterbox have not been integrated or benchmarked locally |
| Offline fallback | Online Edge TTS removed from the active production manager; complete application offline acceptance test pending |
| Frontend | The new episode screen has side-by-side left/right voice selection, audition buttons, a copyable language-specific ChatGPT script instruction, and server-verified speaker mapping. Studio turn editing and QA flags remain available. Desktop and narrow-window browser checks passed; full browser generation was not repeated. |
| Tests | 30 Python tests passed in the pinned `.venv`; frontend production build passed; one nonfatal warning |
| Background windows | Live RAM polling now uses `psutil`; the Windows GPU and FFmpeg helper processes use `CREATE_NO_WINDOW`. The hidden desktop server was restarted and its hardware endpoint and FFmpeg export path passed smoke checks. |

Six local audition clips for Romanized Hindi, Devanagari and technical Hinglish are stored under `storage/previews/hinglish_benchmark/`. Rendering each 5–7-second clip took 1.3–1.9 seconds after model load (real-time factor 0.25–0.29); process RSS peaked at about 641 MB. These are short technical measurements, not naturalness ratings or 30-minute throughput evidence.

The user's complete sample script rendered with Python socket connections blocked: two speakers, 55 spoken segments, then resumed after updated emotion mappings to produce a 316.89-second baseline. The current version uses the matching, checksum-verified Kokoro v1.0 model/voice bank, groups short sentences into 34 segments, converts 168 known Roman Hindi words to Devanagari for synthesis, retains English terms, adds original intro/transition/outro music, and measures 137.5 speech words per minute. Its approximately 235.18-second WAV/MP3/FLAC render has no detected source clipping, excessive internal silence or level outliers, 100% rendered segments, and an approximately 0.005-second expected-duration difference. Three laughter cues still contain no actual laugh audio. The local QA report remains `warning` because ASR and human listening have not validated the spoken words, emotion or musical quality. A [timestamped listening checklist](docs/LISTENING_REVIEW.md) identifies the lines to review.

A separate 20-minute master stress run reused a short local speech clip on the current stereo path, produced 1,200.31 seconds of audio in 47.24 seconds, measured -16.01 LUFS / -1.87 dBTP, and peaked at 103.6 MB Python RSS. This verifies the disk-backed mastering path at that duration; it does not measure 20 minutes of TTS synthesis or subjective delivery.

A full offline generation stress run repeated the supplied script six times for reliability testing. It synthesized all 204 dialogue chunks, rendered 1,396.13 seconds (23:16) in 477 seconds, peaked at 965.1 MB Python RSS, and measured -15.98 LUFS / -1.0 dBTP. No source clipping or duration discrepancy was detected. Its QA status is `warning` for the same ASR and listening limits as the sample. The audio assertions passed, but the harness exited with a Windows file-in-use error while deleting its temporary SQLite database. Database connections now close explicitly after each transaction, and a separate temporary-database cleanup regression test passes; the full stress render has not been rerun after that fix. The leftover temporary `storage/podx_full_stress_c0kohcqf/stress.db` could not be removed because automatic command approval rejected deletion.

Next release gates: Hinglish pronunciation and naturalness listening review; an ASR runtime permitted by Windows Application Control and transcript repair; process-kill restart stress; a trainable local model and suitable audio/transcript data before fine-tuning can be claimed.
