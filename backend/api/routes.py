"""REST endpoints.  Everything except ``/api/health`` needs the pairing token."""
from __future__ import annotations

from typing import Optional

from fastapi import APIRouter, Depends

from .. import __version__
from ..services.agent import Agent
from .deps import get_agent, require_auth
from .schemas import EnableControl, SettingsPatch

public = APIRouter(prefix="/api")
router = APIRouter(prefix="/api", dependencies=[Depends(require_auth)])


# ------------------------------------------------------------------ public
@public.get("/health")
def health(agent: Agent = Depends(get_agent)):
    """Lets the dashboard detect that an agent is running (no private data)."""
    return {"app": "eyecursor-agent", "version": __version__, "auth": "bearer", "view_only": agent.view_only}


# ------------------------------------------------------------------ status
@router.get("/status")
def status(agent: Agent = Depends(get_agent)):
    return agent.snapshot()


@router.get("/logs")
def logs(since: int = 0, agent: Agent = Depends(get_agent)):
    return {"logs": agent.logs_since(since)}


# ------------------------------------------------------------------ camera
@router.post("/camera/start")
def camera_start(agent: Agent = Depends(get_agent)):
    return agent.start_camera()


@router.post("/camera/stop")
def camera_stop(agent: Agent = Depends(get_agent)):
    return agent.stop_camera()


@router.get("/cameras")
def cameras(agent: Agent = Depends(get_agent)):
    return agent.cameras()


@router.post("/cameras/scan")
def cameras_scan(agent: Agent = Depends(get_agent)):
    agent.scan_cameras()
    return agent.cameras()


# ------------------------------------------------------------------ calibration
@router.get("/calibration")
def calibration_get(agent: Agent = Depends(get_agent)):
    return agent.snapshot()["calibration"]


@router.post("/calibration/start")
def calibration_start(agent: Agent = Depends(get_agent)):
    return agent.start_calibration()


@router.post("/calibration/cancel")
def calibration_cancel(agent: Agent = Depends(get_agent)):
    return agent.cancel_calibration()


# ------------------------------------------------------------------ cursor control
@router.post("/control/enable")
def control_enable(body: EnableControl, agent: Agent = Depends(get_agent)):
    return agent.enable_control(body.confirm)


@router.post("/control/disable")
def control_disable(agent: Agent = Depends(get_agent)):
    return agent.disable_control()


@router.post("/control/emergency-stop")
def control_emergency_stop(agent: Agent = Depends(get_agent)):
    return agent.emergency_stop("dashboard")


# ------------------------------------------------------------------ settings
@router.get("/settings")
def settings_get(agent: Agent = Depends(get_agent)):
    return {"settings": agent.settings_dict()}


@router.patch("/settings")
def settings_patch(body: SettingsPatch, agent: Agent = Depends(get_agent)):
    return agent.update_settings(body.model_dump(exclude_none=True))


# ------------------------------------------------------------------ analytics
@router.get("/analytics")
def analytics(session: Optional[str] = None, agent: Agent = Depends(get_agent)):
    return agent.tracker.analytics(session)


@router.delete("/analytics")
def analytics_clear(agent: Agent = Depends(get_agent)):
    return {"deleted": agent.tracker.clear()}
