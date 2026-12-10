import sys
import os
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

import asyncio
import json
import math
import shutil
import tempfile
import unittest
from contextlib import ExitStack, contextmanager
from unittest.mock import AsyncMock, MagicMock, patch

from fastapi.testclient import TestClient

import main
from main import (
    TelemetryManager,
    _apply_ocr_metadata,
    _apply_station_distance,
    _doors_open,
    _resolve_getdata_path,
    _resolve_profiles_dir,
    _sanitize,
)
from core.station_distance import StationDistanceTracker


class TestMainHelpers(unittest.TestCase):
    def test_sanitize_finite_float(self):
        self.assertEqual(_sanitize(3.14), 3.14)

    def test_sanitize_non_finite(self):
        self.assertEqual(_sanitize(float("inf")), 0.0)
        self.assertEqual(_sanitize(float("-inf")), 0.0)
        self.assertEqual(_sanitize(float("nan")), 0.0)

    def test_sanitize_nested(self):
        payload = {"speed": float("inf"), "nested": [{"x": float("nan")}]}
        out = _sanitize(payload)
        self.assertEqual(out["speed"], 0.0)
        self.assertEqual(out["nested"][0]["x"], 0.0)
        self.assertTrue(math.isfinite(out["speed"]))

    def test_resolve_profiles_dir_first_match(self):
        base = tempfile.mkdtemp()
        try:
            profiles = os.path.join(base, "profiles")
            os.makedirs(profiles)
            missing = os.path.join(base, "missing")
            resolved = _resolve_profiles_dir([missing, profiles, "/nonexistent"])
            self.assertEqual(resolved, profiles)
        finally:
            shutil.rmtree(base)

    def test_resolve_profiles_dir_fallback(self):
        resolved = _resolve_profiles_dir(["/nonexistent/path/xyz"])
        self.assertEqual(resolved, main._DEFAULT_PROFILES_DIR)

    def test_resolve_getdata_path(self):
        base = tempfile.mkdtemp()
        try:
            plugin = os.path.join(base, "plugin.txt")
            alt = os.path.join(base, "alt.txt")
            with open(plugin, "w", encoding="utf-8") as f:
                f.write("test")
            self.assertEqual(_resolve_getdata_path(plugin, alt), plugin)
            os.remove(plugin)
            with open(alt, "w", encoding="utf-8") as f:
                f.write("test")
            self.assertEqual(_resolve_getdata_path(plugin, alt), alt)
            os.remove(alt)
            self.assertIsNone(_resolve_getdata_path(plugin, alt))
        finally:
            shutil.rmtree(base)

    def test_doors_open(self):
        self.assertFalse(_doors_open(0.0, 0.0))
        self.assertTrue(_doors_open(0.6, 0.0))
        self.assertTrue(_doors_open(0.0, 0.6))

    def test_apply_ocr_metadata_and_station_distance(self):
        data: dict = {}
        _apply_ocr_metadata(data, {
            "distance_m": 1234.56,
            "station_name": "Birmingham",
            "eta": "12:34",
            "scheduled_time": "12:30",
        })
        self.assertNotIn("StationDistance", data)
        self.assertEqual(data["StationNameOCR"], "Birmingham")
        self.assertEqual(data["StationETA"], "12:34")
        self.assertEqual(data["StationScheduled"], "12:30")

        tracker = StationDistanceTracker()
        tracker.integrate(0.0, 0.0)
        tracker.anchor_from_ocr(1234.56, event="door_anchor", now=0.0)
        _apply_station_distance(data, tracker)
        self.assertEqual(data["StationDistance"], 1234.6)
        self.assertEqual(data["StationAnchorM"], 1234.6)
        now = 0.0
        for _ in range(100):
            now += 0.05
            tracker.integrate(20.0, now)
        data.pop("StationDistance", None)
        _apply_station_distance(data, tracker)
        self.assertLess(data["StationDistance"], 1234.6)
        self.assertGreater(data["StationTraveledM"], 0)


class TestTelemetryManager(unittest.TestCase):
    def setUp(self):
        self.test_dir = tempfile.mkdtemp()
        with open(os.path.join(self.test_dir, "test.json"), "w", encoding="utf-8") as f:
            json.dump({"name": "Test Loco"}, f)
        self.manager = TelemetryManager(profiles_dir=self.test_dir)

    def tearDown(self):
        shutil.rmtree(self.test_dir)

    def test_init_payload(self):
        payload = self.manager._build_init_payload()
        self.assertEqual(payload["type"], "INIT")

    def test_init_type_survives_previous_broadcasts(self):
        """El INIT no hereda el "type" del último mensaje difundido (TELEMETRY/HEARTBEAT)."""
        self.manager.last_payload = {"type": "TELEMETRY", "CurrentSpeed": 12.0,
                                     "active_profile_id": "viejo"}
        payload = self.manager._build_init_payload()
        self.assertEqual(payload["type"], "INIT")
        self.assertIsNone(payload["active_profile_id"])
        self.assertEqual(payload["CurrentSpeed"], 12.0)
        self.assertEqual(len(payload["available_profiles"]), 1)
        self.assertIsNone(payload["active_profile_id"])

    async def _test_select_profile(self):
        await self.manager.handle_command({"type": "SELECT_PROFILE", "profile_id": "test"})
        profile = self.manager.current_profile
        self.assertIsNotNone(profile)
        assert profile is not None
        self.assertEqual(profile["id"], "test")
        payload = self.manager._build_init_payload()
        self.assertEqual(payload["active_profile_id"], "test")

    def test_handle_select_profile(self):
        import asyncio
        asyncio.run(self._test_select_profile())

    def test_select_auto_keeps_current_profile(self):
        """F1: pasar a AUTO sin telemetría no difunde null como perfil activo."""
        import asyncio

        async def run():
            await self.manager.handle_command({"type": "SELECT_PROFILE", "profile_id": "test"})
            ack = await self.manager.handle_command({"type": "SELECT_PROFILE", "profile_id": "AUTO"})
            self.assertTrue(ack.get("ok"))
            self.assertIsNotNone(self.manager.current_profile)

        asyncio.run(run())

    def test_select_profile_is_enriched(self):
        """F1: SELECT_PROFILE usa el pipeline enriquecido (runtime.profile_completeness)."""
        import asyncio
        asyncio.run(self.manager.handle_command({"type": "SELECT_PROFILE", "profile_id": "test"}))
        profile = self.manager.current_profile
        assert profile is not None
        self.assertIn("profile_completeness", profile.get("runtime", {}))

    def test_handle_invalid_profile(self):
        import asyncio
        asyncio.run(self.manager.handle_command({"type": "SELECT_PROFILE", "profile_id": "missing"}))
        self.assertIsNone(self.manager.current_profile)

    def test_handle_set_policy(self):
        import asyncio

        async def run():
            ack = await self.manager.handle_command({"type": "SET_POLICY", "mode": "SUGGEST"})
            self.assertTrue(ack.get("ok"))
            self.assertEqual(ack.get("policyMode"), "SUGGEST")
            self.assertFalse(ack.get("backendAutoActive"))

        asyncio.run(run())

    def test_handle_set_gradient_sign(self):
        import asyncio

        async def run():
            ack = await self.manager.handle_command({"type": "SET_GRADIENT_SIGN", "sign": "+"})
            self.assertTrue(ack.get("ok"))
            self.assertEqual(ack.get("gradientSign"), "+")

        asyncio.run(run())


async def _noop_telemetry_reader():
    return None


@contextmanager
def _isolated_client():
    """TestClient sin efectos externos del lifespan.

    No parchear ``asyncio.create_task`` (es global y bloquea el portal de anyio):
    se aíslan el lector de GetData, el sidecar Node y la purga del SendCommand real.
    """
    sidecar = MagicMock()
    sidecar.start.return_value = False
    sidecar.available = False
    with ExitStack() as stack:
        stack.enter_context(patch("main.telemetry_reader", _noop_telemetry_reader))
        stack.enter_context(patch("main.get_agent_sidecar", return_value=sidecar))
        stack.enter_context(patch("main._purge_send_command_file", return_value=False))
        yield stack.enter_context(TestClient(main.app))


class TestBrakeApi(unittest.TestCase):
    def setUp(self):
        self.test_dir = tempfile.mkdtemp()
        self.original_log = main.brake_log._LOG_FILE
        self.original_data_dir = main.brake_log._DATA_DIR
        main.brake_log._LOG_FILE = os.path.join(self.test_dir, "brake_events.json")
        main.brake_log._DATA_DIR = self.test_dir

    def tearDown(self):
        main.brake_log._LOG_FILE = self.original_log
        main.brake_log._DATA_DIR = self.original_data_dir
        shutil.rmtree(self.test_dir)

    def test_brake_event_endpoint(self):
        with _isolated_client() as client:
            res = client.post("/api/brake/event", json={
                "profile": "class323",
                "notch": "B2",
                "avg_decel_ms2": 0.6,
                "duration_s": 20.0,
            })
        self.assertEqual(res.status_code, 200)
        body = res.json()
        self.assertTrue(body["ok"])
        self.assertFalse(body["rejected"])

    def test_brake_rejects_invalid(self):
        with _isolated_client() as client:
            res = client.post("/api/brake/event", json={
                "profile": "class323",
                "notch": "?",
                "avg_decel_ms2": 0.6,
                "duration_s": 20.0,
            })
        self.assertEqual(res.status_code, 200)
        body = res.json()
        self.assertFalse(body["ok"])
        self.assertTrue(body["rejected"])


class TestProfileApi(unittest.TestCase):
    def test_get_profile_not_found_is_404(self):
        """F2: un id inexistente devuelve 404 (antes 200 con {error}, que la UI tomaba por perfil)."""
        with _isolated_client() as client:
            res = client.get("/api/profiles/__no_existe__")
        self.assertEqual(res.status_code, 404)

    def test_get_profile_is_enriched(self):
        """F2: el endpoint REST devuelve el perfil resuelto con runtime."""
        pm = main.manager.profile_manager
        if not pm.profiles:
            self.skipTest("sin perfiles en disco")
        profile_id = pm.profiles[0]["id"]
        with _isolated_client() as client:
            res = client.get(f"/api/profiles/{profile_id}")
        self.assertEqual(res.status_code, 200)
        body = res.json()
        self.assertEqual(str(body["id"]).lower(), str(profile_id).lower())
        self.assertIn("profile_completeness", body.get("runtime", {}))


class TestOcrCaptureApi(unittest.TestCase):
    @patch("main.ocr_hud.is_available", return_value=True)
    @patch("main.ocr_hud.capture_next_stop")
    def test_manual_ocr_capture_endpoint(self, mock_capture, _available):
        tracker = StationDistanceTracker()
        main._active_station_tracker = tracker
        main._last_telemetry_data = {"Speed": 40.0, "SpeedoType": 1}
        mock_capture.return_value = {
            "station_name": "Freight Yard",
            "distance_m": 12500.0,
            "eta": "14:30",
        }
        try:
            with _isolated_client() as client:
                res = client.post("/api/ocr/capture")
            self.assertEqual(res.status_code, 200)
            body = res.json()
            self.assertTrue(body["ok"])
            self.assertTrue(body["anchored"])
            self.assertEqual(body["event"], "manual_anchor")
            self.assertAlmostEqual(tracker.distance_m() or 0, 12500.0, delta=0.1)
        finally:
            main._active_station_tracker = None
            main._last_telemetry_data = {}



class TestGetDataRead(unittest.TestCase):
    """F6/F25: una línea vacía o truncada no se procesa (se reintenta en el siguiente sondeo)."""

    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.path = os.path.join(self.tmp, "GetData.txt")

    def tearDown(self):
        shutil.rmtree(self.tmp)

    def _write(self, text):
        with open(self.path, "w", encoding="utf-8") as f:
            f.write(text)

    def test_complete_line(self):
        line = "CurrentSpeed:12.5|NexusLuaVersion:12|SimulationTime:345.67"
        self._write(line)
        self.assertEqual(main._read_complete_getdata_line(self.path), line)

    def test_truncated_lines_rejected(self):
        full = "CurrentSpeed:12.5|NexusLuaVersion:12|SimulationTime:345.67"
        for cut in ("", full[:10], full[:-1], full[:-3], full[:-6]):
            self._write(cut)
            self.assertIsNone(main._read_complete_getdata_line(self.path), cut)

    def test_missing_file(self):
        self.assertIsNone(main._read_complete_getdata_line(os.path.join(self.tmp, "nope.txt")))


class TestConnections(unittest.TestCase):
    def setUp(self):
        self.test_dir = tempfile.mkdtemp()
        self.manager = TelemetryManager(profiles_dir=self.test_dir)

    def tearDown(self):
        shutil.rmtree(self.test_dir)

    def test_dead_client_removed_on_send_error(self):
        """F12: un envío fallido saca al cliente de active_connections."""
        dead = MagicMock()
        dead.send_json = AsyncMock(side_effect=RuntimeError("closed"))
        alive = MagicMock()
        alive.send_json = AsyncMock()
        self.manager.active_connections = [dead, alive]

        async def run():
            await self.manager._safe_send(dead, {"type": "X"})
            await self.manager._safe_send(alive, {"type": "X"})

        asyncio.run(run())
        self.assertEqual(self.manager.active_connections, [alive])

    def test_connect_resets_auto_dedup(self):
        """F23: un cliente nuevo no hereda la dedup del anterior."""
        auto_loop = main.get_auto_loop()
        auto_loop._last_sent_key = "VirtualBrake:0.75"
        auto_loop._last_sent_at = 123.0
        ws = MagicMock()
        ws.accept = AsyncMock()
        ws.send_json = AsyncMock()
        asyncio.run(self.manager.connect(ws))
        self.assertIsNone(auto_loop._last_sent_key)
        self.assertEqual(auto_loop._last_sent_at, 0.0)
        self.assertIn(ws, self.manager.active_connections)

if __name__ == "__main__":
    unittest.main()


class TestOriginGuard(unittest.TestCase):
    """F8: solo la UI local (o clientes sin Origin) puede mandar POST o abrir el WebSocket."""

    def test_bind_host_is_loopback(self):
        self.assertEqual(main._BIND_HOST, "127.0.0.1")

    def test_origin_allowed(self):
        self.assertTrue(main._origin_allowed(None))
        self.assertTrue(main._origin_allowed("http://localhost:5175"))
        self.assertFalse(main._origin_allowed("https://evil.example"))
        self.assertFalse(main._origin_allowed("http://192.168.1.20:5175"))
        self.assertFalse(main._origin_allowed("http://localhost:5173"))  # V3 retirado

    def test_post_from_foreign_origin_rejected(self):
        with _isolated_client() as client:
            res = client.post(
                "/api/brake/event",
                content="{}",
                headers={"Origin": "https://evil.example", "Content-Type": "text/plain"},
            )
            self.assertEqual(res.status_code, 403)

    def test_get_from_foreign_origin_not_blocked_by_guard(self):
        with _isolated_client() as client:
            res = client.get("/api/brake/events", headers={"Origin": "https://evil.example"})
            self.assertNotEqual(res.status_code, 403)

    def test_websocket_foreign_origin_closed(self):
        from starlette.websockets import WebSocketDisconnect as StarletteDisconnect
        with _isolated_client() as client:
            with self.assertRaises(StarletteDisconnect) as ctx:
                with client.websocket_connect(
                    "/ws/telemetry", headers={"Origin": "https://evil.example"},
                ) as ws:
                    ws.receive_json()
            self.assertEqual(ctx.exception.code, 1008)

    def test_websocket_ui_origin_accepted(self):
        with _isolated_client() as client:
            with client.websocket_connect(
                "/ws/telemetry", headers={"Origin": "http://localhost:5175"},
            ) as ws:
                self.assertEqual(ws.receive_json()["type"], "INIT")
