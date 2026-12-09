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

## 7. Arranging a Video

Open **Video Studio** and choose an episode or upload audio. Episode captions load automatically; you can also import an SRT.

1. Open **Design → Video format** and choose landscape (1280 × 720), portrait (720 × 1280), or square (1080 × 1080). Changing format applies a suitable arrangement; **Undo layout** restores the previous layout.
2. Click a host photo, name, caption area, or audio visualizer on the preview. Drag to move it and drag a corner to resize. The same caption area is used for every caption. Resize the area or reduce its font size when a long caption does not fit.
3. Use the selected layer's X, Y, width, and height fields for precise placement. Values are percentages of the video frame. Alignment buttons position the layer at the frame's edges or center. Arrow keys move one output pixel; Shift + arrow moves ten. **Snap** aligns with frame edges, the center, and other visible layers; hold Alt while dragging to bypass snapping.
4. In **Layers**, hide or lock items and change which layers appear in front. Locked items cannot be dragged, resized, or edited. Format changes apply a new arrangement to all layers, including locked ones. Reset positions changes only unlocked layers. Host identity stays attached to its photo and name even when moved to the other side.
5. Edit **Display name** for each name layer. Select a photo to choose **Fill frame (crop)** or **Fit whole image**, and use the focus sliders to adjust its framing. Upload your photos under **Host images**.
6. Under **Background image**, upload PNG, JPG, or WebP (up to 12 MB). Choose fill or fit, adjust horizontal/vertical position, and darken the image to improve readability. Removing it restores the background color.
7. **Undo layout / Redo layout** covers positions, names, sizing, visibility, order, and background framing. Color, host-image replacement, audio, and caption-text edits are separate controls.
8. Click **Save design** above the preview to save one reusable preset in this browser. It includes layout, images, colors, and visualizer mode, and loads when you reopen Video Studio. **Load saved design** restores it without replacing audio or caption text. Uploaded images must remain in PodX's local storage. Clearing browser data removes the preset.
9. Choose **Render preview** to inspect up to twelve seconds, then **Export MP4** for the complete audio. The export uses your layer positions, visibility, order, and framing. Text wrapping and waveform details can differ slightly between browser and video rendering, so review the rendered preview before publishing.

The layout editor and FFmpeg export run locally. No new paid service or model is required. Undo history is limited to fifty layout changes and lasts for the current studio session.
