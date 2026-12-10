"""
auto_loop.py — Bucle AUTO en backend (Fase 2): tickAgent sidecar + command_bus.
"""
from __future__ import annotations

import logging
import time
from typing import Any, Dict, Optional, Tuple

import core.brake_log as brake_log
import core.command_bus as command_bus
import core.session_log as session_log
from core.agent_sidecar import get_agent_sidecar

logger = logging.getLogger(__name__)

BRAKE_STATS_TTL_S = 60.0
_VALID_POLICY = frozenset({"SUGGEST", "ARM", "AUTO"})
_VALID_GRADIENT_SIGN = frozenset({"auto", "+", "-"})


class BackendAutoLoop:
    def __init__(self) -> None:
        self.policy_mode: str = "SUGGEST"
        self.gradient_sign: str = "auto"
        self._last_sent_key: Optional[str] = None
        self._last_sent_at: float = 0.0
        self._sidecar_config_key: Optional[str] = None
        self._brake_stats_profile: Optional[str] = None
        self._brake_stats_cache: Dict[str, Any] = {}
        self._brake_stats_loaded_at: float = 0.0

    @property
    def backend_auto_active(self) -> bool:
        return self.policy_mode == "AUTO" and get_agent_sidecar().available

    def set_policy(self, mode: str) -> bool:
        if mode not in _VALID_POLICY:
            return False
        if mode != self.policy_mode:
            self.reset_dedup()
            if mode == "SUGGEST":
                get_agent_sidecar().request({"op": "reset"})
        self.policy_mode = mode
        return True

    def reset_dedup(self) -> None:
        """Olvida el último mando enviado (cambio de política o cliente WS nuevo)."""
        self._last_sent_key = None
        self._last_sent_at = 0.0

    def fallback_from_auto(self, *, reason: str = "auto_command_failed") -> Optional[Dict[str, Any]]:
        """AUTO → SUGGEST tras ACK fallido (FLUJO_DIRECTO_V4)."""
        if self.policy_mode != "AUTO":
            return None
        self.set_policy("SUGGEST")
        logger.warning("[BackendAuto] fallback to SUGGEST (%s)", reason)
        return {
            "type": "POLICY_CHANGED",
            "policyMode": self.policy_mode,
            "backendAutoActive": self.backend_auto_active,
            "fallbackReason": reason,
        }

    def set_gradient_sign(self, sign: str) -> bool:
        if sign not in _VALID_GRADIENT_SIGN:
            return False
        self.gradient_sign = sign
        self._sidecar_config_key = None
        return True

    def invalidate_brake_stats(self, profile_id: Optional[str] = None) -> None:
        """Fuerza recarga en el próximo tick (p. ej. tras POST /api/brake/event)."""
        if profile_id and profile_id != self._brake_stats_profile:
            return
        self._brake_stats_loaded_at = 0.0

    def _brake_stats_for(self, profile_id: Optional[str]) -> Dict[str, Any]:
        if not profile_id:
            return {}
        now = time.time()
        cache_valid = (
            profile_id == self._brake_stats_profile
            and self._brake_stats_loaded_at > 0
            and now - self._brake_stats_loaded_at < BRAKE_STATS_TTL_S
        )
        if cache_valid:
            return self._brake_stats_cache
        self._brake_stats_profile = profile_id
        self._brake_stats_cache = brake_log.get_stats(profile=profile_id)
        self._brake_stats_loaded_at = now
        return self._brake_stats_cache

    def _sync_sidecar_config(self, profile: Optional[Dict[str, Any]]) -> None:
        profile_id = str(profile.get("id") or "") if profile else ""
        config_key = f"{profile_id}|{self.gradient_sign}"
        if config_key == self._sidecar_config_key:
            return
        response = get_agent_sidecar().request({
            "op": "config",
            "profile": profile,
            "gradientSign": self.gradient_sign,
        })
        if response.get("ok"):
            self._sidecar_config_key = config_key
        else:
            # Sin marcar la key: se reintenta en el próximo tick.
            logger.debug("[BackendAuto] sidecar config failed: %s", response.get("error"))

    def run_tick(
        self,
        telemetry: Dict[str, Any],
        *,
        game_linked: bool,
        profile: Optional[Dict[str, Any]],
    ) -> Optional[Dict[str, Any]]:
        if self.policy_mode != "AUTO":
            return None
        if not profile or not profile.get("specs"):
            return None

        self._sync_sidecar_config(profile)
        profile_id = str(profile.get("id") or "")
        response = get_agent_sidecar().request({
            "op": "tick",
            "telemetry": telemetry,
            "policyMode": "AUTO",
            "gameLinked": game_linked,
            "profile": profile,
            "brakeStats": self._brake_stats_for(profile_id),
        })
        if not response.get("ok"):
            logger.debug("[BackendAuto] tick failed: %s", response.get("error"))
            return None
        return response

    def should_dispatch(
        self,
        action: Optional[Dict[str, Any]],
        still_braking: bool,
    ) -> bool:
        if not action:
            return False
        command = str(action.get("command") or "").strip()
        if not command:
            return False
        try:
            value = float(action.get("value", 0))
        except (TypeError, ValueError):
            return False

        response = get_agent_sidecar().request({
            "op": "should_dispatch",
            "action": {
                "command": command,
                "value": value,
                "reason": action.get("reason"),
            },
            "stillBraking": still_braking,
            "lastKey": self._last_sent_key,
            "lastAtMs": int(self._last_sent_at * 1000) if self._last_sent_at else 0,
            "nowMs": int(time.time() * 1000),
        })
        if not response.get("ok"):
            logger.debug(
                "[BackendAuto] should_dispatch failed: %s",
                response.get("error"),
            )
            return False
        if response.get("dispatch"):
            self._last_sent_key = response.get("lastKey")
            last_at_ms = response.get("lastAtMs")
            if isinstance(last_at_ms, (int, float)):
                self._last_sent_at = last_at_ms / 1000.0
        return bool(response.get("dispatch"))

    def dispatch_action(
        self,
        action: Dict[str, Any],
        send_command_path: Optional[str],
        profile: Optional[Dict[str, Any]],
    ) -> Optional[Dict[str, Any]]:
        """ACK del mando; None si AUTO se desactivó mientras se decidía (no es un fallo)."""
        command = str(action.get("command") or "").strip()
        try:
            value = float(action.get("value", 0))
        except (TypeError, ValueError):
            return {"type": "AUTO_COMMAND_ACK", "ok": False, "error": "invalid_value"}
        result = command_bus.dispatch_command(
            send_command_path,
            command,
            value,
            profile,
            still_allowed=lambda: self.backend_auto_active,
        )
        if result.get("error") == "cancelled":
            logger.info("[BackendAuto] %s descartado: AUTO ya no está activo", command)
            return None
        payload = {"type": "AUTO_COMMAND_ACK", **result}
        if result.get("ok"):
            logger.info(
                "[BackendAuto] %s=%s (%s)",
                command,
                result.get("value"),
                action.get("reason"),
            )
            try:
                dispatched = float(result.get("value", value))
            except (TypeError, ValueError):
                dispatched = value
            reason = action.get("reason")
            session_log.log_auto_command(
                command,
                dispatched,
                reason=str(reason) if reason else None,
            )
        return payload

    def process_telemetry(
        self,
        telemetry: Dict[str, Any],
        *,
        game_linked: bool,
        profile: Optional[Dict[str, Any]],
        send_command_path: Optional[str],
    ) -> Tuple[Optional[Dict[str, Any]], Optional[Dict[str, Any]]]:
        """
        Returns (agent_tick_broadcast, command_ack_broadcast).
        """
        tick_result = self.run_tick(
            telemetry,
            game_linked=game_linked,
            profile=profile,
        )
        if not tick_result:
            return None, None

        agent = tick_result.get("agent")
        if not isinstance(agent, dict):
            return None, None

        agent_msg: Dict[str, Any] = {
            "type": "AGENT_TICK",
            "agent": agent,
            "backendAutoActive": self.backend_auto_active,
            "policyMode": self.policy_mode,
        }
        snapshot = tick_result.get("snapshot")
        if isinstance(snapshot, dict):
            agent_msg["snapshot"] = snapshot

        if agent.get("blockedReason"):
            return agent_msg, None
        if any(
            isinstance(e, dict) and e.get("kind") == "SAFETY"
            for e in (agent.get("horizon") or [])
        ):
            return agent_msg, None

        raw_action = agent.get("suggestedAction")
        if not isinstance(raw_action, dict):
            return agent_msg, None
        action: Dict[str, Any] = raw_action
        still_braking = bool(tick_result.get("stillBraking"))
        if not self.should_dispatch(action, still_braking):
            return agent_msg, None

        ack = self.dispatch_action(action, send_command_path, profile)
        return agent_msg, ack


_auto_loop: Optional[BackendAutoLoop] = None


def get_auto_loop() -> BackendAutoLoop:
    global _auto_loop
    if _auto_loop is None:
        _auto_loop = BackendAutoLoop()
    return _auto_loop
