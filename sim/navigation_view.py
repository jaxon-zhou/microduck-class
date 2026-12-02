"""Interactive and recorded views for the navigation challenge."""

from copy import copy
from queue import Empty, SimpleQueue
from time import monotonic, sleep

import mujoco as mj
import numpy as np

from navigation_policy import CAMERA
from .navigation import Layout, build_layout, episode


def overview(camera):
    camera.type = mj.mjtCamera.mjCAMERA_FREE
    camera.lookat[:] = (0.39, 0, 0.055)
    camera.azimuth = 94
    camera.elevation = -52
    camera.distance = 1.29


def live(seed, once=False, save=None):
    import glfw
    import mujoco.viewer

    while True:
        layout = Layout.generate(seed)
        model = build_layout(layout)
        display = copy(model)
        d = mj.MjData(display)
        keys = SimpleQueue()
        state_type = mj.mjtState.mjSTATE_INTEGRATION
        state = np.empty(mj.mj_stateSize(model, state_type))

        class Switch(Exception):
            pass

        with mujoco.viewer.launch_passive(
            display, d, key_callback=keys.put, show_left_ui=True, show_right_ui=True
        ) as window:
            overview(window.cam)
            paused = False
            clock = monotonic()

            def poll():
                nonlocal paused, seed, clock
                if not window.is_running():
                    raise KeyboardInterrupt
                while True:
                    try:
                        key = keys.get_nowait()
                    except Empty:
                        break
                    if key == glfw.KEY_N:
                        seed += 1
                        raise Switch
                    if key == glfw.KEY_R:
                        raise Switch
                    if key == glfw.KEY_HOME:
                        with window.lock():
                            overview(window.cam)
                    if key == glfw.KEY_P:
                        paused = not paused

            def frame(data, layout, rgb, path, trace, s):
                nonlocal clock
                poll()
                with window.lock():
                    mj.mj_getState(model, data, state, state_type)
                    mj.mj_setState(display, d, state, state_type)
                    mj.mj_forward(display, d)
                msg = (
                    f"Navigation | seed {seed} | deliver to {layout.request}\n"
                    f"{s['phase']} | {s['t']:.1f} s | body height {s['height']*100:.1f} cm\n"
                    f"P: pause  R: replay  N: new map  Home: overview"
                )
                window.set_texts((None, None, msg, None))
                window.sync()
                while paused:
                    before = monotonic()
                    sleep(0.025)
                    poll()
                    clock += monotonic() - before
                sleep(max(0, clock + s["t"] - monotonic()))

            try:
                result = episode(layout, model, draw=frame)
                if save:
                    save(result)
                print(
                    f"navigation {seed} {result['status']} at {result['sim_s']} s",
                    flush=True,
                )
                if once:
                    return result
                window.set_texts(
                    (None, None, f"{result['status']}   R: replay   N: next map", None)
                )
                while window.is_running():
                    window.sync()
                    sleep(0.04)
                    poll()
                return result
            except Switch:
                continue
            except KeyboardInterrupt:
                return None


def record(layout, model, path):
    from PIL import Image, ImageDraw
    from .campus_video import CampusVideo

    labels = {
        "plan": "地图无可行路线",
        "follow": "按规划路径行走",
        "settle": "到站停稳",
        "scan": "头部近距离验色",
        "lower": "屈膝降低机身",
        "rise": "起立并确认",
    }
    route_layer = None
    with CampusVideo(model, path) as video:
        overview(video.camera)

        def frame(data, l, rgb, route, trace, s):
            nonlocal route_layer
            video.renderer.update_scene(data, camera=video.camera)
            im = Image.new("RGB", (940, 480), "#14282e")
            im.paste(Image.fromarray(video.renderer.render()), (0, 48))
            if route_layer is None:
                route_layer = Image.fromarray(np.flipud(rgb).copy()).resize(
                    (274, 204), Image.Resampling.NEAREST
                )
                brush = ImageDraw.Draw(route_layer)
                if len(route) > 1:
                    brush.line([point(xy) for xy in route], fill="#fff1aa", width=3)
            mini = route_layer.copy()
            brush = ImageDraw.Draw(mini)
            track = [point(row[1:3]) for row in trace]
            if len(track) > 1:
                brush.line(track, fill="#2d1717", width=3)
            x, y = point(s["xy"])
            brush.ellipse((x - 4, y - 4, x + 4, y + 4), fill="white", outline="black")
            im.paste(mini, (654, 105))
            brush = ImageDraw.Draw(im)
            brush.text((12, 5), "校园岔路投递", font=video.font[27], fill="white")
            color = "蓝色" if l.request == "blue" else "粉色"
            for y, line in [
                (12, f"种子 {l.seed}    {s['t']:.1f} 秒"),
                (65, "地图识别与 A* 路径"),
                (320, f"订单目标：{color}站"),
                (350, labels[s["phase"]]),
                (378, f"机身高度 {s['height']*100:.1f} cm"),
            ]:
                brush.text((654, y), line, font=video.font[17], fill="white")
            brush.text(
                (12, 452),
                "浅黄线：规划路线      深色线：实际轨迹      白点：机械鸭",
                font=video.font[17],
                fill="white",
            )
            if s["status"] != "running":
                msg = (
                    "已验色、下蹲、起立，投递成功"
                    if s["status"] == "delivered"
                    else "任务结束：" + s["status"]
                )
                brush.rectangle((0, 400, 640, 448), fill="#19554b")
                brush.text((12, 406), msg, font=video.font[21], fill="white")
            raw = im.tobytes()
            video.encoder.stdin.write(raw)
            if s["status"] != "running":
                for _ in range(50):
                    video.encoder.stdin.write(raw)

        def point(xy):
            r, c = CAMERA.grid(xy)
            return (
                (c + 0.5) * 274 / CAMERA.width,
                (CAMERA.height - r - 0.5) * 204 / CAMERA.height,
            )

        return episode(layout, model, draw=frame)
