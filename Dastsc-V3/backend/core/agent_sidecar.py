"""
agent_sidecar.py — Proceso Node (nexus-agent) para tickAgent + TelemetryHub en backend AUTO.
"""
from __future__ import annotations

import json
import logging
import os
import shutil
import subprocess
import threading
from typing import Any, Dict, Optional

logger = logging.getLogger(__name__)

# Tope por línea NDJSON (F22): un tick normal ocupa unos KB. Igual que en backend-sidecar.ts.
MAX_LINE_BYTES = 1024 * 1024

_REPO_ROOT = os.path.normpath(
    os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", ".."),
)
_SIDECAR_SCRIPT = os.path.join(_REPO_ROOT, "nexus-agent", "scripts", "backend-sidecar.ts")


class AgentSidecar:
    """NDJSON stdin/stdout bridge to nexus-agent backend-sidecar.ts."""

    def __init__(self) -> None:
        self._proc: Optional[subprocess.Popen] = None
        self._lock = threading.Lock()

    @property
    def available(self) -> bool:
        return self._proc is not None and self._proc.poll() is None

    def start(self) -> bool:
        with self._lock:
            return self._start_locked()

    def _start_locked(self) -> bool:
        """Arranca Node; llamar con ``_lock`` tomado (evita dos procesos en carrera)."""
        if self.available:
            return True
        npx = shutil.which("npx")
        if not npx:
            logger.warning("[AgentSidecar] npx not found — backend AUTO disabled")
            return False
        if not os.path.isfile(_SIDECAR_SCRIPT):
            logger.warning("[AgentSidecar] sidecar script missing: %s", _SIDECAR_SCRIPT)
            return False
        try:
            self._proc = subprocess.Popen(
                [npx, "tsx", _SIDECAR_SCRIPT],
                cwd=_REPO_ROOT,
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
                encoding="utf-8",
                bufsize=1,
            )
            logger.info("[AgentSidecar] started pid=%s", self._proc.pid)
            # Drenar stderr en un hilo: si el pipe se llena, Node se bloquea al escribir
            # y readline() de stdout queda colgado dentro del lock.
            threading.Thread(
                target=self._drain_stderr,
                args=(self._proc,),
                name="agent-sidecar-stderr",
                daemon=True,
            ).start()
            return True
        except OSError as exc:
            logger.warning("[AgentSidecar] failed to start: %s", exc)
            self._proc = None
            return False

    @staticmethod
    def _drain_stderr(proc: subprocess.Popen) -> None:
        stream = proc.stderr
        if stream is None:
            return
        try:
            for line in stream:
                line = line.rstrip()
                if line:
                    logger.debug("[AgentSidecar][stderr] %s", line[:500])
        except (OSError, ValueError):
            pass

    def stop(self) -> None:
        proc = self._proc
        self._proc = None
        if proc is None:
            return
        try:
            proc.terminate()
            proc.wait(timeout=3)
        except Exception:
            try:
                proc.kill()
            except Exception:
                pass

    def request(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        with self._lock:
            if not self._start_locked():
                return {"ok": False, "error": "sidecar_unavailable"}
            proc = self._proc
            assert proc is not None
            assert proc.stdin is not None
            assert proc.stdout is not None
            try:
                line = json.dumps(payload, ensure_ascii=False) + "\n"
                if len(line.encode("utf-8")) > MAX_LINE_BYTES:
                    logger.warning("[AgentSidecar] payload demasiado grande (%s)", payload.get("op"))
                    return {"ok": False, "error": "line_too_long"}
                proc.stdin.write(line)
                proc.stdin.flush()
                response_line = proc.stdout.readline()
                if not response_line:
                    logger.warning(
                        "[AgentSidecar] empty response (exit=%s)", proc.poll(),
                    )
                    self.stop()
                    return {"ok": False, "error": "sidecar_closed"}
                return json.loads(response_line)
            except (json.JSONDecodeError, OSError) as exc:
                logger.warning("[AgentSidecar] request failed: %s", exc)
                self.stop()
                return {"ok": False, "error": str(exc)}


_sidecar: Optional[AgentSidecar] = None


def get_agent_sidecar() -> AgentSidecar:
    global _sidecar
    if _sidecar is None:
        _sidecar = AgentSidecar()
    return _sidecar
