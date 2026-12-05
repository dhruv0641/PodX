"""The displayed left/right assignment must match the saved generation mapping."""
from fastapi.testclient import TestClient
import pytest

from backend.api import chat
from backend.main import app
from database.db_manager import DatabaseManager


@pytest.fixture
def setup_client(tmp_path, monkeypatch):
    db = DatabaseManager(str(tmp_path / "podx.db"))
    db.seed_default_voices("configs/voice_profiles.json")
    monkeypatch.setattr(chat, "db_manager", db)
    monkeypatch.setattr(chat, "run_workflow_job", lambda _episode_id: None)
    return TestClient(app), db


def test_preview_assigns_by_speaker_role_even_when_female_speaks_first(setup_client):
    client, db = setup_client
    payload = {
        "message": "TITLE: Episode\nFEMALE (Emma): Hello.\nMALE (Alex): Hi.",
        "language": "Hinglish", "left_voice_id": "M13", "right_voice_id": "F13",
    }
    response = client.post("/api/chat/preview", json=payload)
    assert response.status_code == 200
    data = response.json()
    assert data["assignments"]["left"]["script_label"] == "MALE (Alex)"
    assert data["assignments"]["right"]["script_label"] == "FEMALE (Emma)"
    assert data["speaker_mapping"] == {"MALE (Alex)": "M13", "FEMALE (Emma)": "F13"}
    assert db.get_all_conversations() == []

    generated = client.post("/api/chat", json={**payload, "generate": True})
    assert generated.status_code == 200
    assert db.get_project(generated.json()["project_id"])["speaker_mapping"] == data["speaker_mapping"]
    chat.active_jobs.pop(generated.json()["episode_id"], None)


def test_preview_lists_language_mismatch_as_warning_but_rejects_wrong_role(setup_client):
    client, _db = setup_client
    script = "HOST 1: Welcome.\nHOST 2: Hello."
    base = {"message": script, "language": "English", "left_voice_id": "M01", "right_voice_id": "F01"}
    assert client.post("/api/chat/preview", json=base).status_code == 200
    assert client.post("/api/chat/preview", json={**base, "left_voice_id": "F01"}).status_code == 422
    mixed = client.post("/api/chat/preview", json={**base, "language": "Hinglish"})
    assert mixed.status_code == 200
    assert len([warning for warning in mixed.json()["warnings"] if "pronunciation" in warning]) == 2
    assert mixed.json()["speaker_mapping"] == {"HOST 1": "M01", "HOST 2": "F01"}
    assert client.post("/api/chat/preview", json={**base, "message": "LANGUAGE: Hinglish\n" + script}).status_code == 422


def test_preview_rejects_ambiguous_same_role_labels(setup_client):
    client, _db = setup_client
    response = client.post("/api/chat/preview", json={
        "message": "MALE (Alex): Hello.\nMALE (Sam): Hi.",
        "language": "English", "left_voice_id": "M01", "right_voice_id": "F01",
    })
    assert response.status_code == 422
    assert "one male" in response.json()["detail"]
