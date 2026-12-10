import os
import sys
import threading
import unittest
from unittest.mock import patch

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from core import tsc_paths  # noqa: E402
from core.raildriver import RailDriverClient  # noqa: E402


class TestTscPaths(unittest.TestCase):
    """F17: carpeta de RailWorks configurable."""

    def test_default_dir(self):
        with patch.dict(os.environ, {"NEXUS_RAILWORKS_DIR": ""}):
            self.assertEqual(tsc_paths.railworks_dir(), tsc_paths.DEFAULT_RAILWORKS_DIR)

    def test_env_override(self):
        with patch.dict(os.environ, {"NEXUS_RAILWORKS_DIR": r" D:\Steam\RailWorks "}):
            self.assertEqual(
                tsc_paths.railworks_path("plugins", "GetData.txt"),
                os.path.join(r"D:\Steam\RailWorks", "plugins", "GetData.txt"),
            )


class TestRailDriverLock(unittest.TestCase):
    """F15: las llamadas a la DLL llegan desde hilos; se serializan con un lock."""

    def test_calls_serialized(self):
        client = RailDriverClient()
        inside = []
        overlap = []

        def fake_snapshot():
            if inside:
                overlap.append(True)
            inside.append(1)
            threading.Event().wait(0.02)
            inside.pop()
            return None

        with patch.object(client, "_snapshot", side_effect=fake_snapshot):
            threads = [threading.Thread(target=client.snapshot) for _ in range(4)]
            for t in threads:
                t.start()
            for t in threads:
                t.join()
        self.assertEqual(overlap, [])
