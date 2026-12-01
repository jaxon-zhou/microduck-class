"""Check that forward progress comes with alternating, visible foot clearance."""

import unittest

import mujoco as mj
import numpy as np

from course import CampusGait, build_model


class CampusGaitTest(unittest.TestCase):
    def test_both_feet_take_turns_off_the_ground(self):
        model = build_model()
        data = mj.MjData(model)
        gait = CampusGait(model)
        mj.mj_resetDataKeyframe(model, data, model.key("STAND").id)
        mj.mj_step(model, data, nstep=300)

        soles = [model.geom(f"{side}_foot_collision") for side in ("left", "right")]
        floor = model.geom("floor").id
        vertices = []
        for sole in soles:
            mesh = model.geom_dataid[sole.id]
            start = model.mesh_vertadr[mesh]
            vertices.append(model.mesh_vert[start : start + model.mesh_vertnum[mesh]])

        heights = []
        support = []
        for tick in range(260):
            gait.apply(data, (1.0, 0.0))
            mj.mj_step(model, data, nstep=10)
            if tick < 60:  # Skip acceleration. Sample the next four seconds.
                continue
            contacts = {g for c in data.contact if floor in c.geom for g in c.geom}
            support.append([sole.id in contacts for sole in soles])
            heights.append(
                [
                    data.geom_xpos[sole.id, 2]
                    + np.min(points @ data.geom_xmat[sole.id].reshape(3, 3)[2])
                    for points, sole in zip(vertices, soles)
                ]
            )

        left, right = np.array(support).T
        self.assertTrue(np.all(np.percentile(heights, 95, axis=0) > 0.008))
        self.assertGreater(np.mean(left & ~right), 0.20)
        self.assertGreater(np.mean(right & ~left), 0.20)
        self.assertLess(np.mean(~(left | right)), 0.05)
        self.assertGreater(data.qpos[0], 0.10)
