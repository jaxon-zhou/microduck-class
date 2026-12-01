"""Optional fixed-rate MP4 recorder; headless scoring does not import this module."""

import math
import subprocess
from pathlib import Path

import imageio_ffmpeg
import mujoco as mj
import numpy as np
from PIL import Image, ImageDraw


class Recording:
    def __init__(self, model, output):
        self.path = Path(output)
        self.model = model

    def __enter__(self):
        self.renderer = mj.Renderer(self.model, height=360, width=480)
        self.camera = mj.MjvCamera()
        self.camera.azimuth = 218
        self.camera.elevation = -15
        self.camera.distance = 0.67
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.tmp = self.path.with_suffix(".partial.mp4")
        cmd = [
            imageio_ffmpeg.get_ffmpeg_exe(),
            "-hide_banner",
            "-loglevel",
            "error",
            "-y",
            "-f",
            "rawvideo",
            "-pix_fmt",
            "rgb24",
            "-s",
            "480x360",
            "-r",
            "25",
            "-i",
            "-",
            "-an",
            "-c:v",
            "libx264",
            "-pix_fmt",
            "yuv420p",
            "-movflags",
            "+faststart",
            str(self.tmp),
        ]
        try:
            self.encoder = subprocess.Popen(cmd, stdin=subprocess.PIPE)
        except Exception:
            self.renderer.close()
            raise
        return self

    def mark(self, x, y, z, size, color):
        scene = self.renderer.scene
        if scene.ngeom >= scene.maxgeom:
            return
        geom = scene.geoms[scene.ngeom]
        mj.mjv_initGeom(
            geom,
            mj.mjtGeom.mjGEOM_BOX,
            np.array(size),
            np.array([x, y, z]),
            np.eye(3).reshape(-1),
            np.array(color, dtype=np.float32),
        )
        scene.ngeom += 1

    def frame(self, data, mission, obs):
        self.camera.lookat[:] = [obs.x + 0.02, 0, 0.10]
        self.renderer.update_scene(data, camera=self.camera)
        if mission.task == "welcome":
            a = obs.target_angle
            self.mark(
                obs.x + 0.14 * math.cos(a),
                obs.y + 0.14 * math.sin(a),
                0.12,
                [0.008, 0.008, 0.018],
                [1, 0.53, 0.10, 1],
            )
        else:
            for i, x in enumerate(mission.stations):
                color = (
                    [0.05, 0.7, 0.38, 1] if i < mission.stage else [0.20, 0.60, 0.98, 1]
                )
                self.mark(x, 0, 0.001, [0.012, 0.048, 0.0008], color)
            if mission.task == "crossing":
                self.mark(mission.line, 0, 0.002, [0.002, 0.07, 0.001], [1, 1, 1, 1])
                color = [1, 0.1, 0.1, 1] if obs.red else [0.2, 0.95, 0.35, 1]
                self.mark(mission.line, 0.066, 0.043, [0.007, 0.007, 0.043], color)
        img = Image.fromarray(self.renderer.render())
        draw = ImageDraw.Draw(img)
        draw.rectangle([0, 0, 480, 46], fill=(21, 33, 43))
        draw.text(
            (8, 5),
            f"{obs.task.upper()}   seed {mission.seed}   {obs.time:5.2f} s   score {mission.points()}/100",
            fill="white",
        )
        signal = ("RED" if obs.red else "GREEN") if mission.task == "crossing" else "--"
        draw.text(
            (8, 25),
            f"Done {mission.stage}/{len(mission.stations)}   Signal {signal}   Violations {int(mission.red_violation)}   x {100*obs.x:.1f} cm",
            fill="white",
        )
        self.encoder.stdin.write(img.tobytes())

    def __exit__(self, etype, error, tb):
        try:
            self.encoder.stdin.close()
        finally:
            code = self.encoder.wait()
            self.renderer.close()
        if etype is None:
            if code:
                raise RuntimeError(f"FFmpeg exited with code {code}")
            self.tmp.replace(self.path)
