"""Render the actual mission, with a fixed overview and measured receipt evidence."""

import math
import subprocess
from pathlib import Path

import imageio_ffmpeg
import mujoco as mj
from PIL import Image, ImageDraw, ImageFont

TITLES = dict(
    welcome="迎新服务台",
    dock="材料寄存柜",
    crossing="行人优先的校园路口",
    relay="三间实验室连续签收",
)
GOALS = dict(
    welcome="等候呼叫，转头回应三名来客",
    dock="走到柜台，停稳并发送材料",
    crossing="红灯等稳；绿灯且人行道清空后通行",
    relay="按顺序取得三个实验室的电子回执",
)


class CampusVideo:
    def __init__(self, model, path):
        self.model = model
        self.path = path

    def __enter__(self):
        self.renderer = mj.Renderer(self.model, height=400, width=640)
        self.camera = mj.MjvCamera()
        self.camera.azimuth = 228
        self.camera.elevation = -26
        self.camera.distance = 0.72
        choices = [
            "C:/Windows/Fonts/msyh.ttc",
            "/System/Library/Fonts/PingFang.ttc",
            "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc",
        ]
        font = next((p for p in choices if Path(p).exists()), None)
        if font is None:
            self.renderer.close()
            raise RuntimeError(
                "Campus video needs a CJK font: install fonts-noto-cjk on Linux."
            )
        self.font = {s: ImageFont.truetype(font, s) for s in (14, 17, 21, 27)}
        self.temp = self.path.with_suffix(".partial.mp4")
        cmd = [
            imageio_ffmpeg.get_ffmpeg_exe(),
            "-loglevel",
            "error",
            "-y",
            "-f",
            "rawvideo",
            "-pix_fmt",
            "rgb24",
            "-s",
            "940x480",
            "-r",
            "25",
            "-i",
            "-",
            "-an",
            "-c:v",
            "libx264",
            "-crf",
            "24",
            "-pix_fmt",
            "yuv420p",
            "-movflags",
            "+faststart",
            str(self.temp),
        ]
        self.encoder = subprocess.Popen(cmd, stdin=subprocess.PIPE)
        return self

    def render(self, data, m, o, final=None):
        self.camera.lookat[:] = [
            0.12 if m.task == "welcome" else max(m.stations) * 0.48,
            0,
            0.08,
        ]
        self.renderer.update_scene(data, camera=self.camera)
        im = Image.new("RGB", (940, 480), "#112535")
        im.paste(Image.fromarray(self.renderer.render()), (0, 59))
        d = ImageDraw.Draw(im)

        def label(x, y, text, size=17, color="#eaf3f4"):
            d.text((x, y), text, font=self.font[size], fill=color)

        label(16, 9, TITLES[m.task], 27)
        label(650, 14, f"种子 {m.seed}    仿真时间 {o.time:.2f} 秒", 17)
        label(655, 66, "本局目标", 14, "#90d9cc")
        goal = GOALS[m.task].split("；")
        for i, line in enumerate(goal):
            label(655, 88 + i * 24, line, 17)
        label(655, 144, f"已获回执    {m.stage} / {len(m.stations)}", 21)
        if m.task == "welcome":
            label(655, 184, "正在呼叫" if o.ready else "等待下一位来客")
            label(
                655,
                214,
                f"朝向误差   {abs(math.degrees(o.head_yaw-o.target_angle)):.1f}°",
            )
        else:
            label(655, 184, f"距本站中心   {(o.station_x-o.x)*100:+.1f} cm")
            label(655, 214, f"纵向速度   {o.speed*100:+.1f} cm/s")
        if m.task == "crossing":
            label(
                655,
                245,
                ("红灯" if o.red else "绿灯")
                + "  /  "
                + ("行人占用" if o.occupied else "人行道清空"),
            )
        else:
            label(655, 245, f"本次连续确认   {m.held:.1f} / {m.dwell[m.index]:.1f} 秒")
        label(655, 290, "事件记录", 14, "#90d9cc")
        names = {
            "yielded": "已在红灯前等稳",
            "crossed_green": "绿灯越线",
            "crossed_red": "红灯越线",
            "occupied_crosswalk": "进入行人占用区",
            "fall": "倾倒",
        }
        for i, e in enumerate(m.events[-5:]):
            name = e["event"]
            desc = (
                "取得回执 " + name.split("_")[-1]
                if name.startswith("receipt_")
                else names.get(name, name)
            )
            label(655, 315 + 24 * i, f"{e['t']:5.2f} s   {desc}", 14)
        if final is not None:
            d.rectangle((0, 400, 640, 458), fill="#163f39" if final else "#652e26")
            label(
                18,
                413,
                ("验收通过" if final else "验收失败") + f"    {m.points()} / 100 分",
                21,
            )
        label(
            12,
            459,
            "校园仿真  /  电子材料签收    ·    黄色：当前目标    绿色：已确认",
            14,
        )
        return im.tobytes()

    def frame(self, data, mission, obs):
        frame = self.render(data, mission, obs)
        if obs.time == 0:
            for _ in range(75):
                self.encoder.stdin.write(frame)
        self.encoder.stdin.write(frame)

    def finish(self, data, mission, obs, success):
        frame = self.render(data, mission, obs, success)
        for _ in range(125):
            self.encoder.stdin.write(frame)

    def __exit__(self, kind, exc, tb):
        try:
            self.encoder.stdin.close()
        finally:
            code = self.encoder.wait()
            self.renderer.close()
        if kind is None:
            if code:
                raise RuntimeError("FFmpeg could not finish recording")
            self.temp.replace(self.path)
