"""
Unit and integration tests for PodX FastAPI Endpoints.
"""
from fastapi.testclient import TestClient
from backend.main import app

client = TestClient(app)

def test_health_check():
    res = client.get("/api/health")
    assert res.status_code == 200
    data = res.json()
    assert data["status"] == "healthy"

def test_get_voices():
    res = client.get("/api/voices")
    assert res.status_code == 200
    voices = res.json()
    assert len(voices) >= 24
    voice_ids = [v["id"] for v in voices]
    assert "M01" in voice_ids
    assert "F01" in voice_ids

def test_hardware_status():
    res = client.get("/api/system/hardware")
    assert res.status_code == 200
    hw = res.json()
    assert "cpu" in hw
    assert "ram" in hw
    assert "gpu" in hw


def test_hardware_poll_avoids_memory_shell_and_hides_gpu_helpers(monkeypatch):
    from scripts import detect_hardware

    calls = []

    def fake_check_output(command, **kwargs):
        calls.append((command, kwargs))
        if any("--query-gpu=" in part for part in command):
            return "NVIDIA GeForce RTX 3050, 4096, 3000, 555.1\n"
        return "CUDA Version: 12.8"

    monkeypatch.setattr(detect_hardware.subprocess, "check_output", fake_check_output)
    total, available = detect_hardware.get_system_memory()
    assert total > 0 and available > 0
    assert calls == []

    gpu = detect_hardware.get_gpu_info()
    assert gpu["available"] is True
    assert len(calls) == 2
    assert all(kwargs["creationflags"] == detect_hardware._NO_WINDOW
               for _command, kwargs in calls)

def test_chat_conversational_response():
    res = client.post("/api/chat", json={"message": "Hello, how does PodX work?"})
    assert res.status_code == 200
    data = res.json()
    assert "reply" in data
    assert not data.get("is_podcast_job", False)
