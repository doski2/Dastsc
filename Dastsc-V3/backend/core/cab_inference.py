"""
cab_inference.py — Enriquece telemetría Lua con datos RailDriver (WheelSpeedMS, TrackMPH, LocoName).

ActiveCab lo resuelve nexus-kernel (DataNormalizer.inferActiveCab) con latch propio.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict, Optional

from core.raildriver import RailDriverClient, get_raildriver_client


@dataclass
class CabInferenceState:
    """Mantenido por compatibilidad; el latch de cabina vive en nexus-kernel."""

    latched_cab: int = 0


def enrich_cab_telemetry(
    data: Dict[str, Any],
    state: Optional[CabInferenceState] = None,
    client: Optional[RailDriverClient] = None,
) -> None:
    """Añade WheelSpeedMS/TrackMPH/LocoName in-place. No modifica ActiveCab."""
    del state  # latch en kernel; param conservado para main.py
    rd = client or get_raildriver_client()
    if not rd.available:
        return

    loco = rd.get_loco_names()
    if loco:
        data["LocoName"] = " / ".join(loco)

    wheel_ms = rd.get_value("WheelSpeedAbsMS")
    track_mph = rd.get_value("TrackMPH")
    if wheel_ms is not None:
        data["WheelSpeedMS"] = wheel_ms
    if track_mph is not None:
        data["TrackMPH"] = track_mph
