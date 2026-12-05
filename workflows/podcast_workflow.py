"""
PodX Stateful Runtime Production Workflow
Coordinates the 12 specialized runtime agents in a resumable, checkpoint-backed pipeline.
Uses SQLite WAL persistence via db_manager.
"""
import os
import sys
import time
import json
import traceback
import tempfile
import math
import re
import uuid
from pathlib import Path
from typing import Dict, Any, List, Optional, Callable
import numpy as np
import scipy.signal
import soundfile as sf

from backend.core.config import settings
from database.db_manager import db_manager
from audio_engine.script_parser import ScriptParser, ParsedPodcastScript
from audio_engine.mastering.masterer import AudioMasterer
from audio_engine.text_normalization import prepare_speech
from audio_engine.synthesis_plan import speaking_speed, checkpoint_name
from audio_engine.music import render_music_cue
from model_providers.manager import provider_manager

class PodcastProductionWorkflow:
    """
    Stateful execution engine for multi-speaker podcast production.
    """
    def __init__(self, episode_id: str, progress_callback: Optional[Callable[[Dict[str, Any]], None]] = None):
        self.episode_id = episode_id
        self.progress_callback = progress_callback
        self.episode: Optional[Dict[str, Any]] = None
        self.project: Optional[Dict[str, Any]] = None

    def _notify(self, stage: str, progress: float, message: str, data: Optional[Dict[str, Any]] = None):
        payload = {
            "episode_id": self.episode_id,
            "stage": stage,
            "progress": round(progress, 1),
            "message": message,
            "data": data or {},
            "timestamp": time.time()
        }
        if stage != "Failed":
            db_manager.update_episode_status(self.episode_id, "generating", progress, stage)

        if self.progress_callback:
            try:
                self.progress_callback(payload)
            except Exception as e:
                print(f"[Workflow Notification Error] {e}")

    def execute(self) -> Dict[str, Any]:
        """
        Runs the full 8-stage production pipeline with checkpoint persistence.
        """
        try:
            self.episode = db_manager.get_episode(self.episode_id)
            if not self.episode:
                raise ValueError(f"Episode {self.episode_id} not found in database.")

            self.project = db_manager.get_project(self.episode["project_id"])
            if not self.project:
                raise ValueError(f"Project for episode {self.episode_id} not found.")

            # Stage 1: Script Intelligence Agent
            self._notify("Script Intelligence", 5.0, "Parsing script, stripping production directions...")
            strict_mode = bool(self.project.get("strict_script_mode", 1))
            parsed = ScriptParser.parse(self.project["raw_script"], strict_mode=strict_mode,
                                        speaker_mapping=self.project.get("speaker_mapping"))
            
            # Stage 2: Voice Casting Agent
            self._notify("Voice Casting", 15.0, f"Detected {len(parsed.speakers_detected)} speakers. Mapping voices...")
            speaker_voice_map = self._resolve_voice_profiles(parsed.speakers_detected, parsed.speaker_mapping)
            if parsed.mode.lower().startswith("two-host"):
                genders = [speaker_voice_map[s]["gender"].lower() for s in parsed.speakers_detected]
                if sorted(genders) != ["female", "male"]:
                    raise ValueError("A two-host podcast needs one male and one female voice profile")
            
            # Stage 3: Podcast Director Agent & Scene Setup
            self._notify("Podcast Director", 25.0, f"Sequencing {parsed.total_segments} dialogue chunks and pacing...")
            self._persist_segments_to_db(parsed, speaker_voice_map)

            # Stage 4: Speech Generation Agent (with per-segment caching & resumption)
            self._notify("Speech Generation", 30.0, "Synthesizing dialogue turns...")
            rendered_chunks = self._generate_speech_segments()

            # Stage 5: Continuity & Acoustic Validation
            self._notify("Continuity Agent", 75.0, "Validating speaker identity and acoustic consistency...")
            self._validate_continuity(rendered_chunks)

            # Stage 6: Audio Mastering Agent
            self._notify("Audio Mastering", 85.0, "Applying mastering chain: -16 LUFS, compression & limiting...")
            master_results = self._master_and_export(rendered_chunks)

            # Stage 7: Audio Quality Assurance (QA) Agent
            self._notify("Audio QA", 95.0, "Verifying audio completeness, dynamic range and true-peak...")
            qa_report = self._run_quality_audit(master_results)
            if qa_report["status"] == "failed":
                raise RuntimeError(f"Audio QA failed: {qa_report['reason']}")

            # Stage 8: Memory Agent & Finalization
            self._notify("Memory Agent", 100.0, "Saving final podcast master and artifacts...", master_results)
            self._finalize_episode(master_results, qa_report)

            return {
                "status": "completed",
                "episode_id": self.episode_id,
                "duration_seconds": master_results.get("duration_seconds", 0.0),
                "master_paths": master_results,
                "qa_report": qa_report
            }

        except Exception as e:
            err_trace = traceback.format_exc()
            print(f"[Workflow Error] {err_trace}")
            db_manager.update_episode_status(self.episode_id, "failed", 100.0, "Failed", str(e))
            self._notify("Failed", 100.0, f"Generation failed: {str(e)}")
            raise e

    def _resolve_voice_profiles(self, detected_speakers: List[str], parsed_mapping: Optional[Dict[str, str]] = None) -> Dict[str, Dict[str, Any]]:
        mapping = {}
        all_voices = {v["id"]: v for v in db_manager.get_all_voices()}
        user_mapping = self.project.get("speaker_mapping") or {}

        for spk in detected_speakers:
            target_id = user_mapping.get(spk) or (parsed_mapping or {}).get(spk) or ScriptParser._resolve_profile_id(spk)
            vp = all_voices.get(target_id)
            if not vp:
                raise ValueError(f"Speaker '{spk}' has no valid voice profile; choose one before generation")
            mapping[spk] = vp
        return mapping

    def _persist_segments_to_db(self, parsed: ParsedPodcastScript, speaker_map: Dict[str, Dict[str, Any]]):
        seg_dicts = []
        for s in parsed.segments:
            vp = speaker_map.get(s.speaker_tag)
            vp_id = vp["id"] if vp else "M01"

            seg_dicts.append({
                "sequence_index": s.sequence_index,
                "speaker_tag": s.speaker_tag,
                "voice_profile_id": vp_id,
                "spoken_text": s.spoken_text,
                "raw_directions": s.raw_directions,
                "emotion": s.emotion,
                "pace": s.pace,
                "pitch": s.pitch,
                "pause_after_sec": s.pause_after_sec
            })

        db_manager.set_episode_segments(self.episode_id, seg_dicts)

    def _generate_speech_segments(self) -> List[Dict[str, Any]]:
        ep = db_manager.get_episode(self.episode_id)
        segments = ep.get("segments", [])
        total = len(segments)
        rendered_list = []
        all_voices = {v["id"]: v for v in db_manager.get_all_voices()}

        for idx, seg in enumerate(segments):
            vp = all_voices.get(seg["voice_profile_id"])
            if not vp:
                raise ValueError(f"Voice profile {seg['voice_profile_id']} is unavailable")
            prepared = prepare_speech(seg["spoken_text"], vp.get("language", ""),
                                      seg.get("emotion", "neutral"))
            speed = speaking_speed(seg.get("pace", 1.0), vp)
            seg_path = str(settings.AUDIO_DIR / checkpoint_name(
                self.episode_id, seg["sequence_index"], prepared.text, vp,
                speed, seg.get("emotion", "neutral")))
            # Checkpoint: reuse existing rendered segment if present
            if (seg["status"] == "rendered" and seg.get("audio_path") == seg_path
                    and os.path.exists(seg_path)):
                rendered_list.append({
                    "segment_id": seg["id"],
                    "index": seg["sequence_index"],
                    "speaker": seg["speaker_tag"],
                    "text": seg["spoken_text"],
                    "audio_path": seg["audio_path"],
                    "pause_after": seg["pause_after_sec"]
                })
                continue

            voice_dict = {
                "preferred_provider": vp.get("preferred_provider", "kokoro"),
                "provider_voice_id": vp.get("provider_voice_id", "am_adam")
            }

            # Synthesize segment audio
            audio_arr, sr = provider_manager.synthesize(
                text=prepared.text,
                voice_profile=voice_dict,
                speed=speed,
                pitch=seg.get("pitch", 0.0),
                emotion=seg.get("emotion", "neutral")
            )
            audio_arr = np.asarray(audio_arr, dtype=np.float32)
            if (audio_arr.ndim != 1 or sr <= 0 or len(audio_arr) < int(0.2 * sr)
                    or not np.isfinite(audio_arr).all() or np.max(np.abs(audio_arr)) < 1e-5):
                raise ValueError(f"Synthesis produced invalid or silent audio for segment {seg['sequence_index']}")
            peak = float(np.max(np.abs(audio_arr)))
            if peak > 0.95:
                audio_arr *= 0.95 / peak

            # Persist segment WAV to disk
            sf.write(seg_path, audio_arr, sr, subtype="FLOAT")

            duration_sec = round(len(audio_arr) / sr, 3)
            db_manager.update_segment_rendered(seg["id"], seg_path, duration_sec)

            rendered_list.append({
                "segment_id": seg["id"],
                "index": seg["sequence_index"],
                "speaker": seg["speaker_tag"],
                "text": seg["spoken_text"],
                "audio_path": seg_path,
                "pause_after": seg.get("pause_after_sec", 0.45)
            })

            # Live progress update
            pct = 30.0 + (45.0 * (idx + 1) / max(total, 1))
            self._notify("Speech Generation", pct, f"Rendered segment {idx+1}/{total} ({seg['speaker_tag']})")

        return rendered_list

    def rebuild_from_rendered_segments(self) -> Dict[str, Any]:
        """Rebuild every dependent artifact after a single segment is replaced."""
        episode = db_manager.get_episode(self.episode_id)
        segments = episode.get("segments", []) if episode else []
        if not segments or any(s["status"] != "rendered" or not s["audio_path"] or
                               not os.path.exists(s["audio_path"]) for s in segments):
            raise ValueError("Cannot rebuild: one or more segment audio files are missing")
        chunks = []
        for seg in segments:
            chunks.append({"segment_id": seg["id"], "index": seg["sequence_index"],
                           "speaker": seg["speaker_tag"], "text": seg["spoken_text"],
                           "audio_path": seg["audio_path"],
                           "pause_after": seg["pause_after_sec"]})
        self._validate_continuity(chunks)
        master = self._master_and_export(chunks)
        report = self._run_quality_audit(master)
        if report["status"] == "failed":
            raise RuntimeError(f"Audio QA failed: {report['reason']}")
        self._finalize_episode(master, report)
        return {"master_paths": master, "qa_report": report}

    def _validate_continuity(self, chunks: List[Dict[str, Any]]):
        if not chunks:
            raise ValueError("No speech chunks were generated.")
        for item in chunks:
            info = sf.info(item["audio_path"])
            if info.channels != 1 or info.frames < info.samplerate // 5:
                raise ValueError(f"Invalid audio in segment {item['index']}")
            for block in sf.blocks(item["audio_path"], blocksize=262144, dtype="float32"):
                if not np.isfinite(block).all():
                    raise ValueError(f"Nonfinite audio in segment {item['index']}")

    def _master_and_export(self, chunks: List[Dict[str, Any]]) -> Dict[str, Any]:
        target_sr = settings.DEFAULT_SAMPLE_RATE
        timing_metadata = []
        sample_position = 0
        project = self.project
        if project is None:
            episode = db_manager.get_episode(self.episode_id)
            project = db_manager.get_project(episode["project_id"]) if episode else None
        cues = ScriptParser.parse(project["raw_script"], speaker_mapping=project.get("speaker_mapping")).production_cues if project else []
        cues_after: Dict[int, List[Dict[str, Any]]] = {}
        for cue in cues:
            cues_after.setdefault(cue["after_segment"], []).append(cue)
        # Each build gets immutable artifact paths. The database points to the
        # new revision only after export and QA finish successfully.
        base_export_path = str(settings.EXPORTS_DIR / f"episode_{self.episode_id}_{uuid.uuid4().hex[:12]}")
        with tempfile.TemporaryDirectory(prefix="podx_stream_", dir=settings.STORAGE_DIR) as temporary:
            source_path = str(Path(temporary) / "raw.wav")
            with sf.SoundFile(source_path, mode="w", samplerate=target_sr,
                              channels=2, subtype="FLOAT") as output:
                for cue in cues_after.get(-1, []):
                    music = render_music_cue(cue["kind"], cue["duration_sec"], target_sr)
                    output.write(music)
                    sample_position += len(music)
                for chunk in chunks:
                    audio, source_rate = sf.read(chunk["audio_path"], dtype="float32")
                    if audio.ndim != 1 or not np.isfinite(audio).all():
                        raise ValueError(f"Invalid segment {chunk['index']}")
                    if source_rate != target_sr:
                        divisor = math.gcd(source_rate, target_sr)
                        audio = scipy.signal.resample_poly(audio, target_sr // divisor,
                                                           source_rate // divisor).astype(np.float32)
                    start = sample_position / target_sr
                    output.write(np.column_stack((audio, audio)))
                    sample_position += len(audio)
                    end = sample_position / target_sr
                    timing_metadata.append({
                        "index": chunk["index"], "speaker": chunk["speaker"],
                        "text": chunk["text"], "start_time": round(start, 3),
                        "end_time": round(end, 3), "duration": round(end - start, 3),
                    })
                    silence_count = max(0, int(chunk.get("pause_after", 0.45) * target_sr))
                    while silence_count:
                        block = min(silence_count, target_sr * 10)
                        output.write(np.zeros((block, 2), dtype=np.float32))
                        sample_position += block
                        silence_count -= block
                    for cue in cues_after.get(chunk["index"], []):
                        music = render_music_cue(cue["kind"], cue["duration_sec"], target_sr)
                        output.write(music)
                        sample_position += len(music)
            export_files = AudioMasterer.export_streamed_master(
                source_path, base_export_path, timing_metadata,
                settings.TARGET_LUFS_STEREO, settings.TRUE_PEAK_CEILING_DBTP)
        export_files["duration_seconds"] = round(sample_position / target_sr, 2)

        return export_files

    def _run_quality_audit(self, master_results: Dict[str, Any]) -> Dict[str, Any]:
        lufs = master_results.get("integrated_lufs")
        peak = master_results.get("true_peak_dbtp")
        dur = master_results.get("duration_seconds", 0.0)

        lufs_compliant = lufs is not None and abs(lufs - settings.TARGET_LUFS_STEREO) <= 2.5
        peak_compliant = peak is not None and peak <= (settings.TRUE_PEAK_CEILING_DBTP + 0.1)
        audio_present = bool(master_results.get("wav") and os.path.exists(master_results["wav"]) and dur > 0)
        episode = db_manager.get_episode(self.episode_id)
        project = self.project or (db_manager.get_project(episode["project_id"]) if episode else None)
        music_cues = ScriptParser.MUSIC_CUE.findall(project.get("raw_script", "")) if project else []
        parsed_cues = (ScriptParser.parse(project["raw_script"], speaker_mapping=project.get("speaker_mapping")).production_cues
                       if project else [])
        segments = episode.get("segments", []) if episode else []
        voice_profiles = {v["id"]: v for v in db_manager.get_all_voices()} if segments else {}
        rendered = [s for s in segments if s.get("status") == "rendered" and
                    s.get("audio_path") and os.path.exists(s["audio_path"])]
        rendered_pct = round(100 * len(rendered) / len(segments), 1) if segments else None
        identity = {}
        suspicious_silence = []
        raw_clipped = []
        segment_rms = {}
        speech_duration = 0.0
        words = 0
        converted_hindi_words = 0
        unresolved_numbers = []
        for segment in rendered:
            voice = voice_profiles.get(segment["voice_profile_id"], {})
            prepared = prepare_speech(segment["spoken_text"], voice.get("language", ""),
                                      segment.get("emotion", "neutral"))
            converted_hindi_words += len(prepared.converted_words)
            unresolved_numbers.extend(prepared.unresolved_numbers)
            identity.setdefault(segment["speaker_tag"], set()).add(segment["voice_profile_id"])
            info = sf.info(segment["audio_path"])
            speech_duration += info.duration
            words += len(segment["spoken_text"].split())
            longest_silent_frames = 0
            silent_frames = 0
            energy = 0.0
            sample_count = 0
            for block in sf.blocks(segment["audio_path"], blocksize=max(1, info.samplerate // 10), dtype="float32"):
                if not np.isfinite(block).all():
                    raw_clipped.append(segment["sequence_index"])
                    break
                if np.max(np.abs(block)) >= 0.999:
                    raw_clipped.append(segment["sequence_index"])
                energy += float(np.sum(np.square(block, dtype=np.float64)))
                sample_count += block.size
                if np.sqrt(np.mean(np.square(block))) < 0.002:
                    silent_frames += 1
                    longest_silent_frames = max(longest_silent_frames, silent_frames)
                else:
                    silent_frames = 0
            if longest_silent_frames >= 12:
                suspicious_silence.append(segment["sequence_index"])
            if sample_count:
                segment_rms[segment["sequence_index"]] = math.sqrt(energy / sample_count)
        identity_consistent = all(len(voice_ids) == 1 for voice_ids in identity.values())
        speaker_voices = {
            speaker: {"profile_id": next(iter(voice_ids)),
                      "provider_voice_id": voice_profiles.get(next(iter(voice_ids)), {}).get("provider_voice_id")}
            for speaker, voice_ids in identity.items() if voice_ids
        }
        speech_wpm = round(60 * words / speech_duration, 1) if speech_duration > 0 else None
        median_rms = float(np.median(list(segment_rms.values()))) if segment_rms else 0.0
        level_outliers = [index for index, rms in segment_rms.items()
                          if median_rms > 0 and abs(20 * math.log10(max(rms, 1e-8) / median_rms)) > 6.0]
        expected_duration = (sum(s["duration_sec"] + s["pause_after_sec"] for s in rendered)
                             + sum(float(duration) for _, duration in music_cues)) if rendered else None
        duration_delta = round(abs(dur - expected_duration), 3) if expected_duration is not None else None
        duration_compliant = duration_delta is None or duration_delta <= 0.35
        music_rms = []
        if parsed_cues and audio_present and master_results.get("json"):
            with open(master_results["json"], encoding="utf-8") as source:
                timing = {item["index"]: item for item in json.load(source)}
            segment_by_index = {item["sequence_index"]: item for item in segments}
            cue_cursor = {}
            with sf.SoundFile(master_results["wav"]) as master:
                for cue in parsed_cues:
                    after = cue["after_segment"]
                    start = cue_cursor.get(after)
                    if start is None:
                        start = (0.0 if after == -1 else
                                 timing[after]["end_time"] + segment_by_index[after]["pause_after_sec"])
                    end = start + cue["duration_sec"]
                    master.seek(round(start * master.samplerate))
                    samples = master.read(round(cue["duration_sec"] * master.samplerate), dtype="float32")
                    music_rms.append(round(float(np.sqrt(np.mean(np.square(samples)))), 4)
                                     if samples.size else 0.0)
                    cue_cursor[after] = end
        music_cues_have_signal = len(music_rms) == len(parsed_cues) and all(value > 0.003 for value in music_rms)
        failures = []
        if not audio_present:
            failures.append("master audio missing")
        if not lufs_compliant:
            failures.append("loudness outside target")
        if not peak_compliant:
            failures.append("true peak outside target")
        if rendered_pct is not None and rendered_pct < 100:
            failures.append("segment files missing")
        if not identity_consistent:
            failures.append("speaker voice assignment changed")
        if not duration_compliant:
            failures.append("master duration differs from segment timeline")
        if raw_clipped:
            failures.append(f"source segments clipped: {sorted(set(raw_clipped))}")
        if suspicious_silence:
            failures.append(f"excessive internal silence: {suspicious_silence}")
        if parsed_cues and not music_cues_have_signal:
            failures.append("one or more music cues are silent")
        checks_ok = (audio_present and lufs_compliant and peak_compliant and
                     (rendered_pct is None or rendered_pct == 100) and
                     identity_consistent and duration_compliant and not raw_clipped and
                     not suspicious_silence and
                     (not parsed_cues or music_cues_have_signal))

        review_warnings = []
        if speech_wpm is not None and not 120 <= speech_wpm <= 140:
            review_warnings.append(f"Speech pace is {speech_wpm} WPM; target is 120–140 WPM")
        if unresolved_numbers:
            review_warnings.append("Unresolved number tokens: " + ", ".join(sorted(set(unresolved_numbers))))
        if level_outliers:
            review_warnings.append(f"Segment levels vary by over 6 dB: {level_outliers}")
        laughter_count = len(re.findall(
            r"\[(?:laughs?|chuckles?)(?:\s+softly)?\]",
            project.get("raw_script", "") if project else "", re.I))
        if laughter_count:
            review_warnings.append(f"{laughter_count} laughter cues have no laugh audio")
        review_warnings.append("Speech transcription and listening review have not run")

        report = {
            "timestamp": time.time(),
            "duration_seconds": dur,
            "integrated_lufs": round(lufs, 2) if lufs is not None else None,
            "true_peak_dbtp": round(peak, 2) if peak is not None else None,
            "lufs_compliant": lufs_compliant,
            "peak_compliant": peak_compliant,
            "status": "warning" if checks_ok else "failed",
            "checks": {
                "audio_present": audio_present,
                "clipping_detected": peak is not None and peak > 0.0,
                "script_completeness_pct": None,
                "asr_verification": "not_run",
                "true_peak_verification": "ffmpeg_loudnorm",
                "music_cues_rendered": len(music_cues),
                "music_cue_rms": music_rms,
                "music_cues_have_signal": music_cues_have_signal,
                "rendered_segments_pct": rendered_pct,
                "speaker_voice_consistent": identity_consistent,
                "acoustic_identity_verification": "not_run",
                "speaker_voices": speaker_voices,
                "model_revision": provider_manager.providers["kokoro"].onnx_path.name,
                "speech_wpm": speech_wpm,
                "speech_rate_target_met": speech_wpm is not None and 120 <= speech_wpm <= 140,
                "duration_delta_seconds": duration_delta,
                "duration_compliant": duration_compliant,
                "raw_clipped_segments": sorted(set(raw_clipped)),
                "suspicious_silence_segments": suspicious_silence,
                "level_outlier_segments": level_outliers,
                "roman_hindi_words_converted": converted_hindi_words,
                "unresolved_number_tokens": sorted(set(unresolved_numbers)),
                "laughter_cues_without_laugh_audio": laughter_count,
                "pronunciation_listening_review": "not_run",
                "emotion_listening_review": "not_run",
            },
            "review_warnings": review_warnings,
            "reason": "Speech-to-script ASR has not run; audio and music need listening review" if checks_ok else
                      "; ".join(failures)
        }
        return report

    def _finalize_episode(self, master_results: Dict[str, Any], qa_report: Dict[str, Any]):
        db_manager.update_episode_completion(
            eid=self.episode_id,
            duration_sec=master_results.get("duration_seconds", 0.0),
            master_wav=master_results.get("wav", ""),
            master_mp3=master_results.get("mp3", ""),
            srt=master_results.get("srt", ""),
            vtt=master_results.get("vtt", ""),
            json_path=master_results.get("json", ""),
            lufs=master_results.get("integrated_lufs", -16.0),
            peak=master_results.get("true_peak_dbtp", -1.0),
            qa_report=qa_report
        )
