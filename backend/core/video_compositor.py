"""Build a local FFmpeg composition from the editor's layer geometry."""
import json
from pathlib import Path

from backend.core.video_layout import FORMATS, image_filter


def ass_time(seconds):
    hours, remainder = divmod(round(seconds * 100), 360000)
    minutes, remainder = divmod(remainder, 6000)
    whole, fraction = divmod(remainder, 100)
    return f"{hours}:{minutes:02}:{whole:02}.{fraction:02}"


def ass_escape(text):
    # ASS backslashes and braces are markup, never accept user override commands.
    return text.replace("\\", "＼").replace("{", "｛").replace("}", "｝").replace("\r", "").replace("\n", "\\N")


def write_text_layer(path, width, height, font_size, color, events):
    # libass sizes by ascender+descender; CSS sizes by em. Nirmala UI's
    # Windows metrics are 2210+514 over 2048 units. Match the editor's px size.
    font_size *= 2724 / 2048
    ass_color = f"&H00{color[4:6]}{color[2:4]}{color[0:2]}"
    header = (
        f"[Script Info]\nScriptType: v4.00+\nPlayResX: {width}\nPlayResY: {height}\nWrapStyle: 0\n"
        "[V4+ Styles]\nFormat: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding\n"
        f"Style: Default,Nirmala UI,{font_size},{ass_color},&H00000000,&H00202020,&H99000000,1,0,0,0,100,100,0,0,1,2,1,5,6,6,3,1\n"
        "[Events]\nFormat: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text\n"
    )
    path.write_text(header + "\n".join(
        f"Dialogue: 0,{ass_time(start)},{ass_time(end)},Default,,0,0,0,,{ass_escape(text)}"
        for start, end, text in events
    ), encoding="utf-8")


def build_command(request, audio: Path, folder: Path, resolve_image, duration: float):
    layout = request.layout
    width, height = FORMATS[layout.format]
    length = min(duration, 12) if request.preview else duration
    (folder / "design.json").write_text(request.model_dump_json(indent=2), encoding="utf-8")
    (folder / "captions.json").write_text(json.dumps([c.model_dump() for c in request.cues], ensure_ascii=False, indent=2), encoding="utf-8")
    inputs = ["-f", "lavfi", "-i", f"color=c=0x{request.background}:s={width}x{height}:r=30", "-i", str(audio.resolve())]
    filters = ["[0:v]format=rgba[base]"]
    current = "base"
    input_index = 2

    def image_input(image_id):
        nonlocal input_index
        source = input_index
        inputs.extend(["-loop", "1", "-framerate", "30", "-i", str(resolve_image(image_id).resolve())])
        input_index += 1
        return source

    if layout.background_image:
        source = image_input(layout.background_image)
        filters.extend([
            f"[{source}:v]{image_filter(width, height, layout.background_fit, layout.background_x, layout.background_y)}[bg]",
            f"[{current}][bg]overlay=0:0:shortest=1,format=rgba,colorchannelmixer=rr={1-layout.background_dim}:gg={1-layout.background_dim}:bb={1-layout.background_dim}[backdrop]",
        ])
        current = "backdrop"

    for index, key in enumerate(layout.order):
        item = layout.elements[key]
        if not item.visible or (key == "visualizer" and request.animation == "none"):
            continue
        x, y, w, h = item.pixels(width, height)
        label = f"layer{index}"
        if key.endswith("_photo"):
            left = key == "left_photo"
            image_id = request.left_image if left else request.right_image
            if not image_id:
                continue
            source = image_input(image_id)
            intervals = [f"between(t\\,{c.start_time}\\,{c.end_time})" for c in request.cues if c.speaker == ("HOST 1" if left else "HOST 2")]
            border = max(2, round(width * .003))
            chain = f"[{source}:v]{image_filter(w, h, item.fit, item.focal_x, item.focal_y)},drawbox=x=0:y=0:w=iw:h=ih:color=0x64748b:t={border}"
            if intervals:
                chain += f",drawbox=x=0:y=0:w=iw:h=ih:color=0x{request.accent}:t={border}:enable='{'+'.join(intervals)}'"
            filters.append(chain + f"[{label}]")
        elif key == "visualizer":
            visual = (f"showwaves=s={w}x{h}:mode=cline:colors=0x{request.accent}:r=30:draw=full" if request.animation == "wave"
                      else f"showfreqs=s={w}x{h}:mode=bar:ascale=sqrt:fscale=log:colors=0x{request.accent}:r=30")
            filters.append(f"[1:a]{visual},format=rgba[{label}]")
        else:
            events = [(c.start_time, c.end_time, c.text) for c in request.cues] if key == "captions" else [(0, length, item.text)]
            filename = f"{key}.ass"
            write_text_layer(folder / filename, w, h, item.font_size, request.caption_color, events)
            filters.append(f"color=c=black@0:s={w}x{h}:r=30,format=rgba,subtitles=filename={filename}:alpha=1[{label}]")
        next_label = f"composite{index}"
        filters.append(f"[{current}][{label}]overlay={x}:{y}:shortest=1[{next_label}]")
        current = next_label
    filters.append(f"[{current}]format=yuv420p[out]")
    return ["ffmpeg", "-y", "-hide_banner", "-loglevel", "error", "-filter_complex_threads", "1", *inputs,
            "-filter_complex", ";".join(filters), "-map", "[out]", "-map", "1:a:0", "-t", str(length),
            "-c:v", "libx264", "-threads", "2", "-preset", "veryfast", "-crf", "20", "-pix_fmt", "yuv420p",
            "-c:a", "aac", "-b:a", "192k", "-shortest", "-movflags", "+faststart", "video.mp4"]
