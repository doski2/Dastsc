import sys
import os
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

import time
import unittest
from unittest.mock import patch

from core.auto_loop import BackendAutoLoop, BRAKE_STATS_TTL_S


class TestBackendAutoLoop(unittest.TestCase):
    def setUp(self):
        self.loop = BackendAutoLoop()

    def test_set_policy_validates(self):
        with patch("core.auto_loop.get_agent_sidecar") as mock_sidecar:
            mock_sidecar.return_value.available = True
            self.assertTrue(self.loop.set_policy("AUTO"))
            self.assertTrue(self.loop.backend_auto_active)
            self.assertTrue(self.loop.set_policy("SUGGEST"))
            self.assertFalse(self.loop.backend_auto_active)
            self.assertFalse(self.loop.set_policy("INVALID"))

    def test_backend_auto_active_requires_sidecar(self):
        self.loop.set_policy("AUTO")
        with patch("core.auto_loop.get_agent_sidecar") as mock_sidecar:
            mock_sidecar.return_value.available = False
            self.assertFalse(self.loop.backend_auto_active)
            mock_sidecar.return_value.available = True
            self.assertTrue(self.loop.backend_auto_active)

    def test_fallback_from_auto(self):
        self.loop.set_policy("AUTO")
        with patch("core.auto_loop.get_agent_sidecar") as mock_sidecar:
            mock_sidecar.return_value.available = True
            fallback = self.loop.fallback_from_auto(reason="test")
            self.assertIsNotNone(fallback)
            assert fallback is not None
            self.assertEqual(fallback["type"], "POLICY_CHANGED")
            self.assertEqual(fallback["policyMode"], "SUGGEST")
            self.assertFalse(fallback["backendAutoActive"])
            self.assertEqual(self.loop.policy_mode, "SUGGEST")

    def test_fallback_from_auto_noop_when_not_auto(self):
        self.loop.set_policy("SUGGEST")
        self.assertIsNone(self.loop.fallback_from_auto())

    def test_set_gradient_sign_validates(self):
        self.assertTrue(self.loop.set_gradient_sign("+"))
        self.assertFalse(self.loop.set_gradient_sign("x"))

    @patch("core.auto_loop.get_agent_sidecar")
    def test_sidecar_config_key_only_set_on_success(self, mock_get_sidecar):
        """F11: un config fallido no debe marcar la key (se reintenta en el siguiente tick)."""
        request = mock_get_sidecar.return_value.request
        request.return_value = {"ok": False, "error": "boom"}
        self.loop._sync_sidecar_config({"id": "p1"})
        self.assertIsNone(self.loop._sidecar_config_key)
        request.return_value = {"ok": True, "op": "config"}
        self.loop._sync_sidecar_config({"id": "p1"})
        self.assertEqual(self.loop._sidecar_config_key, "p1|auto")
        self.assertEqual(request.call_count, 2)

    @patch("core.auto_loop.get_agent_sidecar")
    def test_should_dispatch_delegates_to_sidecar(self, mock_get_sidecar):
        mock_get_sidecar.return_value.request.return_value = {
            "ok": True,
            "dispatch": True,
            "lastKey": "ThrottleAndBrake:-0.7500",
            "lastAtMs": 1_000_000,
        }
        action = {"command": "ThrottleAndBrake", "value": -0.75}
        self.assertTrue(self.loop.should_dispatch(action, False))
        call = mock_get_sidecar.return_value.request.call_args[0][0]
        self.assertEqual(call["op"], "should_dispatch")
        self.assertEqual(call["stillBraking"], False)
        self.assertEqual(self.loop._last_sent_key, "ThrottleAndBrake:-0.7500")

    @patch("core.auto_loop.get_agent_sidecar")
    def test_should_dispatch_keeps_state_when_sidecar_rejects(self, mock_get_sidecar):
        self.loop._last_sent_key = "prev"
        self.loop._last_sent_at = 1.0
        mock_get_sidecar.return_value.request.return_value = {
            "ok": True,
            "dispatch": False,
        }
        action = {"command": "ThrottleAndBrake", "value": -0.75}
        self.assertFalse(self.loop.should_dispatch(action, True))
        self.assertEqual(self.loop._last_sent_key, "prev")
        self.assertEqual(self.loop._last_sent_at, 1.0)

    @patch("core.auto_loop.get_agent_sidecar")
    def test_should_dispatch_returns_false_when_sidecar_unavailable(self, mock_get_sidecar):
        mock_get_sidecar.return_value.request.return_value = {
            "ok": False,
            "error": "sidecar_unavailable",
        }
        action = {"command": "ThrottleAndBrake", "value": -0.75}
        self.assertFalse(self.loop.should_dispatch(action, False))

    @patch("core.auto_loop.brake_log.get_stats")
    def test_brake_stats_cache_reloads_after_invalidate(self, mock_get_stats):
        mock_get_stats.return_value = {"by_notch": {"B3": {"avg_decel_ms2": 0.5}}}
        first = self.loop._brake_stats_for("acela")
        second = self.loop._brake_stats_for("acela")
        self.assertEqual(first, second)
        self.assertEqual(mock_get_stats.call_count, 1)

        self.loop.invalidate_brake_stats("acela")
        third = self.loop._brake_stats_for("acela")
        self.assertEqual(third, first)
        self.assertEqual(mock_get_stats.call_count, 2)

    @patch("core.auto_loop.brake_log.get_stats")
    def test_brake_stats_cache_ttl(self, mock_get_stats):
        mock_get_stats.return_value = {"by_notch": {}}
        self.loop._brake_stats_for("train_a")
        self.loop._brake_stats_loaded_at = time.time() - BRAKE_STATS_TTL_S - 1
        self.loop._brake_stats_for("train_a")
        self.assertEqual(mock_get_stats.call_count, 2)

    @patch("core.auto_loop.brake_log.get_stats")
    def test_invalidate_ignores_other_profile(self, mock_get_stats):
        mock_get_stats.return_value = {"by_notch": {}}
        self.loop._brake_stats_for("train_a")
        self.loop.invalidate_brake_stats("train_b")
        self.loop._brake_stats_for("train_a")
        self.assertEqual(mock_get_stats.call_count, 1)

    @patch("core.auto_loop.command_bus.dispatch_command")
    @patch("core.auto_loop.session_log.log_auto_command")
    def test_dispatch_action_logs_command(self, mock_log, mock_dispatch):
        mock_dispatch.return_value = {"ok": True, "command": "VirtualBrake", "value": 0.75}
        action = {"command": "VirtualBrake", "value": 0.75, "reason": "plan:apply:B3"}
        result = self.loop.dispatch_action(action, "/tmp/SendCommand.txt", {"id": "acela"})
        self.assertTrue(result.get("ok"))
        mock_log.assert_called_once_with(
            "VirtualBrake",
            0.75,
            reason="plan:apply:B3",
        )

    @patch("core.auto_loop.command_bus.dispatch_command")
    @patch("core.auto_loop.session_log.log_auto_command")
    def test_dispatch_action_skips_log_on_failure(self, mock_log, mock_dispatch):
        mock_dispatch.return_value = {"ok": False, "error": "ipc_failed"}
        action = {"command": "VirtualBrake", "value": 0.75}
        self.loop.dispatch_action(action, None, None)
        mock_log.assert_not_called()

    @patch("core.auto_loop.get_agent_sidecar")
    def test_process_telemetry_includes_snapshot(self, mock_get_sidecar):
        self.loop.set_policy("AUTO")
        mock_get_sidecar.return_value.available = True

        def side_effect(payload):
            if payload.get("op") == "config":
                return {"ok": True, "op": "config"}
            if payload.get("op") == "tick":
                return {
                    "ok": True,
                    "agent": {"headline": "test", "horizon": []},
                    "stillBraking": False,
                    "snapshot": {"speedMs": 12.5, "connected": True},
                }
            return {"ok": False, "error": "unexpected_op"}

        mock_get_sidecar.return_value.request.side_effect = side_effect
        profile = {"id": "acela", "specs": {"notches_throttle_brake": [{"label": "B1", "value": -0.25}]}}
        agent_msg, ack = self.loop.process_telemetry(
            {"Speed": 45},
            game_linked=True,
            profile=profile,
            send_command_path=None,
        )
        self.assertIsNotNone(agent_msg)
        assert agent_msg is not None
        self.assertEqual(agent_msg["snapshot"]["speedMs"], 12.5)
        self.assertIsNone(ack)


    @patch("core.auto_loop.get_agent_sidecar")
    def test_process_telemetry_skips_dispatch_on_safety(self, mock_get_sidecar):
        self.loop.set_policy("AUTO")
        mock_get_sidecar.return_value.available = True

        def side_effect(payload):
            if payload.get("op") == "config":
                return {"ok": True, "op": "config"}
            if payload.get("op") == "tick":
                return {
                    "ok": True,
                    "agent": {
                        "headline": "AWS",
                        "horizon": [{"kind": "SAFETY", "label": "AWS"}],
                        "suggestedAction": {
                            "command": "ThrottleAndBrake",
                            "value": 0.0,
                            "reason": "safety:release",
                        },
                    },
                    "stillBraking": True,
                    "snapshot": {"speedMs": 25, "connected": True},
                }
            if payload.get("op") == "should_dispatch":
                self.fail("should_dispatch must not run when SAFETY is active")
            return {"ok": False, "error": "unexpected_op"}

        mock_get_sidecar.return_value.request.side_effect = side_effect
        profile = {"id": "acela", "specs": {"notches_throttle_brake": [{"label": "B1", "value": -0.25}]}}
        agent_msg, ack = self.loop.process_telemetry(
            {"Speed": 45},
            game_linked=True,
            profile=profile,
            send_command_path="/tmp/SendCommand.txt",
        )
        self.assertIsNotNone(agent_msg)
        self.assertIsNone(ack)

    @patch("core.auto_loop.get_agent_sidecar")
    def test_process_telemetry_skips_dispatch_when_blocked(self, mock_get_sidecar):
        self.loop.set_policy("AUTO")
        mock_get_sidecar.return_value.available = True

        def side_effect(payload):
            if payload.get("op") == "config":
                return {"ok": True, "op": "config"}
            if payload.get("op") == "tick":
                return {
                    "ok": True,
                    "agent": {
                        "headline": "Esperando TSC",
                        "horizon": [],
                        "blockedReason": "AUTO en pausa — sin telemetría TSC",
                        "suggestedAction": {
                            "command": "VirtualBrake",
                            "value": 0.75,
                        },
                    },
                    "stillBraking": False,
                }
            if payload.get("op") == "should_dispatch":
                self.fail("should_dispatch must not run when agent is blocked")
            return {"ok": False, "error": "unexpected_op"}

        mock_get_sidecar.return_value.request.side_effect = side_effect
        profile = {"id": "acela", "specs": {"notches_throttle_brake": [{"label": "B1", "value": -0.25}]}}
        agent_msg, ack = self.loop.process_telemetry(
            {"Speed": 0},
            game_linked=False,
            profile=profile,
            send_command_path="/tmp/SendCommand.txt",
        )
        self.assertIsNotNone(agent_msg)
        assert agent_msg is not None
        self.assertEqual(
            agent_msg["agent"]["blockedReason"],
            "AUTO en pausa — sin telemetría TSC",
        )
        self.assertIsNone(ack)

    @patch("core.auto_loop.command_bus.dispatch_command")
    @patch("core.auto_loop.get_agent_sidecar")
    def test_process_telemetry_dispatches_when_no_safety(
        self, mock_get_sidecar, mock_dispatch,
    ):
        self.loop.set_policy("AUTO")
        mock_get_sidecar.return_value.available = True
        mock_dispatch.return_value = {"ok": True, "command": "VirtualBrake", "value": 0.75}

        def side_effect(payload):
            if payload.get("op") == "config":
                return {"ok": True, "op": "config"}
            if payload.get("op") == "tick":
                return {
                    "ok": True,
                    "agent": {
                        "headline": "Frenar",
                        "horizon": [{"kind": "STATION", "label": "Stop"}],
                        "suggestedAction": {
                            "command": "VirtualBrake",
                            "value": 0.75,
                            "reason": "plan:apply:B3",
                        },
                    },
                    "stillBraking": False,
                }
            if payload.get("op") == "should_dispatch":
                return {
                    "ok": True,
                    "dispatch": True,
                    "lastKey": "VirtualBrake:0.7500",
                    "lastAtMs": 1_000_000,
                }
            return {"ok": False, "error": "unexpected_op"}

        mock_get_sidecar.return_value.request.side_effect = side_effect
        profile = {
            "id": "acela",
            "specs": {"notches_throttle_brake": [{"label": "B1", "value": -0.25}]},
            "mappings": {"brake": "VirtualBrake"},
        }
        agent_msg, ack = self.loop.process_telemetry(
            {"Speed": 45},
            game_linked=True,
            profile=profile,
            send_command_path="/tmp/SendCommand.txt",
        )
        self.assertIsNotNone(agent_msg)
        self.assertIsNotNone(ack)
        assert ack is not None
        self.assertTrue(ack.get("ok"))
        mock_dispatch.assert_called_once()



class TestBackendAutoLoopGuard(unittest.TestCase):
    def setUp(self):
        self.loop = BackendAutoLoop()

    @patch("core.auto_loop.command_bus.dispatch_command")
    @patch("core.auto_loop.session_log.log_auto_command")
    def test_cancelled_dispatch_returns_no_ack(self, mock_log, mock_dispatch):
        """F7: si AUTO se apagó mientras se decidía, no hay ACK (ni fallback) ni log."""
        mock_dispatch.return_value = {"ok": False, "error": "cancelled", "command": "VirtualBrake"}
        ack = self.loop.dispatch_action({"command": "VirtualBrake", "value": 0.5}, "/tmp/x", None)
        self.assertIsNone(ack)
        mock_log.assert_not_called()
        guard = mock_dispatch.call_args.kwargs["still_allowed"]
        with patch("core.auto_loop.get_agent_sidecar") as mock_sidecar:
            mock_sidecar.return_value.available = True
            self.assertFalse(guard())  # policy SUGGEST
            self.loop.policy_mode = "AUTO"
            self.assertTrue(guard())

    def test_reset_dedup(self):
        self.loop._last_sent_key = "k"
        self.loop._last_sent_at = 5.0
        self.loop.reset_dedup()
        self.assertIsNone(self.loop._last_sent_key)
        self.assertEqual(self.loop._last_sent_at, 0.0)

if __name__ == "__main__":
    unittest.main()
