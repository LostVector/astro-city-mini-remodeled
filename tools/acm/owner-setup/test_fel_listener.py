import importlib
import unittest
from unittest.mock import Mock, patch

arm = importlib.import_module("run-kit-arm")


class ListenerTest(unittest.TestCase):
    def test_restarts_until_device_appears_after_ten_minutes(self):
        elapsed = 0.0

        def sleep(seconds):
            nonlocal elapsed
            elapsed += seconds

        def launch():
            started = elapsed
            child = Mock()
            child.poll.side_effect = lambda: 1 if elapsed - started >= 40 else None
            return child

        start = Mock(side_effect=launch)
        first = start()
        with patch.object(arm.time, "sleep", side_effect=sleep):
            active = arm.wait_for_device(lambda: elapsed >= 600, first, start, Mock())
        self.assertGreaterEqual(elapsed, 600)
        self.assertGreaterEqual(start.call_count, 15)
        self.assertIsNone(active.poll())


if __name__ == "__main__":
    unittest.main()
