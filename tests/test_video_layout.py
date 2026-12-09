import copy
import json
import shutil
import struct
import subprocess
import wave

import pytest
from pydantic import ValidationError

from backend.api.video import RenderRequest
from backend.core.video_layout import VideoLayout, FORMATS
from backend.core.video_compositor import build_command


def test_layout_rejects_offscreen_unknown_and_duplicate_layers():
    original = VideoLayout().model_dump()
    for change in ("outside", "duplicate", "missing", "infinite", "path"):
        value = copy.deepcopy(original)
        if change == "outside":
            value["elements"]["left_photo"]["x"] = 99
        elif change == "duplicate":
            value["order"][-1] = "left_photo"
        elif change == "missing":
            del value["elements"]["captions"]
        elif change == "infinite":
            value["elements"]["captions"]["font_size"] = float("nan")
        else:
            value["background_image"] = "../../private-file"
        with pytest.raises(ValidationError):
            VideoLayout.model_validate(value)


@pytest.mark.parametrize("format", FORMATS)
def test_real_export_matches_moved_layer_and_background(tmp_path, format):
    """Decode an actual MP4: catch right-only indexing and format/crop regressions."""
    if not shutil.which("ffmpeg") or not shutil.which("ffprobe"):
        pytest.skip("FFmpeg is required for compositor integration")
    audio = tmp_path / "audio.wav"
    with wave.open(str(audio), "wb") as output:
        output.setparams((1, 2, 16000, 0, "NONE", "not compressed"))
        output.writeframes(struct.pack("<h", 0) * 19200)
    # Small diagnostic image fixtures, independent of the user's uploaded assets.
    for name, rgb in [("portrait", (220, 20, 20)), ("background", (20, 200, 20))]:
        (tmp_path / f"{name}.ppm").write_bytes(b"P6\n60 40\n255\n" + bytes(rgb) * 2400)
    request = RenderRequest(source_id="test", cues=[{"start_time": 0, "end_time": 1, "text": "A caption", "speaker": "HOST 2"}], right_image="portrait", animation="none")
    request.layout.format = format
    request.layout.background_image = "background"
    request.layout.background_dim = .2
    request.layout.elements["right_photo"].x = 20
    request.layout.elements["right_photo"].y = 30
    request.layout.elements["right_photo"].w = 40
    request.layout.elements["right_photo"].h = 40
    for key in ("left_photo", "left_name", "right_name"):
        request.layout.elements[key].visible = False
    command = build_command(request, audio, tmp_path, lambda name: tmp_path / f"{name}.ppm", 1.2)
    options = {"capture_output": True, "creationflags": getattr(subprocess, "CREATE_NO_WINDOW", 0)}
    result = subprocess.run(command, cwd=tmp_path, **options)
    assert result.returncode == 0, result.stderr.decode(errors="replace")
    video = tmp_path / "video.mp4"
    info = json.loads(subprocess.check_output(["ffprobe", "-v", "error", "-show_streams", "-show_format", "-of", "json", str(video)], creationflags=options["creationflags"]))
    width, height = FORMATS[format]
    stream = next(s for s in info["streams"] if s["codec_type"] == "video")
    assert (stream["width"], stream["height"]) == (width, height)
    assert 1.15 < float(info["format"]["duration"]) < 1.4
    frame = subprocess.run(["ffmpeg", "-v", "error", "-ss", "0.3", "-i", str(video), "-frames:v", "1", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], **options)
    assert frame.returncode == 0

    def pixel(x, y):
        offset = (round(y * height) * width + round(x * width)) * 3
        return tuple(frame.stdout[offset:offset + 3])

    red = pixel(.4, .5)
    assert red[0] > 180 and red[1] < 50, red
    green = pixel(.05, .05)
    assert 140 < green[1] < 180 and green[0] < 30, green
    outside = pixel(.65, .5)
    assert outside[1] > 140 and outside[0] < 30, outside
    assert (tmp_path / "design.json").exists()


def test_hidden_layers_are_not_in_export_and_order_is_preserved(tmp_path):
    request = RenderRequest(source_id="test", cues=[], left_image="left", right_image="right")
    request.layout.elements["left_photo"].visible = False
    request.layout.elements["visualizer"].visible = False
    request.layout.order = list(reversed(request.layout.order))
    command = build_command(request, tmp_path / "audio.wav", tmp_path, lambda name: tmp_path / f"{name}.png", 2)
    graph = command[command.index("-filter_complex") + 1]
    assert "left.png" not in " ".join(command)
    assert "showwaves" not in graph
    assert graph.index("captions.ass") < graph.index("right_name.ass")
    assert "[2:v]" in graph  # Right image is the first image input.
