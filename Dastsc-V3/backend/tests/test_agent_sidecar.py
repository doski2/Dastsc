"""
Integración Python ↔ nexus-agent/scripts/backend-sidecar.ts real (proceso Node vía npx tsx).

Se salta si no hay npx. Además prueba el tope de línea NDJSON (F22) en los dos extremos.
"""
import os
import shutil
import sys
import unittest
from unittest.mock import MagicMock, patch

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from core import agent_sidecar  # noqa: E402
from core.agent_sidecar import AgentSidecar  # noqa: E402

_TELEMETRY = {
    "type": "TELEMETRY",
    "CurrentSpeed": 25.0,
    "CurrentSpeedLimit": 100.0,
    "NextLimitType": 1,
    "NextLimitSpeed": 60.0,
    "NextLimitDist": 1500.0,
    "SpeedoType": 2,
    "Gradient": 0.0,
    "LocoName": "Test.:.Loco",
}


@unittest.skipUnless(shutil.which("npx"), "npx no disponible")
class TestSidecarIntegration(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.sidecar = AgentSidecar()
        if not cls.sidecar.start():
            raise unittest.SkipTest("no se pudo arrancar el sidecar")

    @classmethod
    def tearDownClass(cls):
        cls.sidecar.stop()

    def test_reset_config_tick_should_dispatch(self):
        self.assertEqual(self.sidecar.request({"op": "reset"}), {"ok": True, "op": "reset"})
        cfg = self.sidecar.request({"op": "config", "profile": None, "gradientSign": "auto"})
        self.assertTrue(cfg.get("ok"), cfg)

        tick = self.sidecar.request({
            "op": "tick",
            "telemetry": _TELEMETRY,
            "policyMode": "AUTO",
            "gameLinked": True,
            "profile": None,
            "brakeStats": {},
        })
        self.assertTrue(tick.get("ok"), tick)
        self.assertIsInstance(tick.get("agent"), dict)
        self.assertIn("headline", tick["agent"])

        decision = self.sidecar.request({
            "op": "should_dispatch",
            "action": {"command": "VirtualBrake", "value": 0.5, "reason": "test"},
            "stillBraking": False,
            "lastKey": None,
            "lastAtMs": 0,
            "nowMs": 1_000_000,
        })
        self.assertTrue(decision.get("ok"), decision)
        self.assertIn("dispatch", decision)

    def test_unknown_op(self):
        self.assertEqual(self.sidecar.request({"op": "nope"}), {"ok": False, "error": "unknown_op"})

    def test_oversized_line_rejected_by_node_and_stays_in_sync(self):
        big = {"op": "tick", "pad": "a" * (agent_sidecar.MAX_LINE_BYTES + 10)}
        # Se sube el tope de Python para que la línea llegue a Node y la rechace él.
        with patch.object(agent_sidecar, "MAX_LINE_BYTES", agent_sidecar.MAX_LINE_BYTES * 4):
            self.assertEqual(self.sidecar.request(big), {"ok": False, "error": "line_too_long"})
        self.assertTrue(self.sidecar.available)
        self.assertEqual(self.sidecar.request({"op": "reset"}), {"ok": True, "op": "reset"})


class TestSidecarLineCap(unittest.TestCase):
    def test_python_does_not_send_oversized_line(self):
        sidecar = AgentSidecar()
        proc = MagicMock()
        proc.poll.return_value = None
        sidecar._proc = proc
        big = {"op": "tick", "pad": "a" * (agent_sidecar.MAX_LINE_BYTES + 10)}
        self.assertEqual(sidecar.request(big), {"ok": False, "error": "line_too_long"})
        proc.stdin.write.assert_not_called()
