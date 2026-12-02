"""Physics-level checks for required campus actions, including missing-action policies."""

import math
import unittest

from sim.campus_scene import CampusMission, build
from sim.course import run
from student_policy import campus_act


class CampusTasksTest(unittest.TestCase):
    def test_receipts_require_observed_motion(self):
        # Each ablation keeps the other student outputs intact.
        disabled = {
            "welcome": lambda a: a._replace(nod=0),
            "dock": lambda a: a._replace(power=max(0, a.power)),
            "crossing": lambda a: a._replace(yaw=0),
            "relay": lambda a: a._replace(turn=0),
        }
        for task, ablate in disabled.items():
            model = build(CampusMission(task, 100))
            with self.subTest(task=task):
                m = CampusMission(task, 100)
                row = run(model, task, 100, policy=campus_act, mission=m)
                self.assertTrue(row["success"], row)
                if task == "dock":
                    marker = next(e for e in m.events if e["event"] == "passed_marker")
                    self.assertGreater(marker["x_m"] - m.receipts[-1]["x_m"], 0.040)
                    self.assertGreaterEqual(
                        m.receipts[-1]["foot_edge_clearance_mm"], 0.0
                    )
                if task == "welcome":
                    self.assertEqual(
                        sum(e["event"] == "indicated_route" for e in m.events), 3
                    )
                if task == "relay":
                    self.assertAlmostEqual(
                        m.receipts[-1]["heading_deg"],
                        math.degrees(m.bay_heading),
                        delta=9,
                    )
                m = CampusMission(task, 100)
                row = run(
                    model,
                    task,
                    100,
                    mission=m,
                    policy=lambda o, p: ablate(campus_act(o, p)),
                )
                self.assertFalse(row["success"], row)
                self.assertLess(m.stage, len(m.stations))

    def test_a_foot_outside_the_bay_blocks_the_receipt(self):
        for seed in (100, 103):
            m = CampusMission("dock", seed)
            m.phase = "park"
            m.confirm = True
            obs = m.observe(
                20.0, m.stations[0], m.station_y, 0.0, 0.0, heading=m.bay_heading
            )
            m.foot_clearance = -0.001
            for _ in range(130):
                m.update(obs, 0.115, 1.0)
            self.assertEqual(m.stage, 0)
            m.foot_clearance = 0.010
            for _ in range(125):
                m.update(obs, 0.115, 1.0)
            self.assertEqual(m.stage, 1)
