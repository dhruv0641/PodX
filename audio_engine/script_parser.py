"""Podcast script parser: separates speech from production directions."""
import re
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field


class ScriptSegmentParsed(BaseModel):
    sequence_index: int
    speaker_tag: str
    voice_profile_id: Optional[str] = None
    spoken_text: str
    raw_directions: Optional[str] = None
    emotion: str = "neutral"
    pace: float = 1.0
    pitch: float = 0.0
    pause_after_sec: float = 0.45


class ParsedPodcastScript(BaseModel):
    title: str = "Elite Knowledge Podcast"
    mode: str = "two-host"
    quality_mode: str = "Studio"
    speakers_detected: List[str] = Field(default_factory=list)
    speaker_mapping: Dict[str, str] = Field(default_factory=dict)
    total_segments: int = 0
    estimated_duration_sec: float = 0.0
    segments: List[ScriptSegmentParsed] = Field(default_factory=list)
    metadata_headers: Dict[str, str] = Field(default_factory=dict)
    production_warnings: List[str] = Field(default_factory=list)
    production_cues: List[Dict[str, Any]] = Field(default_factory=list)


class ScriptParser:
    HEADER = re.compile(r"^(TITLE|PODCAST TITLE|MODE|DURATION|QUALITY|LANGUAGE|STYLE):\s*(.*)$", re.I)
    HOST_DECLARATION = re.compile(r"^(HOST\s*[12]):\s*(.+?)\s*[—–-]\s*([MF]\d{2})\s*$", re.I)
    SPEAKER = re.compile(r"^(?:\*\*)?([\w][\w .-]{0,39}?(?:\s*\([^)]{1,40}\))?)(?:\s*\[([^\]]+)\])?(?:\*\*)?\s*:\s*(.*)$", re.UNICODE)
    PAUSE = re.compile(r"\[pause\s*[:-]\s*(\d+(?:\.\d+)?)\s*(?:seconds?|s)?\]", re.I)
    MUSIC_CUE = re.compile(r"\[(transition|intro|outro|background)\s+music\s*[-:]\s*(\d+(?:\.\d+)?)\s*(?:seconds?|s)?\]", re.I)
    TOKEN = re.compile(r"\[[^\]]*\]|\*\*[^*]+\*\*|\*[^*]+\*|\([^)]*\)")
    STAGE_WORDS = {"laugh", "laughs", "laughter", "chuckle", "chuckles", "sigh", "sighs", "breath", "breathes", "whispers", "whispering"}
    VOICES = {
        "ALEXANDER": "M01", "JAMES": "M02", "ETHAN": "M03", "MARCUS": "M04", "OLIVER": "M05", "DANIEL": "M06", "ADRIAN": "M07", "VICTOR": "M08", "NOAH": "M09", "ARJUN": "M10", "SEBASTIAN": "M11", "GABRIEL": "M12",
        "SOPHIA": "F01", "OLIVIA": "F02", "EMMA": "F03", "ISABELLA": "F04", "AVA": "F05", "VICTORIA": "F06", "AMELIA": "F07", "ELENA": "F08", "MAYA": "F09", "CHARLOTTE": "F10", "AURORA": "F11", "CLAIRE": "F12",
        "MALE": "M01", "FEMALE": "F01", "HOST 1": "M01", "HOST 2": "F01", "NARRATOR": "M06",
    }

    @classmethod
    def parse(cls, script_text: str, strict_mode: bool = True,
              speaker_mapping: Optional[Dict[str, str]] = None) -> ParsedPodcastScript:
        headers: Dict[str, str] = {}
        declarations: Dict[str, str] = {}
        warnings: List[str] = []
        intro_cues: List[Dict[str, Any]] = []
        turns: List[dict] = []
        current: Optional[dict] = None
        for number, raw in enumerate(script_text.splitlines(), 1):
            line = raw.strip()
            if not line:
                continue
            line = re.sub(r"^\*\*([^*]+):\*\*\s*", r"\1: ", line)
            declaration = cls.HOST_DECLARATION.fullmatch(line)
            if declaration:
                headers[declaration.group(1).upper()] = declaration.group(2).strip()
                declarations[declaration.group(1).upper()] = declaration.group(3).upper()
                declarations[declaration.group(2).strip().upper()] = declaration.group(3).upper()
                continue
            header = cls.HEADER.fullmatch(line)
            if header:
                headers[header.group(1).upper()] = header.group(2).strip()
                continue
            if line.upper() == "[END OF EPISODE]":
                continue
            music = cls.MUSIC_CUE.fullmatch(line)
            if re.match(r"\[(?:transition|intro|outro|background)\s+music", line, re.I) and not music:
                raise ValueError(f"Line {number}: music cue needs a duration such as [OUTRO MUSIC - 5 seconds]")
            if music:
                duration = float(music.group(2))
                if duration <= 0 or duration > 30:
                    raise ValueError(f"Line {number}: music duration must be 0-30 seconds")
                cue = {"kind": music.group(1).lower(), "duration_sec": duration}
                if current is None and not turns:
                    intro_cues.append(cue)
                else:
                    (current if current is not None else turns[-1])["cues"].append(cue)
                continue
            if cls.PAUSE.fullmatch(line):
                if current is None and not turns:
                    raise ValueError(f"Line {number}: pause before dialogue")
                seconds = cls._pause_seconds(line)
                target = current if current is not None else turns[-1]
                target["pause"] = target["pause"] + seconds if target.get("pause_explicit") else seconds
                target["pause_explicit"] = True
                continue
            match = cls.SPEAKER.fullmatch(line)
            if match:
                if current and current["text"].strip():
                    turns.append(current)
                speaker = match.group(1).strip()
                if speaker.upper() not in declarations and speaker not in (speaker_mapping or {}) and cls._resolve_profile_id(speaker) is None:
                    raise ValueError(f"Line {number}: unknown speaker '{speaker}'; declare a host mapping")
                current = {"speaker": speaker, "directions": match.group(2) or "", "text": match.group(3), "pause": 0.45, "pause_explicit": False, "cues": []}
            elif current is not None:
                current["text"] += " " + line
            elif strict_mode:
                raise ValueError(f"Line {number}: dialogue needs a speaker label")
            else:
                current = {"speaker": "Narrator", "directions": "", "text": line, "pause": 0.45, "pause_explicit": False, "cues": []}
        if current and current["text"].strip():
            turns.append(current)

        segments: List[ScriptSegmentParsed] = []
        production_cues = [{**cue, "after_segment": -1} for cue in intro_cues]
        speakers: List[str] = []
        for turn in turns:
            speaker = turn["speaker"]
            if speaker not in speakers:
                speakers.append(speaker)
            style = cls._interpret_directions(turn["directions"])
            pieces = cls._pieces(turn["text"], style)
            for piece_index, (text, style, pause) in enumerate(pieces):
                sentences = cls._split_into_sentences(text)
                for sentence_index, sentence in enumerate(sentences):
                    last_sentence = sentence_index == len(sentences) - 1
                    last_piece = piece_index == len(pieces) - 1
                    if last_sentence and pause is not None:
                        after = pause
                    elif last_sentence and last_piece:
                        if turn["pause_explicit"]:
                            after = turn["pause"]
                        else:
                            after = 0.36 if sentence.endswith("?") else (0.32 if sentence.endswith("!") else 0.42)
                    else:
                        after = 0.32 if sentence.endswith("?") else (0.27 if sentence.endswith("!") else 0.19)
                    segments.append(ScriptSegmentParsed(
                        sequence_index=len(segments), speaker_tag=speaker,
                        voice_profile_id=(speaker_mapping or {}).get(speaker) or declarations.get(speaker.upper()) or cls._resolve_profile_id(speaker),
                        spoken_text=sentence, raw_directions=turn["directions"],
                        emotion=style[0], pace=style[1], pitch=style[2], pause_after_sec=after,
                    ))
            if turn["cues"] and segments:
                production_cues.extend({**cue, "after_segment": segments[-1].sequence_index}
                                       for cue in turn["cues"])
        if not segments:
            raise ValueError("Script contains no spoken dialogue")
        hinglish = headers.get("LANGUAGE", "").lower() in {"hinglish", "hindi", "hi"} or bool(re.search(r"[\u0900-\u097f]", script_text))
        if hinglish:
            for segment in segments:
                canonical = re.sub(r"\s*\([^)]*\)$", "", segment.speaker_tag.upper()).strip()
                if canonical in {"MALE", "HOST 1"} and segment.speaker_tag.upper() not in declarations and segment.speaker_tag not in (speaker_mapping or {}):
                    segment.voice_profile_id = "M10"
                elif canonical in {"FEMALE", "HOST 2"} and segment.speaker_tag.upper() not in declarations and segment.speaker_tag not in (speaker_mapping or {}):
                    segment.voice_profile_id = "F09"
        words = sum(len(s.spoken_text.split()) for s in segments)
        return ParsedPodcastScript(
            title=headers.get("TITLE") or headers.get("PODCAST TITLE") or "Elite Knowledge Podcast Episode",
            mode=headers.get("MODE") or ("two-host" if len(speakers) >= 2 else "solo"),
            quality_mode=headers.get("QUALITY") or "Studio", speakers_detected=speakers,
            speaker_mapping={s: next(seg.voice_profile_id for seg in segments if seg.speaker_tag == s) for s in speakers},
            total_segments=len(segments), estimated_duration_sec=round(
                words * 60 / 130 + sum(s.pause_after_sec for s in segments)
                + sum(cue["duration_sec"] for cue in production_cues), 2),
            segments=segments, metadata_headers=headers, production_warnings=warnings,
            production_cues=production_cues,
        )

    @classmethod
    def _pieces(cls, dialogue: str, style):
        pieces = []
        buffer = ""
        last = 0
        for match in cls.TOKEN.finditer(dialogue):
            buffer += dialogue[last:match.start()]
            token = match.group()
            if token.lower().startswith("[pause:"):
                seconds = cls._pause_seconds(token)
                if buffer.strip():
                    pieces.append((cls._clean(buffer), style, seconds))
                    buffer = ""
                elif pieces:
                    prior = pieces[-1]
                    pieces[-1] = (prior[0], prior[1], seconds)
                else:
                    raise ValueError("Pause before spoken dialogue")
            elif token.startswith("["):
                if token[1:-1].strip().lower().startswith("pause"):
                    raise ValueError(f"Invalid pause directive: {token}")
                if buffer.strip():
                    pieces.append((cls._clean(buffer), style, None))
                    buffer = ""
                style = cls._interpret_directions(token[1:-1])
            elif token.startswith("*"):
                pass
            elif token.startswith("(") and token[1:-1].strip().lower() in cls.STAGE_WORDS:
                pass
            else:
                buffer += token
            last = match.end()
        buffer += dialogue[last:]
        if re.search(r"\[pause:|\[[^\]]*$", buffer, re.I):
            raise ValueError("Malformed script direction")
        if buffer.strip():
            pieces.append((cls._clean(buffer), style, None))
        return [p for p in pieces if p[0]]

    @staticmethod
    def _clean(text: str) -> str:
        return re.sub(r"\s+", " ", text).strip()

    @classmethod
    def _pause_seconds(cls, token: str) -> float:
        match = cls.PAUSE.fullmatch(token)
        if not match:
            raise ValueError(f"Invalid pause directive: {token}")
        seconds = float(match.group(1))
        if seconds > 10:
            raise ValueError("Pause must be at most 10 seconds")
        return seconds

    @staticmethod
    def _interpret_directions(directions: str):
        value = directions.lower()
        for words, emotion, pace in [
            (("whisper", "soft", "intimate"), "whisper", 0.88),
            (("laugh", "chuckle", "playful"), "playful", 1.06),
            (("urgent", "dramatic", "intense"), "intense", 1.12),
            (("sad", "somber", "melancholy"), "somber", 0.88),
            (("thoughtful", "reflective", "calm", "concerned"), "thoughtful", 0.93),
            (("curious", "analytical", "inquisitive", "informative", "explaining"), "analytical", 1.03),
            (("confident", "authoritative", "measured", "motivational"), "confident", 0.97),
            (("energetic", "excited", "passionate", "enthusiastic", "cheerful", "happy", "surprised", "impressed"), "excited", 1.08),
            (("serious", "sober", "firm"), "serious", 0.92),
            (("warm", "friendly", "empathetic", "kind", "conversational", "agreeing"), "friendly", 0.98),
        ]:
            if any(word in value for word in words):
                return emotion, pace, 0.0
        return "neutral", 1.0, 0.0

    @staticmethod
    def _split_into_sentences(text: str) -> List[str]:
        sentences = [part.strip() for part in re.split(r"(?<=[.?!;।])\s+(?=\S)", text.strip()) if part.strip()]
        grouped = []
        current = ""
        for sentence in sentences:
            proposed = f"{current} {sentence}".strip() if current else sentence
            if current and (len(proposed) > 180 or len(proposed.split()) > 32):
                grouped.append(current)
                current = sentence
            else:
                current = proposed
            if len(current.split()) >= 14:
                grouped.append(current)
                current = ""
        if current:
            if grouped and len(current.split()) < 8 and len(grouped[-1]) + len(current) < 210:
                grouped[-1] += " " + current
            else:
                grouped.append(current)
        return grouped

    @classmethod
    def _resolve_profile_id(cls, speaker_tag: str) -> Optional[str]:
        tag = re.sub(r"\s*\([^)]*\)$", "", speaker_tag.strip().upper()).strip()
        return tag if re.fullmatch(r"[MF]\d{2}", tag) else cls.VOICES.get(tag)
