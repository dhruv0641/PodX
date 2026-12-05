# PodX — User Operating Guide

> **Current status (5 December 2026):** The supplied Hinglish script rendered as a complete local 3:57 episode with intro, transition and outro music; disk-backed mastering passed a separate 20-minute stress run. Fine-tuning, speech-to-script QA and naturalness review are pending. See [IMPLEMENTATION_STATUS.md](IMPLEMENTATION_STATUS.md) for measured results.

This guide provides end-to-end instructions for operating **PodX — Elite Knowledge AI Podcast Studio**.

---

## 1. Getting Started

When you launch PodX and open `http://127.0.0.1:8001`, the **Dashboard** displays live system health, available hardware resources (CPU, GPU VRAM, RAM, and disk space), recent episodes, and quick-action shortcuts.

On Windows, run `.\scripts\create_desktop_shortcut.ps1` from the project folder after setup to create a **PodX Studio** desktop icon. It opens the browser and starts the local server without displaying a terminal. If startup fails, it shows an error and writes details to `logs/podx-server.log`.

---

## 2. Generating Your First Podcast

1. Navigate to **New Chat Studio** from the left navigation bar. Choose the script language, then select and preview a male voice in the left card and a female voice in the right card. All library voices of the relevant gender are listed; voices matched to the script language appear first. A mismatched choice shows a pronunciation warning.
2. If you need a script, enter its topic and duration, click **Copy prompt**, and use the copied instruction in ChatGPT. Paste its finished script into PodX, upload a `.txt` or `.md` file, or click **Load example** to inspect the format.
3. **Script Syntax**:
   - Use speaker tags: `HOST 1:` for the left male voice and `HOST 2:` for the right female voice. `MALE (Alex):` and `FEMALE (Emma):` also work; PodX identifies their roles even when the female speaker talks first.
   - Add stage directions in brackets: `[calm, thoughtful]`, `[confident]`, `[curious]`. PodX automatically parses these for emotion and pace, and strips them so they are **never spoken aloud**.
   - Add pauses: `[pause: 1.2 seconds]` inline or `[PAUSE - 2 seconds]` on its own line. PodX inserts silence.
   - Music cues such as `[INTRO MUSIC - 3 seconds]`, `[TRANSITION MUSIC - 2 seconds]` and `[OUTRO MUSIC - 5 seconds]` insert short original synthesized motifs. Listen to them before publishing; you can replace them with your own licensed music in the video editor.
4. Review **Script check**. It shows the actual script labels assigned to the left and right voices, estimated duration, and music cues. Correct any validation error, then click **Generate Podcast**.
5. The live progress card will stream real-time telemetry via Server-Sent Events (SSE), showing:
   - Script parsing & direction stripping
   - Voice casting & speaker separation
   - Turn-by-turn speech synthesis
   - Continuity verification
   - Audio mastering (-16 LUFS, true peak limiting)
   - Quality assurance audit
6. Once complete, the embedded player will immediately load the mastered audio.

---

## 3. Using the Multi-Track Studio

1. Navigate to **Podcast Studio**.
2. Select any episode from the archive.
3. The interactive multi-track timeline displays every spoken turn with its speaker badge, emotion tag, and duration.
4. Click a dialogue turn to edit its spoken text, delivery tag and pace, then choose **Regenerate selected turn**. PodX re-synthesizes that turn and rebuilds the master and subtitles. The prior master revision remains on disk if the rebuild fails.
   The selected turn also shows a preview under the current normalization rules, so you can inspect Hindi conversion and English technical terms before another render.
5. Turns flagged for clipping or excessive internal silence appear with an amber border. The QA banner names checks that still need review; pronunciation and emotional delivery require listening.

---

## 4. Exploring the Voice Library

1. Navigate to **Voice Library**.
2. Filter the 24 personas by gender (Male / Female) or accent (American, British, Indian).
3. Click the Play button on any card to listen to a 15–20 second acoustic sample.

---

## 5. Designing Custom AI Voices

1. Navigate to **AI Voice Designer**.
2. Enter a Persona Name (e.g. *"Sterling"*).
3. Select gender and accent.
4. Provide a natural-language description (e.g. *"A deep, reflective baritone speaking in an authoritative yet calm cadence"*).
5. Adjust the speaking rate. The pitch control is disabled because the local provider does not support a reliable pitch shift.
6. Click **Save Preset**. This saves a profile based on an existing model voice; it does not train a new timbre.

---

## 6. Downloading Podcast Artifacts

In the persistent bottom player dock or in **Podcast History**:
- Click **MP3** to download the 320 kbps broadcast master.
- Click **WAV** to download the 24-bit PCM studio master.
- Click **SRT** or **VTT** to download subtitle files with millisecond speaker timestamps.
