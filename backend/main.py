"""
main.py — Backend Nexus V4: WebSocket de telemetría y REST auxiliar.
"""
from contextlib import asynccontextmanager
from fastapi import FastAPI, WebSocket, WebSocketDisconnect, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from typing import Any, Dict, List, Optional
import asyncio
import json
import logging
import math
import os
import re
import sys
import time
from datetime import datetime, timezone

# Con reload=True, uvicorn importa este módulo en un worker sin ejecutar __main__.
if sys.platform == "win32":
    asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())

from core.parser import parse_telemetry_line
from core.profiles import ProfileManager
from core.raildriver import get_raildriver_client
from core.tsc_paths import railworks_path
import core.ocr_hud as ocr_hud
import core.brake_log as brake_log
import core.session_log as session_log
import core.command_bus as command_bus
import core.station_distance as station_distance
from core.cab_inference import CabInferenceState, enrich_cab_telemetry
from core.agent_sidecar import get_agent_sidecar
from core.auto_loop import get_auto_loop

_BACKEND_DIR = os.path.dirname(os.path.abspath(__file__))
_DEFAULT_PROFILES_DIR = os.path.normpath(os.path.join(_BACKEND_DIR, "..", "profiles"))

# Ruta de RailWorks configurable con NEXUS_RAILWORKS_DIR (F17).
_GETDATA_PLUGIN_PATH = railworks_path("plugins", "GetData.txt")
_GETDATA_ALT_PATH = railworks_path("GetData.txt")
_SENDCOMMAND_FILENAME = "SendCommand.txt"


def _telemetry_int(data: Dict[str, Any], key: str, default: int = 1) -> int:
    try:
        return int(float(data.get(key) or default))
    except (TypeError, ValueError):
        return default


def _telemetry_float_from_keys(data: Dict[str, Any], *keys: str, default: float = 0.0) -> float:
    for key in keys:
        if key in data:
            try:
                return float(data[key])
            except (TypeError, ValueError):
                pass
    return default

_CORS_ORIGINS = [
    # Solo el frontend V4 (Vite, strictPort 5175). El V3 (5173/5174) está retirado.
    "http://localhost:5175",
    "http://127.0.0.1:5175",
]

# Solo este PC (F8): el backend escucha en loopback. Aun así, cualquier web abierta en el navegador
# puede llamar a localhost; el CORS no protege el WebSocket ni los POST "simples", así que se
# rechaza todo Origin que no sea la UI. Sin Origin = cliente no navegador (scripts, tests).
_BIND_HOST = "127.0.0.1"


def _origin_allowed(origin: Optional[str]) -> bool:
    return not origin or origin in _CORS_ORIGINS

_POLL_INTERVAL_S = 0.01
_HEARTBEAT_EVERY_N = 200  # a 100 Hz → keep-alive cada ~2 s si GetData no cambia
_GAME_LINK_STALE_S = 4.0
_DOOR_OPEN_THRESHOLD = 0.5
_PROFILE_SYNC_INTERVAL_S = 2.0


def _sanitize(obj: Any) -> Any:
    """Reemplaza float no finitos por 0 para que JSON.parse no falle en el frontend."""
    if isinstance(obj, float):
        return obj if math.isfinite(obj) else 0.0
    if isinstance(obj, dict):
        return {k: _sanitize(v) for k, v in obj.items()}
    if isinstance(obj, list):
        return [_sanitize(v) for v in obj]
    return obj


def _resolve_profiles_dir(candidates: Optional[List[str]] = None) -> str:
    """Primera carpeta de perfiles existente; fallback al path por defecto del repo."""
    if candidates is None:
        env_dir = os.environ.get("NEXUS_PROFILES_DIR", "").strip()
        candidates = [
            env_dir,
            os.path.normpath(os.path.join(os.getcwd(), "profiles")),
            os.path.normpath(os.path.join(os.getcwd(), "..", "profiles")),
            os.path.normpath(os.path.join(os.getcwd(), "..", "..", "profiles")),
            _DEFAULT_PROFILES_DIR,
        ]
    for path in candidates:
        if path and os.path.isdir(path):
            return path
    return _DEFAULT_PROFILES_DIR


def _resolve_getdata_path(
    plugin_path: str = _GETDATA_PLUGIN_PATH,
    alt_path: str = _GETDATA_ALT_PATH,
) -> Optional[str]:
    """Ruta activa de GetData.txt del plugin TSC, o None si no existe."""
    if os.path.exists(plugin_path):
        return plugin_path
    if os.path.exists(alt_path):
        return alt_path
    return None


def _resolve_send_command_path(
    plugin_path: str = _GETDATA_PLUGIN_PATH,
    alt_path: str = _GETDATA_ALT_PATH,
) -> Optional[str]:
    """Ruta de SendCommand.txt junto a GetData.txt del plugin TSC."""
    getdata = _resolve_getdata_path(plugin_path, alt_path)
    if not getdata:
        return None
    return os.path.join(os.path.dirname(getdata), _SENDCOMMAND_FILENAME)


# Lua cierra cada línea con `|SimulationTime:%.2f`; si falta o está cortada, la lectura pilló
# la escritura a medias (io.open "w" + write no es atómico).
_GETDATA_COMPLETE_RE = re.compile(r"\|SimulationTime:-?\d+\.\d{2}$")


def _read_complete_getdata_line(path: str) -> Optional[str]:
    """Primera línea de GetData.txt si está completa; None si está vacía o truncada."""
    try:
        with open(path, "r", encoding="utf-8") as f:
            line = f.readline().strip()
    except (OSError, UnicodeDecodeError):
        return None
    if not _GETDATA_COMPLETE_RE.search(line):
        return None
    return line


def _doors_open(door_l: float, door_r: float, threshold: float = _DOOR_OPEN_THRESHOLD) -> bool:
    return door_l > threshold or door_r > threshold


def _apply_ocr_metadata(data: Dict[str, Any], ocr_result: Dict[str, Any]) -> None:
    """Metadatos OCR (sin distancia — la distancia la calcula StationDistanceTracker)."""
    if ocr_result.get("station_name"):
        data["StationNameOCR"] = ocr_result["station_name"]
    if ocr_result.get("eta"):
        data["StationETA"] = ocr_result["eta"]
    if ocr_result.get("scheduled_time"):
        data["StationScheduled"] = ocr_result["scheduled_time"]


def _log_ocr_session_event(
    event: str,
    tracker: station_distance.StationDistanceTracker,
    result: Optional[Dict[str, Any]] = None,
    error: Optional[str] = None,
) -> None:
    """Registra captura OCR en el log de sesión V4 activo."""
    session_log._store.ensure_active_session({"source": "backend_ocr"})
    payload: Dict[str, Any] = {
        "type": "ocr_capture",
        "t": time.time(),
        "wall": datetime.now(timezone.utc).isoformat(),
        "event": event,
    }
    if result:
        raw_text = result.get("raw_text")
        payload["parsed"] = {
            "station_name": result.get("station_name"),
            "distance_m": result.get("distance_m"),
            "eta": result.get("eta"),
            "scheduled_time": result.get("scheduled_time"),
            "distance_unit_raw": result.get("distance_unit_raw"),
            "distance_value_raw": result.get("distance_value_raw"),
            "raw_text": (raw_text[:500] + "…") if isinstance(raw_text, str) and len(raw_text) > 500 else raw_text,
        }
    if error:
        payload["error"] = error
    payload["tracker"] = tracker.debug_payload()
    session_log._store.append_active([payload])


_BACKEND_TICK_INTERVAL_S = 2.5
_last_backend_tick_at = 0.0


def _log_backend_telemetry_tick(data: Dict[str, Any], profile_id: Optional[str]) -> None:
    """Tick de respaldo desde GetData cuando V4 no vuelca eventos."""
    global _last_backend_tick_at
    if session_log._store.v4_recently_active(within_s=25.0):
        return
    now = time.time()
    if now - _last_backend_tick_at < _BACKEND_TICK_INTERVAL_S:
        return
    _last_backend_tick_at = now

    session_log._store.ensure_active_session({"source": "backend_telemetry"})
    speed_ms = station_distance.speed_ms_from_telemetry(data)
    payload: Dict[str, Any] = {
        "type": "backend_tick",
        "t": now,
        "wall": datetime.now(timezone.utc).isoformat(),
        "profileId": profile_id,
        "speed": {
            "ms": round(speed_ms, 4),
            "display": data.get("SpeedDisplay") or data.get("Speed"),
            "unit": "MPH" if int(float(data.get("SpeedoType") or 1)) == 1 else "km/h",
        },
        "brake": {
            "combined": data.get("CombinedControl") or data.get("Combined"),
            "position": data.get("TrainBrake") or data.get("VirtualBrake"),
        },
        "station": {
            "distanceM": data.get("StationDistance"),
            "nameOcr": data.get("StationNameOCR"),
            "source": data.get("StationDistanceSource"),
        },
        "signaling": {
            "aspect": data.get("NextSignalAspect"),
            "distanceM": data.get("DistToNextSignal"),
        },
        "train": {
            "name": data.get("LocoName"),
            "profileId": profile_id,
            "massT": data.get("TrainMass") or data.get("Mass"),
            "lengthM": data.get("TrainLength"),
            "consistType": data.get("ConsistType") or data.get("TrainType"),
        },
    }
    session_log._store.append_active([payload])


# Referencia al tracker activo (telemetry_reader) para API de depuración.
_active_station_tracker: Optional[station_distance.StationDistanceTracker] = None
_cab_inference_state = CabInferenceState()
_ocr_is_capturing = False
_ocr_last_result: Dict[str, Any] = {}
_last_telemetry_data: Dict[str, Any] = {}


def get_station_tracker() -> Optional[station_distance.StationDistanceTracker]:
    return _active_station_tracker


async def execute_ocr_capture(
    event: station_distance.SampleEvent = "door_anchor",
    *,
    speed_ms: float = 0.0,
    capture_time: Optional[float] = None,
) -> Dict[str, Any]:
    """Captura OCR del HUD y ancla distancia (automático o manual)."""
    global _ocr_is_capturing, _ocr_last_result

    tracker = get_station_tracker()
    if tracker is None:
        return {"ok": False, "error": "tracker_not_ready"}
    if not ocr_hud.is_available():
        return {"ok": False, "error": "ocr_unavailable"}
    if _ocr_is_capturing:
        return {"ok": False, "error": "capture_in_progress"}

    _ocr_is_capturing = True
    anchored = False
    result: Optional[Dict[str, Any]] = None
    attempt_time = capture_time or time.time()
    try:
        loop = asyncio.get_running_loop()
        result = await loop.run_in_executor(None, ocr_hud.capture_next_stop)
        if result and result.get("distance_m") is not None:
            _ocr_last_result = result
            anchored = tracker.anchor_from_ocr(
                float(result["distance_m"]),
                event=event,
                now=attempt_time,
                speed_ms=speed_ms,
                ocr_raw_m=float(result["distance_m"]),
            )
            if anchored:
                _log_ocr_session_event(event, tracker, result=result)
            else:
                reject_error = "rejected_jump"
                if (
                    event == "initial_anchor"
                    and result.get("distance_m") is not None
                    and float(result["distance_m"]) < station_distance.MIN_NEW_LEG_ANCHOR_M
                ):
                    reject_error = "rejected_platform_residual"
                _log_ocr_session_event(
                    event,
                    tracker,
                    result=result,
                    error=reject_error,
                )
        else:
            _log_ocr_session_event(
                event,
                tracker,
                result=result,
                error="no_distance_parsed",
            )
    except Exception as exc:
        print(f"[OCR] Error ({event}): {exc}")
        _log_ocr_session_event(event, tracker, error=str(exc))
        return {"ok": False, "error": str(exc), "event": event}
    finally:
        tracker.mark_ocr_capture_attempted(attempt_time)
        if event == "near_correction" and not anchored:
            ocr_m = result.get("distance_m") if result else None
            if ocr_m is None or not tracker.should_retry_near_correction(
                float(ocr_m), speed_ms,
            ):
                tracker.mark_near_correction_attempted(attempt_time)
        _ocr_is_capturing = False

    parsed = None
    if result:
        parsed = {
            "station_name": result.get("station_name"),
            "distance_m": result.get("distance_m"),
            "eta": result.get("eta"),
            "scheduled_time": result.get("scheduled_time"),
        }
    return {
        "ok": True,
        "anchored": anchored,
        "event": event,
        "parsed": parsed,
        "tracker": tracker.debug_payload(),
        "error": None if anchored else "rejected_or_unparsed",
    }


def _apply_station_distance(
    data: Dict[str, Any],
    tracker: station_distance.StationDistanceTracker,
) -> None:
    lua_dist = station_distance.normalize_lua_station_distance(
        float(data.get("StationDistance") or -1),
    )
    tracked = tracker.distance_m()

    if lua_dist is not None:
        data["StationDistanceLuaM"] = lua_dist
        data["StationDistance"] = float(lua_dist)
        data["StationDistanceSource"] = "lua"
    elif tracked is not None:
        data["StationDistance"] = round(tracked, 1)
        data["StationDistanceSource"] = "ocr_tracker"
    else:
        data["StationDistanceSource"] = "none"

    for key, value in tracker.telemetry_fields().items():
        data[key] = value


def _win_reset_exception_handler(loop: asyncio.AbstractEventLoop) -> None:
    """Suprime ConnectionResetError al cerrar WebSockets en Windows."""
    original = loop.get_exception_handler()

    def handler(lp: asyncio.AbstractEventLoop, context: dict) -> None:
        exc = context.get("exception")
        handle_str = str(context.get("handle", "") or "")
        if isinstance(exc, (ConnectionResetError, OSError)) and "_call_connection_lost" in handle_str:
            return
        if original is not None:
            original(lp, context)
        else:
            lp.default_exception_handler(context)

    loop.set_exception_handler(handler)


class TelemetryManager:
    def __init__(self, profiles_dir: Optional[str] = None):
        self.active_connections: List[WebSocket] = []
        self.active_profiles_path = profiles_dir or _resolve_profiles_dir()
        self.profile_manager = ProfileManager(self.active_profiles_path)
        self.current_profile: Optional[Dict[str, Any]] = None
        self.last_payload: Dict[str, Any] = {}
        self._profile_sync_key: str = ""
        self._last_profile_sync_at: float = 0.0
        self._last_profile_context: Dict[str, Any] = {}

    async def connect(self, websocket: WebSocket) -> None:
        await websocket.accept()
        self.active_connections.append(websocket)
        # Cliente nuevo (p. ej. UI recargada con TSC frenando): que la dedup AUTO no suprima
        # el primer mando necesario (F23).
        get_auto_loop().reset_dedup()
        await websocket.send_json(self._build_init_payload())

    def _build_init_payload(self) -> Dict[str, Any]:
        auto_loop = get_auto_loop()
        # last_payload primero: guarda el "type" (y el perfil) del último mensaje difundido y, si
        # fuera detrás, el INIT llegaba como TELEMETRY/HEARTBEAT y la UI no lo trataba como INIT.
        return {
            **self.last_payload,
            "type": "INIT",
            "available_profiles": self.profile_manager.get_all_profiles(),
            "active_profile": self.current_profile,
            "active_profile_id": self.current_profile.get("id") if self.current_profile else None,
            "policyMode": auto_loop.policy_mode,
            "backendAutoActive": auto_loop.backend_auto_active,
        }

    def disconnect(self, websocket: WebSocket) -> None:
        if websocket in self.active_connections:
            self.active_connections.remove(websocket)

    async def broadcast(self, message: dict) -> None:
        safe = _sanitize(message)
        self.last_payload.update(safe)
        for connection in list(self.active_connections):
            asyncio.create_task(self._safe_send(connection, safe))

    async def _safe_send(self, ws: WebSocket, data: dict) -> None:
        try:
            await ws.send_json(data)
        except Exception as exc:
            # Cliente caído: fuera de la lista para no seguir creando envíos condenados (F12).
            logging.debug("WS send failed, dropping client: %s", exc)
            self.disconnect(websocket=ws)

    async def handle_command(self, cmd: dict) -> dict:
        cmd_type = cmd.get("type")
        if cmd_type == "SELECT_PROFILE":
            profile_id = cmd.get("profile_id")
            if not self.profile_manager.select_manual_profile(profile_id):
                return {"type": "COMMAND_ACK", "ok": False, "error": "profile_not_found"}
            # Forzar re-sync y resolver por el mismo pipeline que AUTO (herencia + completeness).
            self._profile_sync_key = ""
            self._last_profile_sync_at = 0.0
            resolved = self.profile_manager.resolve_active_profile(**self._last_profile_context)
            if resolved is not None:
                self.current_profile = resolved
                get_auto_loop()._sidecar_config_key = None
                await self._broadcast_profile_change()
            # AUTO sin telemetría: se conserva el perfil actual hasta el próximo sync
            # (nunca se difunde null como perfil activo).
            return {"type": "COMMAND_ACK", "ok": True, "action": "profile_changed"}

        if cmd_type == "SET_POLICY":
            mode = str(cmd.get("mode") or "").upper()
            auto_loop = get_auto_loop()
            if not auto_loop.set_policy(mode):
                return {"type": "COMMAND_ACK", "ok": False, "error": "invalid_policy_mode"}
            if mode == "AUTO":
                get_agent_sidecar().start()
            backend_auto = auto_loop.backend_auto_active
            if mode == "SUGGEST":
                _purge_send_command_file()
            await self.broadcast({
                "type": "POLICY_CHANGED",
                "policyMode": auto_loop.policy_mode,
                "backendAutoActive": backend_auto,
            })
            return {
                "type": "COMMAND_ACK",
                "ok": True,
                "action": "policy_changed",
                "policyMode": auto_loop.policy_mode,
                "backendAutoActive": backend_auto,
            }

        if cmd_type == "SET_GRADIENT_SIGN":
            sign = str(cmd.get("sign") or "auto").lower()
            if sign == "plus":
                sign = "+"
            elif sign == "minus":
                sign = "-"
            auto_loop = get_auto_loop()
            if not auto_loop.set_gradient_sign(sign):
                return {"type": "COMMAND_ACK", "ok": False, "error": "invalid_gradient_sign"}
            return {
                "type": "COMMAND_ACK",
                "ok": True,
                "action": "gradient_sign_changed",
                "gradientSign": auto_loop.gradient_sign,
            }

        if cmd_type == "COMMAND":
            auto_loop = get_auto_loop()
            if auto_loop.backend_auto_active:
                return {
                    "type": "COMMAND_ACK",
                    "ok": False,
                    "error": "backend_auto_active",
                }
            control = str(cmd.get("command") or "").strip()
            try:
                value = float(cmd.get("value", 0))
            except (TypeError, ValueError):
                return {"type": "COMMAND_ACK", "ok": False, "error": "invalid_value"}
            result = command_bus.dispatch_command(
                _resolve_send_command_path(),
                control,
                value,
                self.current_profile,
                still_allowed=lambda: not auto_loop.backend_auto_active,
            )
            if result.get("error") == "cancelled":
                result["error"] = "backend_auto_active"
            if result.get("ok"):
                logging.info("COMMAND sent %s=%s", control, result.get("value"))
            else:
                logging.warning("COMMAND rejected %s: %s", control, result.get("error"))
            return {"type": "COMMAND_ACK", **result}

        if cmd_type == "OCR_CAPTURE":
            speed_ms = station_distance.speed_ms_from_telemetry(_last_telemetry_data)
            outcome = await execute_ocr_capture(
                "manual_anchor",
                speed_ms=speed_ms,
                capture_time=time.time(),
            )
            return {"type": "OCR_CAPTURE_ACK", **outcome}

        if cmd_type == "PURGE_SEND_COMMAND":
            purged = _purge_send_command_file()
            return {"type": "COMMAND_ACK", "ok": True, "action": "purged" if purged else "no_file"}

        if cmd_type == "SESSION_REGISTER":
            meta_raw = cmd.get("meta")
            register_meta: Dict[str, Any] = (
                dict(meta_raw) if isinstance(meta_raw, dict) else {}
            )
            register_meta["source"] = register_meta.get("source") or "v4_session"
            session_id = cmd.get("session_id")
            if session_id and isinstance(session_id, str):
                session_log._store.adopt_session(session_id, register_meta)
            else:
                session_id = session_log._store.ensure_active_session(register_meta)
            return {
                "type": "SESSION_ACK",
                "ok": True,
                "session_id": session_id,
            }

        if cmd_type == "SESSION_EVENTS":
            session_id = cmd.get("session_id")
            events = cmd.get("events")
            if not isinstance(session_id, str) or not isinstance(events, list):
                return {
                    "type": "SESSION_EVENTS_ACK",
                    "ok": False,
                    "error": "invalid_payload",
                }
            saved = session_log._store.append(session_id, events)
            return {
                "type": "SESSION_EVENTS_ACK",
                "ok": saved,
                "count": len(events),
            }

        return {"type": "COMMAND_ACK", "ok": False, "error": "unknown_command_type"}

    async def _broadcast_profile_change(self) -> None:
        await self.broadcast({
            "type": "PROFILE_CHANGED",
            "active_profile": self.current_profile,
            "active_profile_id": self.current_profile.get("id") if self.current_profile else None,
        })

    async def sync_auto_profile(self, lua_loco_name: str = "") -> None:
        now = time.time()
        if now - self._last_profile_sync_at < _PROFILE_SYNC_INTERVAL_S:
            return
        self._last_profile_sync_at = now

        rd = get_raildriver_client()
        # ctypes bloqueante: fuera del event loop (F15).
        snapshot = await asyncio.to_thread(rd.snapshot) if rd.available else None
        loco_names = snapshot.loco_names if snapshot else []
        if not loco_names and lua_loco_name:
            loco_names = [lua_loco_name]

        controller_names = snapshot.controller_names if snapshot else []
        limits = snapshot.limits_by_name() if snapshot else None
        sync_key = "|".join(loco_names + controller_names[:8])
        if sync_key == self._profile_sync_key and self.current_profile is not None:
            return

        self._last_profile_context = {
            "loco_names": loco_names,
            "controller_names": controller_names,
            "limits_by_name": limits,
        }
        resolved = self.profile_manager.resolve_active_profile(**self._last_profile_context)
        if resolved is None:
            return

        profile_id = resolved.get("id")
        current_id = self.current_profile.get("id") if self.current_profile else None
        if profile_id == current_id and sync_key == self._profile_sync_key:
            return

        self._profile_sync_key = sync_key
        self.current_profile = resolved
        get_auto_loop()._sidecar_config_key = None
        await self._broadcast_profile_change()


manager = TelemetryManager()


def _purge_send_command_file() -> bool:
    """Elimina SendCommand.txt + flag huérfanos (bloquean mandos del jugador en TSC)."""
    purged = command_bus.purge_lua_commands(_resolve_send_command_path())
    if purged:
        logging.info("Purged stale SendCommand / NexusApplyCommands.flag")
    return purged


@asynccontextmanager
async def lifespan(app: FastAPI):
    _win_reset_exception_handler(asyncio.get_running_loop())
    profile_count = len(manager.profile_manager.profiles)
    ocr_status = "disponible" if ocr_hud.is_available() else "no disponible"
    print(f"[Nexus] Perfiles: {manager.active_profiles_path} ({profile_count} cargados)")
    print(f"[Nexus] OCR: {ocr_status}")
    if _purge_send_command_file():
        print("[Nexus] SendCommand.txt huérfano eliminado al arranque")
    sidecar = get_agent_sidecar()
    if sidecar.start():
        print("[Nexus] Backend AUTO sidecar: activo")
    else:
        print("[Nexus] Backend AUTO sidecar: no disponible (npx/tsx)")
    asyncio.create_task(telemetry_reader())
    yield
    sidecar.stop()


app = FastAPI(title="Nexus v3 Engine", lifespan=lifespan)

@app.middleware("http")
async def _reject_foreign_origin(request: Request, call_next):
    if request.method not in ("GET", "HEAD", "OPTIONS") and not _origin_allowed(
        request.headers.get("origin"),
    ):
        # Consumir el cuerpo: si se responde con datos sin leer, uvicorn corta la conexión y el
        # cliente ve un reset en vez del 403.
        await request.body()
        return JSONResponse({"error": "origin_not_allowed"}, status_code=403)
    return await call_next(request)


app.add_middleware(
    CORSMiddleware,
    allow_origins=_CORS_ORIGINS,
    allow_credentials=False,
    allow_methods=["GET", "POST", "OPTIONS"],
    allow_headers=["*"],
)


async def telemetry_reader() -> None:
    """Bucle de sondeo de GetData.txt; OCR al cerrar puertas y corrección única cerca de estación."""
    global _active_station_tracker, _last_telemetry_data
    sync_counter = 0
    last_mtime = 0.0
    last_game_telemetry_at = 0.0
    ocr_door_was_open = False
    station_tracker = station_distance.StationDistanceTracker()
    _active_station_tracker = station_tracker
    last_active_cab: Optional[int] = None
    last_reversal: Optional[float] = None
    stationary_since: Optional[float] = None

    while True:
        try:
            now = time.time()
            active_path = _resolve_getdata_path()

            if active_path and os.path.exists(active_path):
                mtime = os.path.getmtime(active_path)
                # Una lectura vacía/truncada no consume el mtime: se reintenta en el siguiente
                # sondeo y no cuenta como telemetría (evita ticks corruptos y falsos gameLinked).
                line = (
                    _read_complete_getdata_line(active_path) if mtime > last_mtime else None
                )
                if line:
                    last_mtime = mtime
                    last_game_telemetry_at = now
                    data = parse_telemetry_line(line)
                    door_l = float(data.get("DoorL") or 0.0)
                    door_r = float(data.get("DoorR") or 0.0)

                    doors_open_now = _doors_open(door_l, door_r)
                    if doors_open_now:
                        station_tracker.note_doors_opened()
                    door_just_closed = ocr_door_was_open and not doors_open_now
                    ocr_door_was_open = doors_open_now

                    speed_ms = station_distance.speed_ms_from_telemetry(data)
                    if speed_ms < station_distance.INITIAL_ANCHOR_MAX_SPEED_MS:
                        if stationary_since is None:
                            stationary_since = now
                    else:
                        stationary_since = None

                    lua_station_raw = float(data.get("StationDistance") or -1)
                    station_tracker.integrate(speed_ms, now)
                    if lua_station_raw > 0:
                        station_tracker.sync_lua_distance(
                            lua_station_raw,
                            now=now,
                            speed_ms=speed_ms,
                        )
                    station_tracker.maybe_record_sample(now, speed_ms)

                    # RailDriver (ctypes) en un hilo: no retrasa heartbeats ni el sondeo (F15).
                    await asyncio.to_thread(enrich_cab_telemetry, data, _cab_inference_state)

                    active_cab = _telemetry_int(data, "ActiveCab", default=1)
                    reversal = _telemetry_float_from_keys(data, "Reversal", "Reverser")
                    if station_distance.should_clear_on_turnaround(
                        speed_ms=speed_ms,
                        tracked_dist_m=station_tracker.distance_m(),
                        active_cab=active_cab,
                        reversal=reversal,
                        last_active_cab=last_active_cab,
                        last_reversal=last_reversal,
                    ):
                        station_tracker.clear()
                    last_active_cab = active_cab
                    last_reversal = reversal

                    combined_control = _telemetry_float_from_keys(
                        data, "CombinedControl", "Combined",
                    )
                    if station_distance.should_clear_on_departure_intent(
                        speed_ms=speed_ms,
                        tracked_dist_m=station_tracker.distance_m(),
                        combined_control=combined_control,
                    ):
                        station_tracker.clear()

                    _last_telemetry_data = data

                    if ocr_hud.is_available() and not _ocr_is_capturing:
                        if door_just_closed:
                            asyncio.create_task(
                                execute_ocr_capture("door_anchor", speed_ms=speed_ms, capture_time=now),
                            )
                        elif station_tracker.should_request_initial_anchor(
                            speed_ms,
                            now,
                            doors_open=doors_open_now,
                            stationary_since=stationary_since,
                        ):
                            asyncio.create_task(
                                execute_ocr_capture("initial_anchor", speed_ms=speed_ms, capture_time=now),
                            )
                        elif station_tracker.should_request_near_correction(speed_ms, now):
                            asyncio.create_task(
                                execute_ocr_capture("near_correction", speed_ms=speed_ms, capture_time=now),
                            )
                        elif (
                            not doors_open_now
                            and station_tracker.should_request_mid_leg_correction(speed_ms, now)
                        ):
                            asyncio.create_task(
                                execute_ocr_capture("mid_leg_correction", speed_ms=speed_ms, capture_time=now),
                            )

                    _apply_ocr_metadata(data, _ocr_last_result)
                    _apply_station_distance(data, station_tracker)

                    profile_id = (
                        manager.current_profile.get("id")
                        if manager.current_profile else None
                    )
                    _log_backend_telemetry_tick(data, profile_id)

                    await manager.sync_auto_profile(str(data.get("LocoName") or ""))

                    await manager.broadcast({
                        "type": "TELEMETRY",
                        **data,
                        "timestamp": time.time(),
                        "gameLinked": True,
                    })

                    if get_auto_loop().backend_auto_active:
                        agent_msg, ack_msg = await asyncio.to_thread(
                            get_auto_loop().process_telemetry,
                            dict(data),
                            game_linked=True,
                            profile=manager.current_profile,
                            send_command_path=_resolve_send_command_path(),
                        )
                        if agent_msg:
                            await manager.broadcast(agent_msg)
                        if ack_msg:
                            await manager.broadcast(ack_msg)
                            if not ack_msg.get("ok"):
                                fallback = get_auto_loop().fallback_from_auto()
                                if fallback:
                                    _purge_send_command_file()
                                    await manager.broadcast(fallback)
                    sync_counter += 1
                elif sync_counter % _HEARTBEAT_EVERY_N == 0:
                    game_linked = (now - last_game_telemetry_at) <= _GAME_LINK_STALE_S
                    await manager.broadcast({
                        "type": "HEARTBEAT",
                        "timestamp": now,
                        "gameLinked": game_linked,
                    })
                    sync_counter += 1
                else:
                    sync_counter += 1
            elif sync_counter % _HEARTBEAT_EVERY_N == 0:
                await manager.broadcast({
                    "type": "HEARTBEAT",
                    "timestamp": now,
                    "gameLinked": False,
                })
                sync_counter += 1
            else:
                sync_counter += 1

            await asyncio.sleep(_POLL_INTERVAL_S)
        except Exception as exc:
            print(f"[Nexus] Error en telemetry_reader: {exc}")
            await asyncio.sleep(0.5)


@app.get("/api/station/distance-debug")
async def station_distance_debug():
    """Muestras temporales de distancia a estación (ancla, ticks, corrección)."""
    tracker = get_station_tracker()
    if tracker is None:
        return {"has_anchor": False, "samples": []}
    return tracker.debug_payload()


@app.post("/api/ocr/capture")
async def manual_ocr_capture():
    """Ancla manualmente la distancia OCR (p. ej. paso por waypoint sin parada)."""
    speed_ms = station_distance.speed_ms_from_telemetry(_last_telemetry_data)
    return await execute_ocr_capture(
        "manual_anchor",
        speed_ms=speed_ms,
        capture_time=time.time(),
    )


@app.get("/api/ocr/debug")
async def ocr_debug():
    """Captura la región OCR y devuelve imágenes de depuración + resultado parseado."""
    if not ocr_hud.is_available():
        return {"error": "OCR no disponible (mss/pytesseract no instalados)"}

    try:
        import mss as _mss
        from PIL import Image, ImageOps as _ImgOps
        from core.ocr_hud import get_ocr_region

        region = get_ocr_region()
        with _mss.MSS() as sct:
            shot = sct.grab(region)
            img = Image.frombytes("RGB", shot.size, shot.bgra, "raw", "BGRX")

        debug_path = os.path.join(_BACKEND_DIR, "ocr_debug.png")
        img.save(debug_path)

        gray = img.convert("L")
        auto = _ImgOps.autocontrast(gray, cutoff=2)
        lut = [0] * 140 + [255] * 116
        thresh = auto.point(lut)
        w, h = thresh.size
        scaled = thresh.resize((w * 2, h * 2), Image.Resampling.LANCZOS).convert("L")
        proc_path = os.path.join(_BACKEND_DIR, "ocr_debug_processed.png")
        scaled.save(proc_path)

        result = ocr_hud.capture_next_stop()
        return {
            "ok": True,
            "saved_to": debug_path,
            "processed_to": proc_path,
            "region": region,
            "parsed": result,
        }
    except Exception as exc:
        return {"error": str(exc)}


@app.post("/api/brake/event")
async def post_brake_event(request: Request):
    """Registra un evento de frenado real capturado por el frontend."""
    try:
        raw_body = await request.body()
        body = json.loads(raw_body.decode("utf-8"))
        body["timestamp"] = body.get("timestamp") or time.time()
        saved = brake_log.append_event(body)
        if saved:
            profile = body.get("profile")
            if isinstance(profile, str) and profile:
                get_auto_loop().invalidate_brake_stats(profile)
        return {"ok": saved, "rejected": not saved}
    except Exception as exc:
        return {"ok": False, "error": str(exc)}


@app.get("/api/profiles/{profile_id}")
async def get_profile(profile_id: str):
    profile = manager.profile_manager.load_enriched(profile_id)
    if profile is None:
        return JSONResponse(status_code=404, content={"error": "not_found"})
    return _sanitize(profile)


@app.get("/api/brake/events")
async def get_brake_events(limit: int = 50, profile: str = ""):
    events = brake_log.get_events(limit=limit, profile=profile or None)
    return {"events": events, "count": len(events)}


@app.get("/api/brake/stats")
async def get_brake_stats(profile: str = ""):
    return brake_log.get_stats(profile=profile or None)


@app.post("/api/debug/session/start")
async def debug_session_start(request: Request):
    try:
        body = await request.json()
    except Exception:
        body = {}
    if not isinstance(body, dict):
        body = {}
    meta = body.get("meta") if isinstance(body.get("meta"), dict) else {}
    if not meta:
        meta = {k: v for k, v in body.items() if k not in ("meta", "session_id")}
    merged_meta = dict(meta if isinstance(meta, dict) else {})
    merged_meta["source"] = merged_meta.get("source") or "v4_session"
    session_id = session_log._store.open_or_attach(merged_meta)
    session_log._store.append(session_id, [{
        "type": "session_start",
        "t": time.time(),
        "wall": datetime.now(timezone.utc).isoformat(),
        "meta": merged_meta,
        "origin": "rest_start",
    }])
    return {"ok": True, "session_id": session_id}


@app.patch("/api/debug/session/{session_id}/meta")
async def debug_session_meta(session_id: str, request: Request):
    try:
        body = await request.json()
    except Exception:
        body = {}
    patch = body if isinstance(body, dict) else {}
    saved = session_log._store.update_meta(session_id, patch)
    return {"ok": saved}


@app.post("/api/debug/session/{session_id}/events")
async def debug_session_events(session_id: str, request: Request):
    try:
        body = await request.json()
        events = body.get("events") if isinstance(body, dict) else []
        if not isinstance(events, list):
            events = []
        saved = session_log._store.append(session_id, events)
        return {"ok": saved}
    except Exception as exc:
        return {"ok": False, "error": str(exc)}


@app.post("/api/debug/session/{session_id}/end")
async def debug_session_end(session_id: str, request: Request):
    try:
        body = await request.json()
        summary = body.get("summary") if isinstance(body, dict) else None
        saved = session_log._store.end(session_id, summary if isinstance(summary, dict) else None)
        return {"ok": saved}
    except Exception as exc:
        return {"ok": False, "error": str(exc)}


@app.get("/api/debug/sessions")
async def debug_sessions_list():
    return {"sessions": session_log._store.list_sessions()}


@app.get("/api/debug/sessions/{session_id}")
async def debug_session_get(session_id: str):
    data = session_log._store.get(session_id)
    if data is None:
        return {"error": "not_found"}
    return data


@app.websocket("/ws/telemetry")
async def websocket_endpoint(websocket: WebSocket):
    if not _origin_allowed(websocket.headers.get("origin")):
        logging.warning("WS rechazado: origin %s", websocket.headers.get("origin"))
        await websocket.close(code=1008)
        return
    await manager.connect(websocket)
    try:
        while True:
            try:
                cmd = await websocket.receive_json()
                ack = await manager.handle_command(cmd)
                if ack:
                    # La UI necesita saber a qué petición responde (fallback AUTO solo en COMMAND).
                    if isinstance(cmd, dict):
                        ack.setdefault("requestType", cmd.get("type"))
                    await websocket.send_json(_sanitize(ack))
            except WebSocketDisconnect:
                break
            except Exception:
                continue
    finally:
        manager.disconnect(websocket)


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(
        "main:app",
        host=_BIND_HOST,
        port=8000,
        reload=True,
        reload_dirs=["."],
        loop="asyncio",
        ws_ping_interval=20,
        ws_ping_timeout=20,
        timeout_keep_alive=30,
    )
