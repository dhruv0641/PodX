"""Validated, resolution-independent layout shared by preview and video export."""
from typing import Literal

from pydantic import BaseModel, Field, model_validator

LAYER_IDS = ("left_photo", "right_photo", "visualizer", "left_name", "right_name", "captions")
FORMATS = {"landscape": (1280, 720), "portrait": (720, 1280), "square": (1080, 1080)}


class Layer(BaseModel):
    x: float = Field(ge=0, le=100, allow_inf_nan=False)
    y: float = Field(ge=0, le=100, allow_inf_nan=False)
    w: float = Field(ge=3, le=100, allow_inf_nan=False)
    h: float = Field(ge=3, le=100, allow_inf_nan=False)
    visible: bool = True
    locked: bool = False
    font_size: float = Field(default=25, ge=12, le=120, allow_inf_nan=False)
    text: str = Field(default="", max_length=80)
    fit: Literal["cover", "contain"] = "cover"
    focal_x: float = Field(default=50, ge=0, le=100, allow_inf_nan=False)
    focal_y: float = Field(default=50, ge=0, le=100, allow_inf_nan=False)

    @model_validator(mode="after")
    def inside_frame(self):
        if self.x + self.w > 100.001 or self.y + self.h > 100.001:
            raise ValueError("Every layer must stay inside the video frame")
        return self

    def pixels(self, width, height):
        # Even sizes allow all FFmpeg filters and H.264 pixel formats.
        w = max(2, round(self.w * width / 200) * 2)
        h = max(2, round(self.h * height / 200) * 2)
        return min(round(self.x * width / 100), width - w), min(round(self.y * height / 100), height - h), w, h


def default_elements():
    return {
        "left_photo": Layer(x=7, y=14, w=29, h=51),
        "right_photo": Layer(x=64, y=14, w=29, h=51),
        "left_name": Layer(x=7, y=6, w=29, h=7, text="HOST 1"),
        "right_name": Layer(x=64, y=6, w=29, h=7, text="HOST 2"),
        "visualizer": Layer(x=33, y=52, w=34, h=15),
        "captions": Layer(x=6, y=76, w=88, h=20, font_size=46),
    }


class VideoLayout(BaseModel):
    version: Literal[1] = 1
    format: Literal["landscape", "portrait", "square"] = "landscape"
    elements: dict[str, Layer] = Field(default_factory=default_elements)
    order: list[str] = Field(default_factory=lambda: list(LAYER_IDS))
    background_image: str | None = Field(default=None, pattern=r"^(?:[a-f0-9]{32}|preset-left|preset-right)$")
    background_fit: Literal["cover", "contain"] = "cover"
    background_x: float = Field(default=50, ge=0, le=100, allow_inf_nan=False)
    background_y: float = Field(default=50, ge=0, le=100, allow_inf_nan=False)
    background_dim: float = Field(default=.15, ge=0, le=1, allow_inf_nan=False)

    @model_validator(mode="after")
    def known_layers(self):
        if set(self.elements) != set(LAYER_IDS) or set(self.order) != set(LAYER_IDS) or len(self.order) != len(LAYER_IDS):
            raise ValueError("Layout must contain each of the six layers exactly once")
        return self


def image_filter(width, height, fit, focus_x, focus_y):
    """Match CSS object-fit and object-position, preserving transparent images."""
    if fit == "cover":
        return (f"scale={width}:{height}:force_original_aspect_ratio=increase,"
                f"crop={width}:{height}:(iw-ow)*{focus_x / 100}:(ih-oh)*{focus_y / 100},setsar=1,format=rgba")
    return (f"scale={width}:{height}:force_original_aspect_ratio=decrease,setsar=1,format=rgba,"
            f"pad={width}:{height}:(ow-iw)*{focus_x / 100}:(oh-ih)*{focus_y / 100}:color=black@0")
