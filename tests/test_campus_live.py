"""A paused replay should start fresh and apply only the next trial's settings."""

import unittest
from queue import SimpleQueue
from unittest.mock import MagicMock

import glfw

from campus_live import ClassroomView, RestartTrial, WindowClosed


class ClassroomReplayTest(unittest.TestCase):
    def test_restart_from_pause_preserves_seed_and_applies_pending_margin(self):
        keys = SimpleQueue()
        window = MagicMock()
        window.is_running.return_value = True
        view = ClassroomView(window, None, None, None, "crossing", 100, keys, 0.14)
        first = view.begin()
        keys.put(glfw.KEY_P)
        for _ in range(8):
            keys.put(glfw.KEY_RIGHT_BRACKET)
        view.poll(allow_pause=True)
        self.assertIsNotNone(view.paused_at)
        self.assertEqual(first.stop_margin, 0.004)
        self.assertEqual(view.margin_mm, 4)
        self.assertEqual(window.cam.fixedcamid, -1)
        self.assertAlmostEqual(window.cam.distance, 0.72)

        keys.put(glfw.KEY_R)
        with self.assertRaises(RestartTrial):
            view.poll(allow_pause=True)
        second = view.begin()
        self.assertEqual((view.seed, view.trial, second.stop_margin), (100, 2, 0.020))
        self.assertIsNone(view.paused_at)
        window.is_running.return_value = False
        with self.assertRaises(WindowClosed):
            view.poll(allow_pause=False)
