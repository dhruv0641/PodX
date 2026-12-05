# Alex/Emma render risk audit

5 December 2026. This audit compares the supplied script, saved segment records,
Kokoro phonemizer output, waveform measurements and generation code. It is **not**
a listening review; pronunciation, perceived identity and emotional naturalness
still require a listener.

| Risk from review | What the first 5:17 render actually showed | Current action or limit |
| --- | --- | --- |
| Roman Hindi given English phonemes | **Confirmed at the phonemizer.** `Aaj hum... mein` produced English-style IPA such as `ˈɑːdʒ` and `mˈeɪn`; Devanagari produced Hindi phonemes. The exact audible error was not independently heard. | Curated Roman Hindi words become Devanagari only for synthesis. Source captions stay unchanged. |
| Mixed-script accent or identity shift | **Mixed scripts confirmed in input.** The Hindi tokenizer marks Latin terms such as `topic`, `Netflix` and `Python` as English spans. An audible voice change was not established. | Keep the same Hindi-capable voice embedding throughout; preserve English technical terms in Latin. Listening remains required. |
| Labels and directions spoken | **No evidence in the synthesis input.** 55 saved spoken segments and subtitles contained no `MALE (Alex)`, emotion tags, pause/music/end markers. The provider was called only with spoken text. No ASR is available to prove the waveform word for word. | Parser regression tests cover this. |
| Unlabelled Hindi line assigned wrong voice | **Did not occur in saved records.** `किसी भी AI application...` was segment 35 under `FEMALE (Emma)` / F09. | Preserve multiline turn parsing. |
| Currency, numbers and acronyms | **Risk present in first synthesis input.** The phonemizer expanded `₹1,499` to Hindi number words without an explicit `रुपये`; `500` and `20` were context-dependent. Audio correctness was not heard. | Spell supported numbers and currency in the intended language; `AI` becomes `A.I.`. Unknown numbers remain visible for review. |
| Brand/technical terms | **English spans confirmed in phonemizer output.** `ChatGPT` became “Chat G-P-T” phonemes; YouTube, Netflix, Python and Cybersecurity used English phonemes. Natural delivery remains unverified. | Keep English terms in Latin script. |
| Concern versus excited punctuation | **Text conflict confirmed.** The concerned line ended in `!`; the local model has no native concern control. Audible delivery was not heard. | Retain source text; revise punctuation only in synthesis if validated in audition. |
| Laughter | **Actual laugh audio absent.** `[Laughs]` and `[Laughs softly]` changed pace but inserted no chuckle. | Do not fabricate a human laugh or claim one exists; needs a licensed recording or a capable expressive model. |
| English-only Hindi voices | **Did not occur by model selection.** M10 uses `hm_omega`, F09 uses `hf_alpha`, both Hindi voices, with `lang="hi"`. Their Hindi quality remains a listening question. | Compare a matching Kokoro v1.0 model with the v1.0 voice bank. |
| Mid-sentence code switching and em dash | **Present in source.** The phonemizer switched Hindi/English spans. The em dash may alter prosody, but the audible effect is unverified. | Preserve punctuation unless audition shows a defect. |
| Mechanical pace and gaps | **Confirmed by timing.** First render averaged 99.9 speech WPM; 26 gaps were exactly 0.25 s and 24 were 0.45 s. | Normalize Hindi, group short sentences, vary pauses, target 120–140 speech WPM. |
| Music cues | **Confirmed missing in first render.** Transition/outro instructions became silence. | Generate original local intro, transition and outro motifs; verify nonzero waveform at each cue. |
| Clipping | Final first master was limited to −1 dBTP, but a later source-file audit found seven clipped PCM segment files in an intermediate render. | Store float WAV segments with peak headroom and audit every segment before mastering. |
| Omissions, repetitions, hallucinations | 55/55 segment files existed, and subtitles matched parser output. Actual spoken-word completeness is **unverified** because ASR is blocked by Windows Application Control. | Keep report at `warning` and require listening review. |

The improved local render with the legacy v0.19 model has 34 grouped segments,
132.5 speech WPM, three non-silent original music cues, no detected clipped
speech segments, no segment with excessive internal silence, 100% rendered
segments, and a 0.002-second expected-duration difference. It still requires
listener review for pronunciation, emotion, musical taste and completeness.

The final candidate uses the matching Kokoro v1.0 model and v1.0 voice bank,
both SHA-256 verified against the official release. It has 34 dialogue chunks,
137.5 speech WPM, a 3-second intro, 2-second transition and 5-second outro,
no detected clipped source segments or excessive internal silence, 100% rendered
segments and an approximately 0.005-second expected-duration difference. The approximately 235.19-second
master is 48 kHz stereo PCM_24 at about −15.85 LUFS and −1.0 dBTP. These are signal and text-path checks,
not a perceptual approval.

The final master contains measured music signal at every requested cue:
intro RMS 0.1195, transition RMS 0.0595 and outro RMS 0.0583. The local QA
report also records the stable profile/voice assignments M10/`hm_omega` for
Alex and F09/`hf_alpha` for Emma, 168 Roman Hindi words prepared in Devanagari,
no unresolved number tokens, and three laughter cues that still lack laugh audio.
