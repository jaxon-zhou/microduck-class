"""Physical positive and negative controls for the campus navigation challenge."""

import math
import unittest
from dataclasses import replace

from navigation_policy import Drive, Navigator, plan_route
from sim.navigation import Layout, build_layout, episode


class StraightAhead(Navigator):
    def act(self, *args):
        return Drive(forward=1.0)


class StayStanding(Navigator):
    def act(self, *args):
        return replace(super().act(*args), crouch=0.0)


class NavigationTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.layout = Layout.generate(100)
        cls.model = build_layout(cls.layout)

    def test_replay_and_mirrored_routes(self):
        opposite = Layout.generate(104)
        self.assertEqual(self.layout, Layout.generate(100))
        self.assertLess(self.layout.goal[1] * opposite.goal[1], 0)
        self.assertLess(self.layout.barriers[0][1] * opposite.barriers[0][1], 0)
        for layout, model in (
            (self.layout, self.model),
            (opposite, build_layout(opposite)),
        ):
            with self.subTest(seed=layout.seed):
                row = episode(layout, model)
                self.assertEqual(row["status"], "delivered")
                self.assertLess(math.dist(row["identified_xy"], layout.goal), 0.022)
                events = {e["event"]: e for e in row["events"]}
                self.assertEqual(events["sign_verified"]["color"], layout.request)
                self.assertGreater(
                    events["standing_receipt"]["height_m"]
                    - events["squat_verified"]["height_m"],
                    0.015,
                )
                self.assertGreater(row["max_body_turn_deg"], 8)
                self.assertGreater(
                    max(abs(p[2]) for p in row["trace"] if p[1] < layout.fork), 0.08
                )
                self.assertLess(
                    events["passed_barriers"]["xy"][1] * layout.barriers[0][1], 0
                )

    def test_forward_only_hits_a_physical_barrier(self):
        row = episode(self.layout, self.model, driver=StraightAhead)
        self.assertEqual(row["status"], "collision")

    def test_missing_marker_has_a_scorable_failure(self):
        def covered_camera(rgb, requested):
            return plan_route(rgb * 0, requested)

        row = episode(self.layout, self.model, planner=covered_camera)
        self.assertEqual(row["status"], "no_route")
        self.assertIsNone(row["identified_xy"])

    def test_wrong_destination_cannot_sign(self):
        def choose_distractor(rgb, requested):
            return plan_route(rgb, "pink" if requested == "blue" else "blue")

        row = episode(self.layout, self.model, planner=choose_distractor)
        self.assertLess(math.dist(row["final_xy"], row["identified_xy"]), 0.065)
        self.assertFalse(row["success"])
        self.assertNotIn("sign_verified", [e["event"] for e in row["events"]])

    def test_recognising_the_sign_without_squatting_cannot_sign(self):
        row = episode(self.layout, self.model, driver=StayStanding)
        events = [e["event"] for e in row["events"]]
        self.assertIn("sign_verified", events)
        self.assertNotIn("squat_verified", events)
        self.assertEqual(row["status"], "timeout")


if __name__ == "__main__":
    unittest.main()
