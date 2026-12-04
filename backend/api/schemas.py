"""Request bodies (validated by pydantic)."""
from __future__ import annotations

from typing import Optional

from pydantic import BaseModel, ConfigDict, Field
from typing_extensions import Literal


class SettingsPatch(BaseModel):
    """Only settings that the Python engine really supports.  Unknown keys are rejected."""
    model_config = ConfigDict(extra="forbid")

    camera_source: Optional[str] = Field(None, max_length=500)
    mirror: Optional[bool] = None
    smoothing_alpha: Optional[float] = Field(None, ge=0.05, le=1.0)
    deadzone_px: Optional[int] = Field(None, ge=0, le=60)
    click_mode: Optional[Literal["off", "dwell", "blink"]] = None
    dwell_time_s: Optional[float] = Field(None, ge=0.5, le=3.0)
    show_overlay: Optional[bool] = None


class EnableControl(BaseModel):
    model_config = ConfigDict(extra="forbid")
    confirm: bool = False
