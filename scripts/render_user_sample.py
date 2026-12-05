"""Render the supplied two-host acceptance script using local speech inference."""
import json
import socket
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from audio_engine.script_parser import ScriptParser
from database.db_manager import db_manager
from workflows.podcast_workflow import PodcastProductionWorkflow


def deny_network(*_args, **_kwargs):
    raise RuntimeError("Network access is disabled during this render")


def main():
    source = (Path(__file__).resolve().parent.parent /
              "tests/fixtures/user_hinglish_sample.txt").read_text(encoding="utf-8")
    script = "LANGUAGE: Hinglish\n[INTRO MUSIC - 3 seconds]\n" + source
    parsed = ScriptParser.parse(script)
    assert parsed.speaker_mapping == {"MALE (Alex)": "M10", "FEMALE (Emma)": "F09"}
    db_manager.seed_default_voices(str(Path(__file__).resolve().parent.parent /
                                       "configs/voice_profiles.json"))
    project = db_manager.create_project("AI in Everyday Life — Alex and Emma", script,
                                        speaker_mapping=parsed.speaker_mapping)
    episode = db_manager.create_episode(project["id"], "AI in Everyday Life — Alex and Emma")
    socket.socket.connect = deny_network
    socket.socket.connect_ex = deny_network
    socket.create_connection = deny_network
    result = PodcastProductionWorkflow(episode["id"]).execute()
    print(json.dumps({"episode_id": episode["id"], "project_id": project["id"],
                      "duration_seconds": result["duration_seconds"],
                      "files": result["master_paths"],
                      "qa": result["qa_report"]}, indent=2))


if __name__ == "__main__":
    main()
