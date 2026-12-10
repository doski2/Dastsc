import json
import os
import shutil
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from core import session_log


class TestSessionLog(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self._prev = os.environ.get("NEXUS_V4_LOG_DIR")
        os.environ["NEXUS_V4_LOG_DIR"] = self.tmp
        self.store = session_log.SessionLogStore(max_files=5)

    def tearDown(self):
        if self._prev is None:
            os.environ.pop("NEXUS_V4_LOG_DIR", None)
        else:
            os.environ["NEXUS_V4_LOG_DIR"] = self._prev
        shutil.rmtree(self.tmp)

    def test_start_append_end(self):
        sid = self.store.start({"profile": "icet"})
        self.assertTrue(self.store.append(sid, [{"type": "tick", "speed": 40}]))
        self.assertTrue(self.store.end(sid, {"note": "ok"}))
        path = session_log._session_path(sid)
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
        self.assertEqual(data["meta"]["profile"], "icet")
        self.assertEqual(len(data["events"]), 1)
        self.assertIsNotNone(data["ended_at"])

    def test_prune_keeps_last_five(self):
        ids = [self.store.start({"n": i}) for i in range(7)]
        for sid in ids:
            self.store.end(sid)
        listed = self.store.list_sessions()
        self.assertLessEqual(len(listed), 5)
        on_disk = [n for n in os.listdir(self.tmp) if n.endswith(".json")]
        self.assertLessEqual(len(on_disk), 5)

    def test_append_active(self):
        sid = self.store.start({"profile": "icet"})
        self.assertTrue(self.store.append_active([{"type": "ocr_capture", "event": "door_anchor"}]))
        self.store.end(sid)
        with open(session_log._session_path(sid), encoding="utf-8") as f:
            data = json.load(f)
        types = [e["type"] for e in data["events"]]
        self.assertIn("ocr_capture", types)

    def test_ensure_active_session(self):
        sid = self.store.ensure_active_session({"source": "backend"})
        self.assertTrue(sid)
        self.assertTrue(self.store.append_active([{"type": "backend_tick", "speed": 1}]))

    def test_adopt_session(self):
        sid = self.store.start({"profile": "class323"})
        self.store.end(sid)
        self.assertTrue(self.store.adopt_session(sid, {"policy": "AUTO"}))
        path = session_log._session_path(sid)
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
        self.assertEqual(data["meta"].get("policy"), "AUTO")

    def test_meta_merge_preserves_v4_source(self):
        sid = self.store.start({"source": "v4_session", "policyMode": "AUTO"})
        self.store.ensure_active_session({"source": "backend_telemetry"})
        with open(session_log._session_path(sid), encoding="utf-8") as f:
            data = json.load(f)
        self.assertEqual(data["meta"].get("source"), "v4_session")

    def test_meta_merge_promotes_backend_to_v4(self):
        sid = self.store.start({"source": "backend_telemetry"})
        self.store.open_or_attach({
            "source": "v4_session",
            "profileSelection": "AUTO",
            "policyMode": "AUTO",
        })
        with open(session_log._session_path(sid), encoding="utf-8") as f:
            data = json.load(f)
        self.assertEqual(data["meta"].get("source"), "v4_session")
        self.assertEqual(data["meta"].get("profileSelection"), "AUTO")

    def test_open_or_attach_keeps_backend_events(self):
        sid = self.store.ensure_active_session({"source": "backend_telemetry"})
        self.store.append_active([{"type": "backend_tick", "speed": 40}])
        attached = self.store.open_or_attach({"source": "v4_session", "policyMode": "AUTO"})
        self.assertEqual(attached, sid)
        self.store.append(attached, [{"type": "tick", "headline": "test"}])
        with open(session_log._session_path(sid), encoding="utf-8") as f:
            data = json.load(f)
        types = [e["type"] for e in data["events"]]
        self.assertIn("backend_tick", types)
        self.assertIn("tick", types)
        self.assertEqual(data["meta"].get("source"), "v4_session")

    def test_start_same_second_does_not_wipe_events(self):
        sid = self.store.start({"source": "backend_telemetry"})
        self.store.append(sid, [{"type": "backend_tick", "n": 1}])
        sid2 = self.store.start({"source": "v4_session", "policyMode": "ARM"})
        self.assertEqual(sid2, sid)
        with open(session_log._session_path(sid), encoding="utf-8") as f:
            data = json.load(f)
        self.assertEqual(len(data["events"]), 1)
        self.assertEqual(data["meta"].get("source"), "v4_session")
        self.assertEqual(data["meta"].get("policyMode"), "ARM")

    def test_v4_recently_active_after_tick(self):
        sid = self.store.start({"source": "v4_session"})
        self.assertFalse(self.store.v4_recently_active())
        self.store.append(sid, [{"type": "tick", "headline": "test"}])
        self.assertTrue(self.store.v4_recently_active())

    def test_log_command_creates_backend_session(self):
        self.store.log_command("VirtualBrake", 0.75, reason="plan:apply:B3")
        listed = self.store.list_sessions()
        self.assertEqual(len(listed), 1)
        data = self.store.get(listed[0]["id"])
        self.assertIsNotNone(data)
        assert data is not None
        events = data["events"]
        self.assertEqual(len(events), 1)
        self.assertEqual(events[0]["type"], "command")
        self.assertEqual(events[0]["command"], "VirtualBrake")
        self.assertEqual(events[0]["value"], 0.75)
        self.assertEqual(events[0]["reason"], "plan:apply:B3")
        self.assertEqual(data["meta"].get("source"), "backend_auto")

    def test_log_command_appends_to_open_v4_session(self):
        sid = self.store.start({"source": "v4_session", "policyMode": "AUTO"})
        self.store.log_command("ThrottleAndBrake", -0.5)
        data = self.store.get(sid)
        self.assertIsNotNone(data)
        assert data is not None
        types = [e["type"] for e in data["events"]]
        self.assertIn("command", types)
        self.assertEqual(data["meta"].get("source"), "v4_session")



class TestSessionLogCaps(unittest.TestCase):
    """F13: topes por lote y por sesión, descartando los eventos más antiguos."""

    def test_batch_cap_keeps_latest(self):
        data = {}
        session_log._extend_capped(data, [{"i": i} for i in range(10)], max_batch=4, max_session=100)
        self.assertEqual([e["i"] for e in data["events"]], [6, 7, 8, 9])
        self.assertEqual(data["events_dropped"], 6)

    def test_session_cap_drops_oldest(self):
        data = {"events": [{"i": i} for i in range(5)], "events_dropped": 2}
        session_log._extend_capped(data, [{"i": 5}, {"i": 6}], max_batch=10, max_session=5)
        self.assertEqual([e["i"] for e in data["events"]], [2, 3, 4, 5, 6])
        self.assertEqual(data["events_dropped"], 4)

    def test_under_caps_no_counter(self):
        data = {}
        session_log._extend_capped(data, [{"i": 1}], max_batch=10, max_session=10)
        self.assertNotIn("events_dropped", data)

if __name__ == "__main__":
    unittest.main()
