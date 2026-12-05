# Two-host podcast setup

## Intended flow

1. Select English, Hinglish, or Hindi. Each side lists every available voice of the relevant gender, with language-matched profiles first and other voices clearly grouped.
2. Choose and audition one male voice in the left card and one female voice in the right card.
3. Copy the language-specific ChatGPT instruction, provide a topic and duration, and paste the finished script into the editor. A short example can be loaded without starting generation.
4. Review the server-parsed speaker labels, their left/right voice assignments, estimated duration, and music cues.
5. Generate the episode. The server resolves and saves the same assignments before synthesis, and the studio shows progress and export status.

## Speaker rules

- `HOST 1` and male-labelled dialogue use the left selected voice. `HOST 2` and female-labelled dialogue use the right selected voice, even if the female turn appears first.
- The selection overrides any default profile implied by a recognized script label. Ambiguous or missing speaker roles fail validation before a job starts.
- Left and right describe the two host controls and script roles. The mastered audio is a normal stereo podcast mix with centered dialogue.
- A script `LANGUAGE:` header must match the language selected in the studio. A voice from another language remains selectable, with a pronunciation warning in the cast card and server preview.
- The script preview reads input and returns mapping data without creating a conversation or job. Generation resolves the mapping again and persists it with the project.

## Checks completed

- API regression tests cover reversed speaking order, persisted mapping, language/voice mismatch, and ambiguous same-role labels.
- The local model generated nonempty preview WAV files for the additional Hindi voices `hm_psi` and `hf_beta`.
- A temporary end-to-end Hinglish render completed with `HOST 1` / M13 and `HOST 2` / F13, persisted both segment voice IDs, and exported an MP3. Its QA status is `warning` because speech transcription and listening remain open.
- The frontend builds, and desktop and narrow-window UI checks showed the cast cards, language switching, script guide, editor, and parsed mapping.
- The main local server at `127.0.0.1:8001` serves the current frontend and accepts the new script-preview request.

## Listening gate

Voice auditions and full episodes still require a listener to judge pronunciation, emotional delivery, and whether a selected voice fits the production. The preview check verifies voice assignment and available audio; it does not rate naturalness.
