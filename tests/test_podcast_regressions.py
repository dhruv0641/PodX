"""Failures found in the whole-script two-host production path."""
import pytest
from pathlib import Path

from audio_engine.script_parser import ScriptParser
from database.db_manager import DatabaseManager


def test_two_host_hinglish_script_preserves_speech_and_pauses():
    parsed = ScriptParser.parse("""TITLE: Samajhna AI ko
**Male:** Namaste dosto! *takes a breath* Aaj hum AI par baat karenge. [pause: 0.6s] Chaliye shuru karein.
**Female:** [curious] Lekin kya AI sach mein creative ho sakta hai? (WHO) ka example dekhiye.
""")
    assert parsed.speaker_mapping == {"Male": "M01", "Female": "F01"}
    assert [s.spoken_text for s in parsed.segments] == [
        "Namaste dosto! Aaj hum AI par baat karenge.", "Chaliye shuru karein.",
        "Lekin kya AI sach mein creative ho sakta hai? (WHO) ka example dekhiye.",
    ]
    assert parsed.segments[0].pause_after_sec == 0.6
    assert parsed.segments[2].emotion == "analytical"


def test_supplied_full_hinglish_script_parses_without_speaking_cues():
    import re
    script = Path("tests/fixtures/user_hinglish_sample.txt").read_text(encoding="utf-8")
    parsed = ScriptParser.parse("LANGUAGE: Hinglish\n" + script)
    assert parsed.speaker_mapping == {"MALE (Alex)": "M10", "FEMALE (Emma)": "F09"}
    assert parsed.total_segments == 34
    assert [(c["kind"], c["after_segment"], c["duration_sec"])
            for c in parsed.production_cues] == [
                ("transition", 22, 2.0), ("outro", 33, 5.0)]
    assert all("MUSIC" not in segment.spoken_text and "PAUSE" not in segment.spoken_text
               for segment in parsed.segments)
    assert parsed.segments[-1].pause_after_sec == 0.32
    assert any(segment.pause_after_sec == 2.0 for segment in parsed.segments)
    source_dialogue = []
    for raw in script.splitlines():
        line = raw.strip()
        if not line or line.startswith("["):
            continue
        line = re.sub(r"^(?:MALE \(Alex\)|FEMALE \(Emma\)):\s*", "", line)
        if line and not line.startswith("["):
            source_dialogue.append(line)
    assert " ".join(source_dialogue) == " ".join(segment.spoken_text for segment in parsed.segments)


def test_hinglish_speech_text_preserves_english_terms_and_normalizes_hindi():
    from audio_engine.text_normalization import prepare_speech

    original = "Aaj hum baat karne wale hain ek aise topic ke baare mein"
    prepared = prepare_speech(original)
    assert prepared.text == "आज हम बात करने वाले हैं एक ऐसे topic के बारे में"
    assert prepare_speech("Jab tum YouTube open karte ho, Netflix par movie select karte ho").text == (
        "जब तुम YouTube open करते हो, Netflix पर movie select करते हो")
    assert prepare_speech("AI subscription costs ₹1,499 per month").text == (
        "A.I. subscription costs one thousand four hundred ninety-nine rupees per month")
    assert prepare_speech("har din 500 customer emails process karne hain").text == (
        "हर दिन पाँच सौ customer emails process करने हैं")
    assert prepare_speech("it saves you 20 hours").text == "it saves you twenty hours"
    assert prepare_speech("GPU aur API mein AI", language="hi-IN").text == "G.P.U. और A.P.I. में A.I."
    assert prepare_speech("Lekin AI kuch tasks automate kar sakta hai aur tum seekhne ki koshish karo").text == (
        "लेकिन A.I. कुछ tasks automate कर सकता है और तुम सीखने की कोशिश करो")
    assert prepare_speech("Five hundred emails? That's a lot of work!", emotion="thoughtful").text.endswith("work.")


def test_original_music_cues_are_audible_and_fade():
    import numpy as np
    from audio_engine.music import render_music_cue

    clip = render_music_cue("transition", 2.0)
    assert clip.shape == (48000, 2)
    assert np.max(np.abs(clip)) > 0.02
    assert np.max(np.abs(clip)) <= 0.35
    assert np.max(np.abs(clip[:100])) < 0.002
    assert np.max(np.abs(clip[-100:])) < 0.002
    with pytest.raises(ValueError, match="music cue needs a duration"):
        ScriptParser.parse("Male: Hello.\n[OUTRO MUSIC]\nFemale: Goodbye.")


def test_host_labels_are_dialogue_and_unknown_names_need_mapping():
    parsed = ScriptParser.parse("Host 1: Namaste.\nHost 2: Hello.")
    assert [s.voice_profile_id for s in parsed.segments] == ["M01", "F01"]
    with pytest.raises(ValueError, match="unknown speaker"):
        ScriptParser.parse("Rahul: Namaste.\nPriya: Hello.")
    with pytest.raises(ValueError, match="Invalid pause"):
        ScriptParser.parse("Male: Hello [pause: soon] everyone.")


def test_segment_checkpoints_survive_reparse_and_count_is_idempotent(tmp_path):
    db = DatabaseManager(str(tmp_path / "podx.db"))
    project = db.create_project("Review", "Male: Hello.\nFemale: Hi.")
    episode = db.create_episode(project["id"], "Review")
    segments = [
        {"sequence_index": 0, "speaker_tag": "Male", "voice_profile_id": "M01", "spoken_text": "Hello."},
        {"sequence_index": 1, "speaker_tag": "Female", "voice_profile_id": "F01", "spoken_text": "Hi."},
    ]
    db.set_episode_segments(episode["id"], segments)
    first = db.get_episode(episode["id"])["segments"][0]
    db.update_segment_rendered(first["id"], str(tmp_path / "first.wav"), 1.0)
    db.update_segment_rendered(first["id"], str(tmp_path / "first.wav"), 1.0)
    segments[0]["pause_after_sec"] = 0.31
    db.set_episode_segments(episode["id"], segments)
    result = db.get_episode(episode["id"])
    assert result["rendered_segments"] == 1
    assert result["segments"][0]["id"] == first["id"]
    assert result["segments"][0]["status"] == "rendered"
    assert result["segments"][0]["pause_after_sec"] == 0.31


def test_failed_segment_rebuild_restores_previous_episode_state(tmp_path, monkeypatch):
    import numpy as np
    import soundfile as sf
    from backend.api import podcasts
    from backend.api.podcasts import RegenerateSegmentRequest
    from backend.core.config import settings
    from workflows import podcast_workflow

    db = DatabaseManager(str(tmp_path / "podx.db"))
    db.seed_default_voices("configs/voice_profiles.json")
    project = db.create_project("Rollback", "Male: Hello.\nFemale: Hi.")
    episode = db.create_episode(project["id"], "Rollback")
    db.set_episode_segments(episode["id"], [
        {"sequence_index": 0, "speaker_tag": "Male", "voice_profile_id": "M10", "spoken_text": "Hello."},
    ])
    old_audio = tmp_path / "old.wav"
    sf.write(old_audio, np.full(24000, 0.1, dtype=np.float32), 24000)
    old_segment = db.get_episode(episode["id"])["segments"][0]
    db.update_segment_rendered(old_segment["id"], str(old_audio), 1.0)
    db.update_episode_completion(episode["id"], 1.0, str(tmp_path / "old_master.wav"),
                                 str(tmp_path / "old_master.mp3"), "", "", "", -16, -1,
                                 {"status": "warning"})
    monkeypatch.setattr(podcasts, "db_manager", db)
    monkeypatch.setattr(podcast_workflow, "db_manager", db)
    monkeypatch.setattr(settings, "AUDIO_DIR", tmp_path)
    monkeypatch.setattr(podcasts.provider_manager, "synthesize",
                        lambda **_kwargs: (np.full(24000, 0.1, dtype=np.float32), 24000))

    def fail_rebuild(_self):
        raise RuntimeError("injected export failure")

    monkeypatch.setattr(podcast_workflow.PodcastProductionWorkflow,
                        "rebuild_from_rendered_segments", fail_rebuild)
    with pytest.raises(RuntimeError, match="injected export failure"):
        podcasts._regenerate_segment_locked(episode["id"], old_segment["id"],
                                            RegenerateSegmentRequest(spoken_text="Changed."))
    restored = db.get_episode(episode["id"])
    assert restored["status"] == "completed"
    assert restored["master_wav_path"] == str(tmp_path / "old_master.wav")
    assert restored["segments"][0]["spoken_text"] == "Hello."
    assert restored["segments"][0]["audio_path"] == str(old_audio)
    assert restored["rendered_segments"] == 1
    with pytest.raises(RuntimeError, match="injected export failure"):
        podcasts._regenerate_segment_locked(episode["id"], old_segment["id"],
                                            RegenerateSegmentRequest(spoken_text="Hello."))
    assert db.get_episode(episode["id"])["segments"][0]["audio_path"] == str(old_audio)
    assert np.allclose(sf.read(old_audio, dtype="float32")[0], 0.1, atol=1e-4)


def test_failed_audio_qa_prevents_master_publication(tmp_path, monkeypatch):
    import numpy as np
    import soundfile as sf
    from workflows import podcast_workflow

    db = DatabaseManager(str(tmp_path / "podx.db"))
    project = db.create_project("QA gate", "Male: Hello.")
    episode = db.create_episode(project["id"], "QA gate")
    db.set_episode_segments(episode["id"], [
        {"sequence_index": 0, "speaker_tag": "Male", "voice_profile_id": "M10", "spoken_text": "Hello."},
    ])
    segment = db.get_episode(episode["id"])["segments"][0]
    audio = tmp_path / "line.wav"
    sf.write(audio, np.full(24000, 0.1, dtype=np.float32), 24000)
    db.update_segment_rendered(segment["id"], str(audio), 1.0)
    monkeypatch.setattr(podcast_workflow, "db_manager", db)
    workflow = podcast_workflow.PodcastProductionWorkflow(episode["id"])
    monkeypatch.setattr(workflow, "_validate_continuity", lambda _chunks: None)
    monkeypatch.setattr(workflow, "_master_and_export", lambda _chunks: {"wav": "candidate.wav"})
    monkeypatch.setattr(workflow, "_run_quality_audit", lambda _master: {
        "status": "failed", "reason": "source segment clipped"})
    published = []
    monkeypatch.setattr(workflow, "_finalize_episode", lambda *_args: published.append(True))
    with pytest.raises(RuntimeError, match="Audio QA failed"):
        workflow.rebuild_from_rendered_segments()
    assert not published


def test_no_audio_is_not_reported_as_passed():
    from workflows.podcast_workflow import PodcastProductionWorkflow
    report = PodcastProductionWorkflow("review")._run_quality_audit({"duration_seconds": 0})
    assert report["status"] == "failed"
    assert report["checks"]["script_completeness_pct"] is None


def test_failed_workflow_stays_failed(tmp_path, monkeypatch):
    from workflows import podcast_workflow
    db = DatabaseManager(str(tmp_path / "podx.db"))
    db.seed_default_voices("configs/voice_profiles.json")
    project = db.create_project("Failure test", "Male: Hello.\nFemale: Hi.")
    episode = db.create_episode(project["id"], "Failure test")
    monkeypatch.setattr(podcast_workflow, "db_manager", db)
    workflow = podcast_workflow.PodcastProductionWorkflow(episode["id"])

    def failure():
        raise RuntimeError("injected model failure")

    monkeypatch.setattr(workflow, "_generate_speech_segments", failure)
    with pytest.raises(RuntimeError, match="injected model failure"):
        workflow.execute()
    result = db.get_episode(episode["id"])
    assert result["status"] == "failed"
    assert "injected model failure" in result["error_message"]


def test_mapped_names_are_preserved_and_finetuning_is_truthful(tmp_path, monkeypatch):
    script = "LANGUAGE: Hinglish\nRahul: Namaste.\nPriya: Hello."
    parsed = ScriptParser.parse(script, speaker_mapping={"Rahul": "M10", "Priya": "F09"})
    assert parsed.speaker_mapping == {"Rahul": "M10", "Priya": "F09"}

    from backend.api import finetuning
    from backend.api.finetuning import LaunchJobRequest
    from fastapi import HTTPException
    db = DatabaseManager(str(tmp_path / "train.db"))
    monkeypatch.setattr(finetuning, "db_manager", db)
    dataset = db.create_dataset("Empty", "Voice", consent_confirmed=True)
    with pytest.raises(HTTPException) as error:
        finetuning.launch_training_job(LaunchJobRequest(dataset_id=dataset["id"]))
    assert error.value.status_code == 501
    assert db.get_all_finetuning_jobs() == []


def test_chat_accepts_a_two_line_hinglish_script_without_starting_a_fake_job(tmp_path, monkeypatch):
    from fastapi import BackgroundTasks
    from backend.api import chat
    from backend.api.chat import ChatRequest
    db = DatabaseManager(str(tmp_path / "api.db"))
    db.seed_default_voices("configs/voice_profiles.json")
    monkeypatch.setattr(chat, "db_manager", db)
    queued = BackgroundTasks()
    response = chat.handle_chat_message(ChatRequest(
        message="Male: Namaste dosto.\nFemale: Kya haal hai?",
        language="Hinglish", generate=True), queued)
    project = db.get_project(response["project_id"])
    assert response["is_podcast_job"]
    assert project["speaker_mapping"] == {"Male": "M10", "Female": "F09"}
    assert "LANGUAGE: Hinglish" in project["raw_script"]
    assert len(queued.tasks) == 1
    chat.active_jobs.pop(response["episode_id"], None)

    warning = chat.handle_chat_message(ChatRequest(
        message="Male: Aaj hum 37 examples dekhenge.\nFemale: Haan, bilkul.",
        language="Hinglish", generate=True), BackgroundTasks())
    assert "37" in warning["production_warnings"][0]
    chat.active_jobs.pop(warning["episode_id"], None)
