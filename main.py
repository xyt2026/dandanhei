import os
import sys
import io
import math
import time
import random
import json
import datetime
from collections import OrderedDict

from PyQt5.QtCore import Qt, QTimer, QPoint, QThread, pyqtSignal
from PyQt5.QtGui import QPainter, QPixmap, QImage, QColor
from PyQt5.QtWidgets import QApplication, QWidget, QMenu, QAction

from PIL import Image, ImageDraw, ImageFont
from pet_core import LineBook, LifeState

if getattr(sys, "frozen", False):
    BASE = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(sys.executable)))
else:
    BASE = os.path.dirname(os.path.abspath(__file__))
APP_DIR = os.path.dirname(os.path.abspath(sys.executable)) if getattr(sys, "frozen", False) else os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(BASE, "data")
STATE_PATH = os.path.join(APP_DIR, "egg_state.json")
ASSETS = os.path.join(BASE, "assets")
FRAMES = os.path.join(ASSETS, "frames")
BUBBLES = os.path.join(ASSETS, "bubbles")

LIVE_SKINS = [
    ("基础毛衣款", "base"),
    ("兔耳款", "rabbit"),
    ("礼帽款", "hat"),
]
# 原版 14 套纯贴图造型（sprites/look0..13.png），保留并接入换装和衣柜
TEXTURE_SKINS = [
    ("蓝白 0123", "look0"), ("兔耳围裙", "look1"), ("开心出发", "look2"),
    ("小芽破壳", "look3"), ("毛线帽", "look4"), ("海岛花花", "look5"),
    ("小熊帽", "look6"), ("长耳朵", "look7"), ("鸭舌帽", "look8"),
    ("气鼓鼓", "look9"), ("倒立探头", "look10"), ("举高高", "look11"),
    ("认真盯住", "look12"), ("开心比耶", "look13"),
]
# 第 18 套：蛋仔派对蛋蛋黑（muse），追加在最后，不改变原 17 套的编号和存档
MUSE_SKIN = [("蛋仔蛋蛋黑", "muse")]
SKINS = LIVE_SKINS + TEXTURE_SKINS + MUSE_SKIN

THEMES = {
    "base": {"bits": ["sparkle_blue", "star"], "zzz": "zzz_base"},
    "rabbit": {"bits": ["heart", "carrot"], "zzz": "zzz_rabbit"},
    "hat": {"bits": ["confetti_red", "confetti_gold", "confetti_blue"], "zzz": "zzz_hat"},
    "muse": {"bits": ["sparkle_blue", "heart"], "zzz": "zzz_base"},
}

ACTIONS = [
    ("jump", "原地小跳", "……"),
    ("wave", "挥手招呼", "……"),
    ("spin", "开心转圈", "……"),
    ("heart", "害羞比心", "……"),
    ("yawn", "困倦哈欠", "……"),
]
MICRO_ACTIONS = [
    ("peek", "左右张望", "……"),
    ("tiptoe", "小踮脚", "……"),
    ("nod", "点点头", "……"),
    ("pat", "摸摸头", "……"),
    ("doze", "打盹", "……"),
]
ALL_ACTIONS = ACTIONS + MICRO_ACTIONS
ACTION_BY_NAME = {a[0]: a for a in ALL_ACTIONS}
ACTION_CYCLE = ["jump", "wave", "spin", "heart", "yawn"]

# 轻量心情系统：不调用模型，只根据互动、Codex 状态和发呆时间切换
MOOD_LABEL = {
    "calm": "平静",
    "happy": "开心",
    "shy": "害羞",
    "focus": "认真",
    "curious": "好奇",
    "sleepy": "困倦",
}
MOOD_LINES = {
    "happy": ["……"],
    "shy": ["……"],
    "focus": ["……"],
    "curious": ["……"],
    "sleepy": ["……"],
}
MOOD_ACTIONS = {
    "calm": ["peek", "tiptoe", "nod", "wave", "heart", "spin", "peek", "tiptoe", "nod", "jump"],
    "happy": ["spin", "heart", "jump", "wave", "tiptoe", "heart", "spin"],
    "shy": ["heart", "peek", "wave", "tiptoe", "heart"],
    "focus": ["nod", "peek", "nod", "tiptoe"],
    "curious": ["peek", "peek", "nod", "tiptoe", "wave"],
    "sleepy": ["yawn", "yawn", "nod"],
}
EASTER_LINES = ["……"]

LINES = ["……"]

WIN_W = 390
WIN_H = 515
FRAME_H = 420
FRAME_TOP = 68
TICK_MS = 30
YAWN_AFTER = 55.0
DOZE_AFTER = 100.0
CACHE_MAX = 7
PROTECTED_CLIPS = ("idle", "act_doze", "act_wave", "act_heart", "act_pat")
PRELOAD_CLIPS = ["act_wave", "act_pat", "act_heart"]

BUBBLE_THEME = {
    "base": {"line": (166, 194, 236), "fill": (255, 255, 255, 255), "fill2": (236, 245, 255, 255), "text": (60, 74, 106, 255), "accent": (120, 172, 244, 255)},
    "rabbit": {"line": (236, 176, 204), "fill": (255, 255, 255, 255), "fill2": (255, 236, 245, 255), "text": (108, 64, 86, 255), "accent": (244, 142, 178, 255)},
    "hat": {"line": (230, 198, 132), "fill": (255, 255, 255, 255), "fill2": (255, 246, 226, 255), "text": (98, 76, 44, 255), "accent": (238, 188, 92, 255)},
    "muse": {"line": (240, 170, 200), "fill": (255, 255, 255, 255), "fill2": (255, 240, 246, 255), "text": (90, 70, 110, 255), "accent": (245, 150, 190, 255)},
}


def cjk_font(size):
    for p in [r"C:\Windows\Fonts\msyh.ttc", r"C:\Windows\Fonts\simhei.ttf"]:
        if os.path.exists(p):
            try:
                return ImageFont.truetype(p, size)
            except Exception:
                pass
    return ImageFont.load_default()


class SkinPreloader(QThread):
    """后台一次把新皮肤要用的常驻动作全部解码好，切皮肤时界面不冻结。"""
    done = pyqtSignal(str, object)

    def __init__(self, skin_key, folder, prefixes, height):
        super().__init__()
        self.skin_key = skin_key
        self.folder = folder
        self.prefixes = list(prefixes)
        self.height = height
        self._stop = False

    def stop(self):
        self._stop = True

    def run(self):
        data = {}
        for prefix in self.prefixes:
            if self._stop:
                return
            try:
                names = sorted(n for n in os.listdir(self.folder)
                               if n.startswith(prefix + "_") and n.endswith(".png"))
            except Exception:
                names = []
            images = []
            for n in names:
                if self._stop:
                    return
                img = QImage(os.path.join(self.folder, n))
                if img.isNull():
                    continue
                if img.height() != self.height:
                    img = img.scaledToHeight(self.height, Qt.SmoothTransformation)
                images.append(img)
            if images:
                data[prefix] = images
        if not self._stop:
            self.done.emit(self.skin_key, data)


class ClipPreloader(QThread):
    """后台把整套动作帧解码并缩放到最终高度，主线程只做 QPixmap 转换。"""
    ready = pyqtSignal(str, str, object)

    def __init__(self, skin_key, folder, prefixes, height):
        super().__init__()
        self.skin_key = skin_key
        self.folder = folder
        self.prefixes = list(prefixes)
        self.height = height
        self._stop = False

    def stop(self):
        self._stop = True

    def run(self):
        for prefix in self.prefixes:
            if self._stop:
                return
            try:
                names = sorted(n for n in os.listdir(self.folder)
                               if n.startswith(prefix + "_") and n.endswith(".png"))
            except Exception:
                names = []
            images = []
            for n in names:
                if self._stop:
                    return
                img = QImage(os.path.join(self.folder, n))
                if img.isNull():
                    continue
                if img.height() != self.height:
                    img = img.scaledToHeight(self.height, Qt.SmoothTransformation)
                images.append(img)
            if images and not self._stop:
                self.ready.emit(self.skin_key, prefix, images)


class Particle:
    __slots__ = ("x", "y", "vx", "vy", "life", "max_life", "kind", "rot", "vrot", "scale")

    def __init__(self, x, y, vx, vy, life, kind, rot=0.0, vrot=0.0, scale=1.0):
        self.x = x
        self.y = y
        self.vx = vx
        self.vy = vy
        self.life = life
        self.max_life = life
        self.kind = kind
        self.rot = rot
        self.vrot = vrot
        self.scale = scale


from offline import Offline, idle
class PetWindow(QWidget, Offline):
    skinSwitched = pyqtSignal(int)

    def __init__(self):
        super().__init__()
        self.setWindowTitle("蛋蛋黑桌宠")
        self.setFixedSize(WIN_W, WIN_H)
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.setAttribute(Qt.WA_NoSystemBackground, True)
        self.state = LifeState(STATE_PATH)
        self.lines = LineBook(DATA)
        topmost = bool(self.state.get("topmost", True))
        self.setWindowFlags(
            Qt.FramelessWindowHint | (Qt.WindowStaysOnTopHint if topmost else 0) | Qt.Tool
        )

        try:
            self.skin_idx = max(0, min(len(SKINS) - 1, int(self.state.get("skin", 0))))
        except Exception:
            self.skin_idx = 0
        self.skin_key = SKINS[self.skin_idx][1]
        self.skin_dir = os.path.join(FRAMES, self.skin_key)
        self.is_texture = False
        self.theme_key = "base"
        self.skin_loading = False
        self._switch_token = 0
        self.action_total = 0
        self.action_dynamic = False
        self.clip_cache = OrderedDict()
        self.idle_frames = []
        self.idle_idx = 0
        self.action_active = False
        self.action_name = None
        self.action_frames = []
        self.action_idx = 0
        self.action_cycle = 0
        self.jump_dust_done = False

        self.dozing = False
        self.doze_idx = 0
        self.doze_tick = 0

        now = time.time()
        self.last_tick = now
        self.last_user_time = now
        self.next_micro_time = now + random.uniform(4, 7)
        self.next_chatter_time = now + random.uniform(8, 14)
        self.next_roam_time = now + random.uniform(10, 16)
        self.next_dress_time = now + 60.0
        self.auto_yawn_done = False
        self.quiet = bool(self.state.get("quiet", False))
        self.roam = bool(self.state.get("roam", True))
        self.chatter = bool(self.state.get("chatter", True))
        self.auto_dress = bool(self.state.get("auto_dress", True))
        self.focus_until = 0.0
        self.roam_anim = None
        self.cookie_frames = []
        for i in range(4):
            pm = QPixmap(os.path.join(ASSETS, f"cookie_{i}.png"))
            if not pm.isNull():
                self.cookie_frames.append(pm.scaled(92, 92, Qt.KeepAspectRatio, Qt.SmoothTransformation))
        self.cookie_start = 0.0
        self.cookie_until = 0.0
        self.cookie_stage = 0
        self.offer_start = 0.0
        self.offer_until = 0.0
        self.next_offer_time = now + random.uniform(180, 360)
        self.next_easter_time = now + random.uniform(360, 900)
        self._idle_paint_tick = 0
        self.touch_chain = 0
        self.last_tap = 0.0
        self.home_window = None
        self.shot_mode = False

        self.mood = str(self.state.get("mood", "calm") or "calm")
        if self.mood not in MOOD_LABEL:
            self.mood = "calm"
        try:
            self.mood_until = float(self.state.get("mood_until", 0) or 0)
        except Exception:
            self.mood_until = 0.0
        if self.mood not in ("calm", "focus") and self.mood_until and now > self.mood_until:
            self.mood = "calm"
            self.mood_until = 0.0

        self.particles = []
        self.particle_pix = {}
        for kind, fn, size in [
            ("heart", "heart.png", 26), ("star", "star.png", 26),
            ("sparkle_blue", "sparkle_blue.png", 28), ("carrot", "carrot.png", 28),
            ("confetti_red", "confetti_red.png", 24), ("confetti_gold", "confetti_gold.png", 24),
            ("confetti_blue", "confetti_blue.png", 24), ("dust", "dust.png", 32),
            ("crumb", "crumb.png", 20),
        ]:
            self.load_particle(kind, fn, size)

        self.bubble_text = ""
        self.bubble_until = 0.0
        self.bubble_start = 0.0
        self.dragging = False
        self.moved = False
        self.drag_offset = QPoint()
        self.press_global = QPoint()
        self.last_drag_x = 0
        self.tilt = 0.0
        self.tilt_target = 0.0
        self.suppress_click = False
        self.bubble_cache = {}
        self.bubble_files = {}
        self.loaders = []
        self.prefetching = set()

        self.load_skin_frames(self.skin_key)
        self.move_to_corner()
        self.outfit_count=len(SKINS)
        self.init_offline(APP_DIR, WIN_W, WIN_H)

        self.timer = QTimer(self)
        self.timer.timeout.connect(self.tick)
        self.timer.start(TICK_MS)

        QTimer.singleShot(80, self.start_preload)
        QTimer.singleShot(1200, self.startup_chat)

    # ---------- assets ----------

    def load_particle(self, kind, fn, size):
        pm = QPixmap(os.path.join(ASSETS, fn))
        if not pm.isNull():
            self.particle_pix[kind] = pm.scaled(size, size, Qt.KeepAspectRatio, Qt.SmoothTransformation)

    def load_skin_frames(self, key):
        self.skin_key = key
        if key.startswith("look"):
            self.is_texture = True
            self.skin_dir = ""
            self.theme_key = ("base", "rabbit", "hat")[self.skin_idx % 3]
            self.clip_cache = OrderedDict()
            self.action_active = False
            self.action_name = None
            self.action_frames = []
            pm = QPixmap(os.path.join(ASSETS, "textures", key + ".png"))
            if not pm.isNull():
                pm = pm.scaled(336, 410, Qt.KeepAspectRatio, Qt.SmoothTransformation)
                self.idle_frames = [pm]
            else:
                self.idle_frames = []
            self.bubble_cache = {}
            self.bubble_files = {}
            zzz_key = THEMES[self.theme_key]["zzz"]
            self.load_particle("zzz", f"{zzz_key}.png", 34)
            self.refresh_bubble_layout()
            return
        self.is_texture = False
        self.theme_key = key
        self.skin_dir = os.path.join(FRAMES, key)
        self.clip_cache = OrderedDict()
        self.idle_frames = self.load_clip("idle")
        self.load_bubbles()
        zzz_key = THEMES[key]["zzz"]
        self.load_particle("zzz", f"{zzz_key}.png", 34)
        self.refresh_bubble_layout()

    def load_clip(self, prefix):
        if self.is_texture:
            return []
        if prefix in self.clip_cache:
            self.clip_cache.move_to_end(prefix)
            return self.clip_cache[prefix]
        folder = self.skin_dir
        try:
            names = sorted(n for n in os.listdir(folder)
                           if n.startswith(prefix + "_") and n.endswith(".png"))
        except Exception:
            names = []
        frames = []
        for n in names:
            pm = self.scaled_frame(os.path.join(folder, n))
            if not pm.isNull():
                frames.append(pm)
        self.clip_cache[prefix] = frames
        while len(self.clip_cache) > CACHE_MAX:
            victim = None
            for k in list(self.clip_cache.keys()):
                if k not in PROTECTED_CLIPS:
                    victim = k
                    break
            if victim is None:
                break
            del self.clip_cache[victim]
        return frames

    def stop_loaders(self):
        for th in list(self.loaders):
            th.stop()
        for th in list(self.loaders):
            th.wait(1500)
        self.loaders = []
        self.prefetching.clear()

    def request_preload(self, prefixes):
        if self.is_texture or not os.path.isdir(self.skin_dir):
            return
        want = [p for p in prefixes
                if p not in self.clip_cache and p not in self.prefetching]
        if not want:
            return
        self.prefetching.update(want)
        th = ClipPreloader(self.skin_key, self.skin_dir, want, FRAME_H)
        th.ready.connect(self.on_clip_ready)
        th.finished.connect(lambda t=th: self.loaders.remove(t) if t in self.loaders else None)
        self.loaders.append(th)
        th.start()

    def start_preload(self):
        self.stop_loaders()
        self.request_preload(PRELOAD_CLIPS)

    def on_clip_ready(self, skin_key, prefix, images):
        self.prefetching.discard(prefix)
        if self.is_texture or skin_key != self.skin_key or prefix in self.clip_cache:
            return
        self.clip_cache[prefix] = [QPixmap.fromImage(img) for img in images]
        while len(self.clip_cache) > CACHE_MAX:
            victim = None
            for k in list(self.clip_cache.keys()):
                if k not in PROTECTED_CLIPS:
                    victim = k
                    break
            if victim is None:
                break
            del self.clip_cache[victim]

    def load_bubbles(self):
        self.bubble_cache = {}
        self.bubble_files = {}
        path = os.path.join(BUBBLES, self.theme_key, "bubbles.json")
        try:
            with open(path, "r", encoding="utf-8") as fp:
                self.bubble_files = json.load(fp)
        except Exception:
            try:
                with open(os.path.join(ASSETS, "bubbles.json"), "r", encoding="utf-8") as fp:
                    self.bubble_files = json.load(fp)
            except Exception:
                self.bubble_files = {}
        for text in list(self.bubble_files.keys()):
            self.bubble_pixmap(text)

    def scaled_frame(self, path):
        pm = QPixmap(path)
        if pm.isNull():
            return pm
        return pm.scaledToHeight(FRAME_H, Qt.SmoothTransformation)

    def move_to_corner(self):
        screen = QApplication.primaryScreen()
        if screen is None:
            return
        geo = screen.availableGeometry()
        self.move(geo.right() - self.width() - 30, geo.bottom() - self.height() - 10)

    # ---------- state ----------

    def startup_chat(self):
        if self.shot_mode or not self.chatter or self.quiet:
            return
        special = self.lines.special_today()
        if special:
            self.say(special, 4.0)
            self.spawn_burst()
        else:
            self.say("……", 3.0)

    def set_mood(self, mood, duration=None, save=True):
        """切换心情。duration 为 None 表示保持到下一次变化。"""
        if mood not in MOOD_LABEL:
            mood = "calm"
        now = time.time()
        until = (now + duration) if duration else 0.0
        changed = (mood != self.mood) or (bool(until) != bool(self.mood_until))
        self.mood = mood
        self.mood_until = until
        if save and changed:
            self.state.set("mood", mood)
            self.state.set("mood_until", until)

    def mood_label(self):
        return MOOD_LABEL.get(self.mood, "平静")

    def mark_user(self):
        now = time.time()
        self.last_user_time = now
        self.auto_yawn_done = False
        self.next_micro_time = now + random.uniform(4, 8)
        self.next_chatter_time = now + random.uniform(12, 20)
        self.next_roam_time = now + random.uniform(12, 18)
        self.roam_anim = None
        if self.dozing:
            self.dozing = False
            self.doze_idx = 0
            self.doze_tick = 0
            self.next_offer_time = now + random.uniform(120, 240)
            self.next_easter_time = now + random.uniform(300, 600)
        if self.mood == "sleepy":
            self.set_mood("calm", None)

    def schedule_micro(self, low=4, high=8):
        self.next_micro_time = time.time() + random.uniform(low, high)

    def start_roam(self):
        if not self.roam or self.quiet or self.dozing or self.action_active:
            return
        screen = QApplication.primaryScreen()
        if screen is None:
            return
        geo = screen.availableGeometry()
        x0, y0 = self.x(), self.y()
        direction = random.choice([-1, 1])
        dist = random.randint(110, 220)
        x1 = max(geo.left(), min(geo.right() - self.width(), x0 + direction * dist))
        if abs(x1 - x0) < 70:
            x1 = max(geo.left(), min(geo.right() - self.width(), x0 - direction * dist))
        if abs(x1 - x0) < 50:
            return
        self.action_active = False
        self.action_name = None
        self.dozing = False
        # 原版那种一步一步的小跳巡游：3～5 段，每段 24 帧，抛物线起落
        self.roam_anim = {
            "step": 0,
            "legs": random.randint(3, 5),
            "x0": x0,
            "y0": y0,
            "x1": x1,
            "arc": random.uniform(62, 82),
            "hop": 0.0,
        }
        self.next_roam_time = time.time() + random.uniform(20, 34)

    def tick(self):
        now = time.time()
        dt = max(0.0, min(0.12, now - self.last_tick))
        self.last_tick = now
        self.minute(now)
        if self.mood not in ("calm", "focus") and self.mood_until and now >= self.mood_until:
            self.set_mood("calm", None)
        if self.offer_until and now >= self.offer_until:
            self.offer_until = 0.0
        if self.dragging:
            self.roam_anim = None
        if self.roam_anim and not self.dragging:
            ra = self.roam_anim
            ra["step"] += 1
            step = ra["step"]
            k = (step - 1) // 24
            t = ((step - 1) % 24 + 1) / 24.0
            r = min(1.0, (k + t) / float(ra["legs"]))
            x = ra["x0"] + (ra["x1"] - ra["x0"]) * r
            arc = ra["arc"] if k % 2 == 0 else ra["arc"] * 0.58
            ra["hop"] = 4 * t * (1 - t) * arc
            self.move(int(round(x)), int(ra["y0"]))
            if step >= ra["legs"] * 24:
                self.roam_anim = None
                self.next_micro_time = now + random.uniform(3, 6)
        if self.dozing and not self.dragging:  # 贴图款也能打盹
            frames = self.clip_cache.get("act_doze", [])
            if frames:
                self.doze_idx = (self.doze_idx + 1) % len(frames)
            self.doze_tick += 1
            if self.doze_tick % 34 == 0:
                self.spawn_zzz(1)
        if not self.dragging and not self.roam_anim:
            if self.dozing:
                pass
            elif self.action_active:
                self.action_idx += 1
                if self.action_name == "jump" and self.action_dynamic and self.action_idx >= self.action_total - 2 and not self.jump_dust_done:
                    self.jump_dust_done = True
                    self.spawn_dust()
                if self.action_idx >= self.action_total:
                    self.action_active = False
                    self.action_name = None
                    self.action_idx = 0
                    self.action_dynamic = False
                    self.schedule_micro(4, 8)
            else:
                focusing = self.focus_until and now < self.focus_until
                if self.focus_until and now >= self.focus_until:
                    self.finish_focus()
                elif focusing:
                    pass
                elif not self.quiet:
                    elapsed = min(now - self.last_user_time, idle())
                    if elapsed > DOZE_AFTER:
                        self.enter_doze()
                    elif elapsed > YAWN_AFTER and not self.auto_yawn_done:
                        self.auto_yawn_done = True
                        self.start_action("yawn", bubble=None, user=False, auto=True)
                        self.schedule_micro(5, 9)
                    else:
                        if self.chatter and now > max(self.next_chatter_time, self.bubble_until):
                            self.next_chatter_time = now + random.uniform(45, 75)
                            pool = MOOD_LINES.get(self.mood)
                            line = random.choice(pool) if pool and random.random() < 0.55 else self.lines.next_line()
                            self.say(line)
                        if now > self.next_easter_time:
                            # 隐藏彩蛋一直开着，但只在安静空闲的时候偶尔出现
                            self.next_easter_time = now + random.uniform(480, 1080)
                            if not self.bubble_text and not self.offer_until:
                                self.set_mood("happy", 120)
                                self.spawn_burst()
                                self.start_action(random.choice(["spin", "heart"]),
                                                  bubble=random.choice(EASTER_LINES), user=False, auto=True)
                        elif now > self.next_offer_time:
                            self.next_offer_time = now + random.uniform(240, 480)
                            if not self.bubble_text and not self.offer_until:
                                self.offer_cookie()
                        elif now > self.next_micro_time:
                            self.schedule_micro(4, 8)
                            weights = MOOD_ACTIONS.get(self.mood, MOOD_ACTIONS["calm"])
                            name = random.choice(weights)
                            self.start_action(name, bubble=None, user=False, auto=True)
                        elif self.roam and now > self.next_roam_time:
                            self.start_roam()

        if self.dragging:
            self.tilt += (self.tilt_target - self.tilt) * 0.28
            self.tilt_target *= 0.80
        else:
            self.tilt += (0.0 - self.tilt) * 0.22

        alive = []
        for p in self.particles:
            p.life -= dt
            if p.life > 0:
                p.x += p.vx
                p.y += p.vy
                if p.kind == "zzz":
                    p.vy *= 0.992
                    p.vx *= 0.995
                elif p.kind == "dust":
                    p.vx *= 0.93
                    p.vy *= 0.93
                else:
                    p.vy += 0.06
                p.rot += p.vrot
                alive.append(p)
        self.particles = alive

        if self.cookie_frames and now < self.cookie_until:
            age = now - self.cookie_start
            stage = 0
            for bt in (0.85, 1.55, 2.25):
                if age >= bt:
                    stage += 1
            if stage > self.cookie_stage:
                self.cookie_stage = stage
                self.spawn_crumbs(6)

        if self.bubble_text and now > self.bubble_until:
            self.bubble_text = ""
            self.refresh_bubble_layout()

        need_full = bool(
            self.dragging or self.action_active or self.dozing or self.roam_anim
            or self.particles or self.bubble_text or (self.cookie_until and now < self.cookie_until)
            or (self.offer_until and now < self.offer_until) or self.underMouse()
        )
        if need_full:
            self._idle_paint_tick = 0
            self.update()
        else:
            # 完全空闲时把刷新降到约 11 帧，减少耗电；有动作或鼠标靠近马上恢复
            self._idle_paint_tick += 1
            if self._idle_paint_tick >= 3:
                self._idle_paint_tick = 0
                if self.idle_frames and not self.is_texture:
                    self.idle_idx = (self.idle_idx + 1) % len(self.idle_frames)
                self.update()

    def say(self, text=None, duration=None):
        self.bubble_text = text or self.lines.next_line()
        self.bubble_start = time.time()
        if duration is None:
            n = len(self.bubble_text)
            if n <= 9:
                duration = 2.4
            elif n <= 28:
                duration = 3.4
            else:
                duration = min(15.0, 3.4 + (n - 28) * 0.16)
        self.bubble_until = self.bubble_start + duration
        self.refresh_bubble_layout()

    def start_action(self, name, bubble=None, user=True, auto=False):
        if user:
            self.mark_user()
        self.dozing = False
        self.roam_anim = None
        # 蹦跳和转圈改成整张图实时做位移/旋转，更接近原版的顺滑感；
        # 纯贴图款没有逐帧动作，全部用整体轻微形变来演。
        dynamic = self.is_texture or name in ("jump", "spin", "eat")
        frames = []
        if not dynamic:
            frames = self.load_clip("act_" + name)
            if not frames:
                dynamic = True
        if dynamic:
            valid = ("jump", "spin", "eat", "wave", "heart", "yawn", "pat", "peek", "tiptoe", "nod", "doze")
            if name not in valid:
                name = "jump"
            frames = []
        self.action_active = True
        self.action_name = name
        self.action_frames = frames
        self.action_idx = 0
        self.action_dynamic = dynamic
        if name == "jump":
            self.action_total = 18
        elif name == "spin":
            self.action_total = 38
        elif name == "eat":
            self.action_total = 72
        elif dynamic:
            self.action_total = {"wave": 34, "heart": 36, "yawn": 44, "pat": 26,
                                 "peek": 26, "tiptoe": 22, "nod": 20, "doze": 30}.get(name, 24)
        else:
            self.action_total = max(1, len(frames))
        self.jump_dust_done = False
        if user and not self.is_texture:
            nxt = ACTION_CYCLE[self.action_cycle % len(ACTION_CYCLE)]
            if nxt not in ("jump", "spin"):
                self.request_preload(["act_" + nxt])

        if name == "yawn":
            self.spawn_zzz(3)
        elif name == "doze":
            self.spawn_zzz(2)
        elif user or (auto and name in ("wave", "heart")):
            self.spawn_particles(name)

        if bubble is not None:
            self.say(bubble)
        elif user:
            meta = ACTION_BY_NAME.get(name)
            self.say(meta[2] if meta else None)

    def enter_doze(self):
        frames = self.load_clip("act_doze") if not self.is_texture else []
        if not self.is_texture and not frames:
            return
        self.action_active = False
        self.action_name = None
        self.action_idx = 0
        self.action_dynamic = False
        self.dozing = True
        self.doze_idx = 0
        self.doze_tick = 0
        self.set_mood("sleepy", None)
        self.spawn_zzz(2)
        if self.chatter:self.say("……")

    def next_click_action(self):
        now = time.time()
        self.state.touch()
        if now - self.last_tap < 1.6:
            self.touch_chain += 1
        else:
            self.touch_chain = 1
        self.last_tap = now
        chain = self.touch_chain
        if self.focus_until and now < self.focus_until:
            self.start_action("nod", bubble=random.choice(self.lines.FOCUS_BUSY), user=True)
            return
        if chain >= 10:
            self.touch_chain = 0
            self.set_mood("happy", 120)
            self.spawn_burst()
            self.start_action("spin", bubble=random.choice(self.lines.CHAIN_10), user=True)
            return
        if chain == 5:
            self.set_mood("shy", 75)
            self.spawn_particles("heart")
            self.start_action("peek", bubble=random.choice(self.lines.CHAIN_5), user=True)
            return
        if chain == 3:
            self.set_mood("shy", 60)
            self.spawn_particles("heart")
            self.start_action("heart", bubble=random.choice(self.lines.CHAIN_3), user=True)
            return
        self.set_mood("happy", 45)
        name = ACTION_CYCLE[self.action_cycle % len(ACTION_CYCLE)]
        self.action_cycle += 1
        nxt = ACTION_CYCLE[self.action_cycle % len(ACTION_CYCLE)]
        if nxt not in ("jump", "spin") and not self.is_texture:
            self.request_preload(["act_" + nxt])
        self.start_action(name, bubble=self.lines.next_line(), user=True)

    def spawn_burst(self):
        cx = WIN_W / 2.0
        kinds = list(self.particle_pix.keys())
        for _ in range(16):
            kind = random.choice([k for k in kinds if k not in ("zzz", "dust")] or ["star"])
            self.particles.append(Particle(
                cx + random.uniform(-60, 60), random.uniform(110, 230),
                random.uniform(-2.2, 2.2), random.uniform(-3.6, -1.2),
                random.uniform(0.8, 1.5), kind,
                rot=random.uniform(0, 360), vrot=random.uniform(-8, 8),
                scale=random.uniform(0.8, 1.3),
            ))

    def feed_cookie(self):
        self.mark_user()
        self.state.feed()
        self.offer_until = 0.0
        self.set_mood("happy", 120)
        self.cookie_start = time.time()
        self.cookie_stage = 0
        self.cookie_until = self.cookie_start + 3.15
        self.spawn_particles("heart")
        self.start_action("eat", bubble=random.choice(self.lines.FEED), user=True)

    def offer_cookie(self):
        """偶尔举着小饼干主动递给用户，点一下就喂它吃。"""
        self.offer_start = time.time()
        self.offer_until = self.offer_start + 9.0
        self.say("……", 4.0)
        self.spawn_particles("heart")
        self.start_action("wave", bubble=None, user=False, auto=True)

    def spawn_crumbs(self, count=6):
        if "crumb" not in self.particle_pix:
            return
        cx = WIN_W / 2.0
        for _ in range(count):
            self.particles.append(Particle(
                cx + 42 + random.uniform(-18, 22), FRAME_TOP + 252 + random.uniform(-12, 12),
                random.uniform(-1.4, 1.9), random.uniform(-2.2, -0.4),
                random.uniform(0.5, 0.95), "crumb",
                rot=random.uniform(0, 360), vrot=random.uniform(-9, 9),
                scale=random.uniform(0.55, 1.0),
            ))

    def toggle_focus(self):
        now = time.time()
        if self.focus_until and now < self.focus_until:
            self.focus_until = 0.0
            self.say(random.choice(self.lines.FOCUS_CANCEL), 3.0)
            self.mark_user()
        else:
            self.focus_until = now + 25 * 60
            self.mark_user()
            self.dozing = False
            self.say(random.choice(self.lines.FOCUS_START), 4.0)
            self.spawn_burst()

    def finish_focus(self):
        self.focus_until = 0.0
        self.state.study_done()
        self.set_mood("happy", 120)
        self.spawn_burst()
        self.start_action("spin", bubble=random.choice(self.lines.FOCUS_DONE), user=False, auto=True)
        self.mark_user()

    def focus_text(self):
        now = time.time()
        if self.focus_until and now < self.focus_until:
            sec = int(self.focus_until - now)
            return f"取消专注（{sec // 60:02d}:{sec % 60:02d}）"
        return "专注 25 分钟"

    def spawn_zzz(self, count):
        if "zzz" not in self.particle_pix:
            return
        cx = WIN_W / 2.0
        for _ in range(count):
            self.particles.append(Particle(
                cx + random.uniform(18, 58), random.uniform(195, 245),
                random.uniform(0.15, 0.5), random.uniform(-0.95, -0.55),
                random.uniform(1.4, 2.0), "zzz",
                rot=random.uniform(-6, 6), vrot=random.uniform(-1, 1),
                scale=random.uniform(0.72, 1.12),
            ))

    def spawn_dust(self):
        if "dust" not in self.particle_pix:
            return
        cx = WIN_W / 2.0
        y = WIN_H - 34
        for side in (-1, 1):
            for _ in range(2):
                self.particles.append(Particle(
                    cx + side * random.uniform(16, 38), y + random.uniform(-4, 4),
                    side * random.uniform(0.9, 2.2), random.uniform(-0.3, 0.05),
                    random.uniform(0.38, 0.55), "dust",
                    rot=random.uniform(-20, 20), vrot=random.uniform(-2, 2),
                    scale=random.uniform(0.55, 0.95),
                ))

    def spawn_particles(self, name):
        cx = WIN_W / 2.0
        bits = THEMES[self.theme_key]["bits"]
        if name == "heart":
            kinds = ["heart"] * 7 + [random.choice(bits) for _ in range(2)]
        elif name == "pat":
            kinds = ["heart"] * 6 + [random.choice(bits) for _ in range(2)]
        elif name == "wave":
            kinds = [random.choice(bits) for _ in range(5)] + ["star"]
        elif name == "spin":
            kinds = [random.choice(bits) for _ in range(8)]
        elif name == "jump":
            kinds = [random.choice(bits) for _ in range(5)] + ["heart"]
        elif name == "peek":
            kinds = [random.choice(bits) for _ in range(2)]
        else:
            kinds = []
        for kind in kinds:
            if kind not in self.particle_pix:
                continue
            side = -1 if random.random() < 0.5 else 1
            self.particles.append(Particle(
                cx + side * random.uniform(45, 140),
                random.uniform(110, 230),
                random.uniform(-1.1, 1.1) - side * 0.35,
                random.uniform(-2.5, -1.3),
                random.uniform(0.8, 1.35), kind,
                rot=random.uniform(-25, 25), vrot=random.uniform(-7, 7),
                scale=random.uniform(0.75, 1.15),
            ))

    # ---------- painting ----------

    def current_frame(self):
        if self.dozing:
            frames = self.clip_cache.get("act_doze", [])
            if frames:
                return frames[self.doze_idx % len(frames)]
        if self.action_active and not self.action_dynamic and self.action_frames:
            idx = min(self.action_idx, len(self.action_frames) - 1)
            return self.action_frames[idx]
        if self.idle_frames:
            if self.is_texture:
                return self.idle_frames[0]
            return self.idle_frames[self.idle_idx % len(self.idle_frames)]
        return QPixmap()

    def paintEvent(self, event):
        p = QPainter(self)
        # 只缩放桌宠本体；气泡单独按固定屏幕字号绘制，体型缩小时文字也不会变小
        scale = getattr(self, "scale_pct", 100) / 100.0
        pet_w = round(WIN_W * scale)
        pet_h = round(WIN_H * scale)
        pet_off_x = (self.width() - pet_w) // 2
        pet_off_y = self.height() - pet_h
        p.save()
        p.translate(pet_off_x, pet_off_y)
        p.scale(pet_w / WIN_W, pet_h / WIN_H)
        p.setRenderHint(QPainter.Antialiasing, True)
        p.setRenderHint(QPainter.SmoothPixmapTransform, True)

        pm = self.current_frame()
        if pm.isNull():
            p.restore()
            p.setPen(QColor(40, 40, 40))
            p.drawText(self.rect(), Qt.AlignCenter, "素材加载失败")
            return

        now = time.time()
        cx = WIN_W / 2.0
        base_y = FRAME_TOP + FRAME_H
        drag_scale = 1.025 if self.dragging else 1.0
        sx = drag_scale
        sy = drag_scale
        rot = self.tilt
        ox = 0.0
        oy = 0.0
        spin_center = False

        if self.action_active and self.action_dynamic:
            t = min(1.0, max(0.0, self.action_idx / float(max(1, self.action_total))))
            n = self.action_name
            if n == "jump":
                arc = 4 * t * (1 - t)
                oy -= 84 * arc
                sy *= 1 + 0.055 * math.sin(2 * math.pi * t)
                sx *= 1 - 0.035 * math.sin(2 * math.pi * t)
            elif n == "spin":
                e = t * t * (3 - 2 * t)
                rot += 360 * e
                oy -= 26 * math.sin(math.pi * t)
                s = 1 + 0.04 * math.sin(math.pi * t)
                sx *= s
                sy *= s
                spin_center = True
            elif n == "eat":
                chew = abs(math.sin(t * math.pi * 8))
                oy += 4 * math.sin(t * math.pi * 8)
                sy *= 1 - 0.025 * chew
                sx *= 1 + 0.02 * chew
            elif n == "wave":
                rot += 6 * math.sin(t * math.pi * 4) * (1 - t)
                oy -= 10 * abs(math.sin(t * math.pi * 2))
            elif n == "heart":
                s = 1 + 0.05 * math.sin(math.pi * t) * abs(math.sin(t * math.pi * 2))
                sx *= s
                sy *= s
                oy -= 6 * math.sin(math.pi * t)
            elif n == "pat":
                sq = 1 - 0.075 * math.sin(math.pi * t)
                sy *= sq
                sx *= 1 / sq
                oy += 7 * math.sin(math.pi * t)
            elif n in ("yawn", "doze"):
                sy *= 1 + 0.025 * math.sin(t * math.pi * 2)
                oy -= 2 * math.sin(math.pi * t)
            elif n == "peek":
                ox += 10 * math.sin(t * math.pi * 2)
                rot += 4 * math.sin(t * math.pi * 2)
            elif n == "tiptoe":
                oy -= 9 * abs(math.sin(t * math.pi * 2))
            elif n == "nod":
                oy += 8 * math.sin(t * math.pi * 2)
                rot += 2.5 * math.sin(t * math.pi * 2)
        elif not self.dragging and not self.roam_anim and not self.dozing:
            if self.is_texture:
                breathe = math.sin(now * 2.2)
                sy *= 1 + 0.012 * breathe
                sx *= 1 - 0.006 * breathe
                oy += 2.0 * breathe
        if self.dozing and self.is_texture:
            breathe = math.sin(now * 1.4)
            sy *= 1 + 0.018 * breathe
            rot += 2.0 * math.sin(now * 0.8)
        if self.roam_anim:
            oy -= self.roam_anim.get("hop", 0.0)

        # 腾空时在脚下补一块会缩小的地面影子，跳起来更有落地感
        lift = max(0.0, -oy)
        if lift > 4 and not spin_center:
            sw = 110 * (1 - min(0.35, lift / 240.0))
            p.save()
            p.setPen(Qt.NoPen)
            p.setOpacity(max(0.10, 0.28 - lift / 550.0))
            p.setBrush(QColor(120, 96, 118))
            p.drawEllipse(QPoint(int(cx), int(base_y - 8)), int(sw / 2), 9)
            p.restore()

        p.save()
        if spin_center:
            p.translate(cx + ox, FRAME_TOP + pm.height() / 2.0 + oy)
            p.rotate(rot)
            p.scale(sx, sy)
            p.drawPixmap(-pm.width() // 2, -pm.height() // 2, pm)
        else:
            p.translate(cx + ox, base_y + oy)
            p.rotate(rot)
            p.scale(sx, sy)
            p.drawPixmap(-pm.width() // 2, -pm.height(), pm)
        p.restore()

        # 小饼干：从右下递到嘴边，一口一口咬掉，带碎屑
        if self.cookie_frames and now < self.cookie_until:
            age = now - self.cookie_start
            pin = min(1.0, max(0.0, age / 0.45))
            eo = 1 - (1 - pin) ** 3
            sx0, sy0 = cx + 134, FRAME_TOP + 322
            sx1, sy1 = cx + 44, FRAME_TOP + 246
            cxp = sx0 + (sx1 - sx0) * eo
            cyp = sy0 + (sy1 - sy0) * eo - 24 * math.sin(math.pi * eo)
            stage = 0
            for bt in (0.85, 1.55, 2.25):
                if age >= bt:
                    stage += 1
            stage = min(stage, len(self.cookie_frames) - 1)
            cscale = 1.0
            calpha = 1.0
            crot = -12 + 4 * math.sin(age * 9) * (0.6 if age > 0.8 else 0.25)
            for bt in (0.85, 1.55, 2.25):
                dt = age - bt
                if 0 <= dt < 0.18:
                    cyp -= 5 * math.sin(dt / 0.18 * math.pi)
            if age > 2.8:
                k = min(1.0, (age - 2.8) / 0.35)
                cscale = 1 - 0.55 * k
                calpha = 1 - k
                cyp -= 10 * k
            cp = self.cookie_frames[stage]
            p.save()
            p.setOpacity(max(0.0, calpha))
            p.translate(cxp, cyp)
            p.rotate(crot)
            p.scale(cscale, cscale)
            p.drawPixmap(-cp.width() // 2, -cp.height() // 2, cp)
            p.restore()

        # 主动递小饼干：举在右手边轻轻晃，点一下桌宠就开吃
        if (self.offer_until and now < self.offer_until and self.cookie_frames
                and not (now < self.cookie_until)):
            age = now - self.offer_start
            bob = 4 * math.sin(age * 4.6)
            cp = self.cookie_frames[0]
            p.save()
            p.translate(cx + 104, FRAME_TOP + 292 + bob)
            p.rotate(-8 + 5 * math.sin(age * 3.8))
            p.drawPixmap(-cp.width() // 2, -cp.height() // 2, cp)
            p.restore()

        for pt in self.particles:
            pix = self.particle_pix.get(pt.kind)
            if pix is None:
                continue
            alpha = max(0.0, min(1.0, pt.life / pt.max_life))
            alpha = min(1.0, alpha * 1.6)
            p.save()
            p.setOpacity(alpha)
            p.translate(pt.x, pt.y)
            p.rotate(pt.rot)
            p.scale(pt.scale, pt.scale)
            p.drawPixmap(-pix.width() // 2, -pix.height() // 2, pix)
            p.restore()

        p.restore()
        if self.bubble_text:
            now = time.time()
            remain = self.bubble_until - now
            age = now - self.bubble_start
            fade = max(0.0, min(1.0, remain / 0.35))
            bpm = self.bubble_pixmap(self.bubble_text)
            if not bpm.isNull():
                t_in = max(0.0, min(1.0, age / 0.22))
                c1 = 1.70158
                c3 = c1 + 1.0
                e = 1.0 + c3 * (t_in - 1.0) ** 3 + c1 * (t_in - 1.0) ** 2
                pop = 0.76 + 0.24 * e
                p.save()
                p.setOpacity(fade * min(1.0, age / 0.08 + 0.35))
                p.translate(self.width() / 2.0, 2 + bpm.height() / 2.0)
                p.scale(pop, pop)
                p.drawPixmap(-bpm.width() // 2, -bpm.height() // 2, bpm)
                p.restore()

    def refresh_bubble_layout(self):
        """气泡用固定字号；体型缩小时临时把窗口向外扩一点，保证气泡完整清楚不遮挡桌宠。"""
        if not hasattr(self, "logical"):
            return
        scale = getattr(self, "scale_pct", 100) / 100.0
        pet_w = round(WIN_W * scale)
        pet_h = round(WIN_H * scale)
        now = time.time()
        active = bool(self.bubble_text) and now <= self.bubble_until
        win_w, win_h = pet_w, pet_h
        if active:
            bpm = self.bubble_pixmap(self.bubble_text)
            if not bpm.isNull():
                bw, bh = bpm.width(), bpm.height()
                win_w = max(pet_w, bw + 4)
                scaled_margin = round(FRAME_TOP * scale)
                overlap = round(34 * scale)
                pet_frame_top = max(scaled_margin, 2 + bh - overlap)
                extra_top = max(0, pet_frame_top - scaled_margin)
                win_h = pet_h + extra_top
        if win_w == self.width() and win_h == self.height():
            self.update()
            return
        if not active and getattr(self, "dragging", False):
            return
        anchor_x = self.x() + self.width() // 2
        anchor_bottom = self.y() + self.height()
        nx = anchor_x - win_w // 2
        ny = anchor_bottom - win_h
        screen = self.screen() or QApplication.primaryScreen()
        if screen is not None:
            geo = screen.availableGeometry()
            nx = max(geo.left(), min(nx, geo.right() + 1 - win_w))
            ny = max(geo.top(), min(ny, geo.bottom() + 1 - win_h))
        self.setFixedSize(win_w, win_h)
        self.move(nx, ny)
        self.update()

    def bubble_pixmap(self, text):
        key = (self.theme_key, text)
        if key in self.bubble_cache:
            return self.bubble_cache[key]
        try:
            pm = self.render_bubble(text)
        except Exception:
            pm = QPixmap()
        if pm.isNull() and self.bubble_files:
            fn = self.bubble_files.get(text) or self.bubble_files.get("……")
            path = os.path.join(BUBBLES, self.theme_key, fn) if fn else ""
            pm = QPixmap(path) if path and os.path.exists(path) else QPixmap()
        self.bubble_cache[key] = pm
        return pm

    def render_bubble(self, text):
        """柔和云朵感气泡：白到浅色渐变、细彩边、轻阴影，高分辨率画完再缩小。"""
        from PIL import ImageFilter

        th = BUBBLE_THEME.get(getattr(self, "theme_key", "base"), BUBBLE_THEME["base"])
        ss = 2
        raw = str(text).strip() or "……"
        # 长句自动用稍小字号并加宽气泡，避免多行气泡往下盖住兔耳朵或礼帽
        wide = len(raw) > 11 or getattr(self, "theme_key", "base") in ("rabbit", "hat")
        font = cjk_font((19 if wide else 21) * ss)
        tmp = ImageDraw.Draw(Image.new("RGBA", (10, 10)))
        max_text_w = (316 if getattr(self, "theme_key", "base") in ("rabbit", "hat") else 300) * ss

        def w_of(s):
            try:
                bb = tmp.textbbox((0, 0), s, font=font)
                return bb[2] - bb[0]
            except Exception:
                return len(s) * 22 * ss

        parts = []
        cur = ""
        for ch in raw:
            if w_of(cur + ch) <= max_text_w or not cur:
                cur += ch
            else:
                parts.append(cur)
                cur = ch
        if cur:
            parts.append(cur)
        parts = parts[:8] or ["……"]
        # 最后一行只剩一两个字时，从上一行借几个字，避免“包。”这种孤单的小尾巴
        if len(parts) >= 2 and len(parts[-1]) <= 2 and len(parts[-2]) > 4:
            k = 2 if len(parts[-1]) == 1 else 1
            parts[-1] = parts[-2][-k:] + parts[-1]
            parts[-2] = parts[-2][:-k]
        widths = [w_of(ln) for ln in parts]
        line_h = (26 if wide else 30) * ss
        pad_x, pad_y = (18 if wide else 20) * ss, (10 if wide else 14) * ss
        bw = max(104 * ss, max(widths) + pad_x * 2)
        bh = pad_y * 2 + line_h * len(parts) + 4 * ss
        margin = (12 if wide else 16) * ss
        top_m = (4 if wide else 10) * ss
        tail_h = (12 if wide else 15) * ss
        W = int(bw + margin * 2)
        H = int(top_m + bh + tail_h + (6 if wide else 13) * ss)
        x0, y0 = int(margin), int(top_m)
        x1, y1 = int(margin + bw), int(top_m + bh)
        cx = W // 2
        r = 22 * ss

        # 气泡整体轮廓（圆角矩形 + 小尾巴）
        mask = Image.new("L", (W, H), 0)
        md = ImageDraw.Draw(mask)
        md.rounded_rectangle([x0, y0, x1, y1], radius=r, fill=255)
        tail = [(cx - 12 * ss, y1 - 2 * ss), (cx, y1 + tail_h), (cx + 13 * ss, y1 - 2 * ss)]
        md.polygon(tail, fill=255)

        img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        # 淡淡的投影
        shadow = Image.new("RGBA", (W, H), (92, 76, 92, 0))
        sh_alpha = mask.filter(ImageFilter.GaussianBlur(6 * ss)).point(lambda v: int(v * 0.24))
        shadow.putalpha(sh_alpha)
        img.alpha_composite(shadow, (0, 4 * ss))

        # 纵向柔和渐变填充
        grad = Image.new("RGB", (1, H))
        c_top = th["fill"][:3]
        c_bot = th["fill2"][:3]
        gd = ImageDraw.Draw(grad)
        for y in range(H):
            t = min(1.0, max(0.0, (y - y0) / max(1.0, bh + tail_h)))
            ease = t * t * (3 - 2 * t)
            gd.point((0, y), fill=tuple(int(c_top[i] * (1 - ease) + c_bot[i] * ease) for i in range(3)))
        grad = grad.resize((W, H))
        layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        layer.paste(grad, (0, 0))
        layer.putalpha(mask)
        img.alpha_composite(layer)

        d = ImageDraw.Draw(img, "RGBA")
        # 顶部一条柔亮高光
        d.line([(x0 + 22 * ss, y0 + 7 * ss), (x1 - 22 * ss, y0 + 7 * ss)], fill=(255, 255, 255, 150), width=2 * ss)
        # 细彩边
        line_w = 2 * ss
        d.rounded_rectangle([x0, y0, x1, y1], radius=r, outline=th["line"], width=line_w)
        d.line([(cx - 12 * ss, y1), (cx, y1 + tail_h), (cx + 13 * ss, y1)], fill=th["line"], width=line_w, joint="curve")
        # 盖住尾巴根部的横向描边
        seam_col = tuple(int(c_top[i] * 0.5 + c_bot[i] * 0.5) for i in range(3)) + (255,)
        d.rectangle([cx - 10 * ss, y1 - line_w, cx + 10 * ss, y1 + line_w - 1], fill=seam_col)

        # 文字
        ty = y0 + pad_y + 1 * ss
        for ln, tw in zip(parts, widths):
            d.text(((W - tw) / 2.0, ty), ln, font=font, fill=th["text"])
            ty += line_h
        img = img.resize((max(1, W // ss), max(1, H // ss)), Image.LANCZOS)
        buf = io.BytesIO()
        img.save(buf, format="PNG")
        pm = QPixmap()
        pm.loadFromData(buf.getvalue(), "PNG")
        return pm

    # ---------- interaction ----------

    def snap_to_edge(self):
        """松手后如果靠近屏幕边缘或任务栏，就轻轻坐上去。"""
        screen = self.screen() or QApplication.primaryScreen()
        if screen is None:
            return
        geo = screen.availableGeometry()
        scale = getattr(self, "scale_pct", 100) / 100.0
        pet_w = round(WIN_W * scale)
        pet_h = round(WIN_H * scale)
        off_x = (self.width() - pet_w) // 2
        off_y = self.height() - pet_h
        pm = self.current_frame()
        if pm.isNull() or pm.width() <= 0:
            return
        img_left = self.x() + off_x + ((WIN_W - pm.width()) / 2.0) * scale
        img_right = img_left + pm.width() * scale
        img_top = self.y() + off_y + FRAME_TOP * scale
        img_bottom = self.y() + off_y + (FRAME_TOP + FRAME_H) * scale
        thr = 38.0 * max(0.75, scale)
        x = float(self.x())
        y = float(self.y())
        if abs(img_left - geo.left()) < thr:
            x = geo.left() - off_x - ((WIN_W - pm.width()) / 2.0) * scale
        elif abs(geo.right() + 1 - img_right) < thr:
            x = geo.right() + 1 - pm.width() * scale - off_x - ((WIN_W - pm.width()) / 2.0) * scale
        if abs(img_top - geo.top()) < thr:
            y = geo.top() - off_y - FRAME_TOP * scale
        elif abs(geo.bottom() + 1 - img_bottom) < thr:
            y = geo.bottom() + 1 - off_y - (FRAME_TOP + FRAME_H) * scale
        nx, ny = int(round(x)), int(round(y))
        if nx != self.x() or ny != self.y():
            self.move(nx, ny)

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            self.roam_anim = None
            self.dragging = True
            self.moved = False
            self.press_global = event.globalPos()
            self.last_drag_x = event.globalPos().x()
            self.drag_offset = event.globalPos() - self.frameGeometry().topLeft()
            event.accept()

    def mouseMoveEvent(self, event):
        if self.dragging and (event.buttons() & Qt.LeftButton):
            if (event.globalPos() - self.press_global).manhattanLength() > 4:
                self.moved = True
            dx = event.globalPos().x() - self.last_drag_x
            self.last_drag_x = event.globalPos().x()
            self.tilt_target = max(-14.0, min(14.0, -dx * 1.9))
            self.move(event.globalPos() - self.drag_offset)
            event.accept()

    def mouseReleaseEvent(self, event):
        if event.button() == Qt.LeftButton and self.dragging:
            self.dragging = False
            if not self.moved:
                # 正好接着它递来的小饼干，就开吃；否则正常互动
                if self.offer_until and time.time() < self.offer_until:
                    self.feed_cookie()
                else:
                    # 不再等 230ms 双击判定，松手立即出动作；双击会切到摸头。
                    self.next_click_action()
            else:
                self.snap_to_edge()
            event.accept()
            self.refresh_bubble_layout()

    def mouseDoubleClickEvent(self, event):
        if event.button() == Qt.LeftButton:
            self.dragging = False
            self.set_mood("happy", 90)
            self.start_action("pat", bubble=self.lines.next_pat_line(), user=True)
            event.accept()

    def contextMenuEvent(self, event):
        menu = QMenu(self)
        menu.setStyleSheet(
            "QMenu { background: #fffdfb; border: 1px solid #e6dfe8; border-radius: 10px; padding: 6px; }"
            "QMenu::item { padding: 7px 22px; border-radius: 6px; color: #3f374a; }"
            "QMenu::item:selected { background: #f3e8f1; }"
        )

        home_act = menu.addAction("蛋蛋黑的小窝")
        home_act.triggered.connect(self.open_home)
        menu.addSeparator()

        actions_menu = menu.addMenu("做个动作")
        for key, label, _ in ACTIONS:
            act = QAction(label, self)
            act.triggered.connect(lambda checked=False, k=key: self.menu_action(k))
            actions_menu.addAction(act)
        actions_menu.addSeparator()
        for key, label, _ in MICRO_ACTIONS:
            act = QAction(label, self)
            act.triggered.connect(lambda checked=False, k=key: self.menu_action(k))
            actions_menu.addAction(act)

        self.offline_menu(menu)
        dress_act = menu.addAction("换装")
        dress_act.triggered.connect(self.random_skin)

        feed_act = menu.addAction("喂块小饼干")
        feed_act.triggered.connect(self.feed_cookie)

        focus_act = menu.addAction(self.focus_text())
        focus_act.triggered.connect(self.toggle_focus)

        menu.addSeparator()
        quiet_act = menu.addAction("安静模式（暂停主动互动）")
        quiet_act.setCheckable(True)
        quiet_act.setChecked(self.quiet)
        quiet_act.triggered.connect(self.toggle_quiet)

        roam_act = menu.addAction("蹦跳巡游")
        roam_act.setCheckable(True)
        roam_act.setChecked(self.roam)
        roam_act.triggered.connect(self.toggle_roam)

        chat_act = menu.addAction("主动冒泡")
        chat_act.setCheckable(True)
        chat_act.setChecked(self.chatter)
        chat_act.triggered.connect(self.toggle_chatter)

        dress_act = menu.addAction("自动换装 · 每分钟")
        dress_act.setCheckable(True)
        dress_act.setChecked(self.auto_dress)
        dress_act.triggered.connect(self.toggle_auto_dress)

        top_act = menu.addAction("始终置顶")
        top_act.setCheckable(True)
        top_act.setChecked(bool(self.windowFlags() & Qt.WindowStaysOnTopHint))
        top_act.triggered.connect(self.toggle_top)

        menu.addSeparator()
        quit_act = menu.addAction("退出")
        quit_act.triggered.connect(QApplication.quit)
        menu.exec_(event.globalPos())

    def menu_action(self, key):
        meta = ACTION_BY_NAME.get(key)
        bubble = meta[2] if meta else None
        if key == "doze":
            self.mark_user()
            self.enter_doze()
        else:
            self.start_action(key, bubble=bubble, user=True)

    def random_skin(self):
        choices = [i for i in range(len(SKINS)) if i != self.skin_idx]
        if choices:
            self.set_skin(random.choice(choices))

    def set_skin(self, idx, by_auto=False):
        if not (0 <= idx < len(SKINS)):
            return
        if self.skin_loading:
            return
        if idx == self.skin_idx and not by_auto:
            return
        if not by_auto:
            self.next_dress_time=time.time()+60
            self.mark_user()
            self.state.pick_skin(idx)
        self.state.set("skin", idx)
        self.action_active = False
        self.action_name = None
        self.action_dynamic = False
        self.action_idx = 0
        self.dozing = False
        self.roam_anim = None
        self._switch_token += 1
        tok = self._switch_token
        self.prefetching.clear()
        key = SKINS[idx][1]
        self._pending_say = None if by_auto else self.lines.next_dress_line(SKINS[idx][0])
        if key.startswith("look"):
            # 纯贴图款只有一张图，直接切，不用等
            self.skin_loading = False
            self.skin_idx = idx
            self.load_skin_frames(key)
            self.idle_idx = 0
            self.update()
            if self._pending_say:
                self.say(self._pending_say)
                self._pending_say = None
            self.skinSwitched.emit(idx)
            return
        # Live 2D 款：后台线程先把待机帧解码好，界面不冻结
        folder = os.path.join(FRAMES, key)
        if not os.path.isdir(folder):
            return
        self.skin_loading = True
        th = ClipPreloader(key, folder, ["idle", "act_wave", "act_pat", "act_heart"], FRAME_H)
        th.ready.connect(lambda k, prefix, imgs, tok=tok, idx=idx: self._on_skin_clip(tok, idx, k, prefix, imgs))
        th.finished.connect(lambda t=th: self.loaders.remove(t) if t in self.loaders else None)
        self.loaders.append(th)
        th.start()

    def _on_skin_clip(self, tok, idx, key, prefix, images):
        if tok != self._switch_token:
            return
        if prefix == "idle":
            self.skin_loading = False
            self.skin_idx = idx
            self.skin_key = key
            self.is_texture = False
            self.theme_key = key
            self.skin_dir = os.path.join(FRAMES, key)
            self.clip_cache = OrderedDict()
            frames = [QPixmap.fromImage(img) for img in images]
            self.clip_cache["idle"] = frames
            self.idle_frames = frames
            self.idle_idx = 0
            self.action_active = False
            self.action_name = None
            self.action_dynamic = False
            self.action_idx = 0
            self.dozing = self.dozing and idle()>DOZE_AFTER
            self.roam_anim = None
            self.load_bubbles()
            zzz_key = THEMES[self.theme_key]["zzz"]
            self.load_particle("zzz", f"{zzz_key}.png", 34)
            if getattr(self, "_pending_say", None):
                self.say(self._pending_say)
                self._pending_say = None
            self.skinSwitched.emit(idx)
            self.update()
        elif key == self.skin_key and prefix not in self.clip_cache:
            self.clip_cache[prefix] = [QPixmap.fromImage(img) for img in images]
            while len(self.clip_cache) > CACHE_MAX:
                victim = None
                for k in list(self.clip_cache.keys()):
                    if k not in PROTECTED_CLIPS:
                        victim = k
                        break
                if victim is None:
                    break
                del self.clip_cache[victim]

    def open_home(self):
        try:
            if self.home_window is not None:
                self.home_window.show()
                self.home_window.raise_()
                self.home_window.activateWindow()
                self.home_window.refresh()
                return
            from home_window import HomeWindow
            # 不把桌宠当作小窝的父窗口，关小窝时不会连带影响桌宠
            self.home_window = HomeWindow(self)
            self.home_window.show()
            self.home_window.raise_()
        except Exception as exc:
            self.say("小窝打开失败：" + str(exc)[:12], 3.0)

    def toggle_quiet(self, checked):
        self.quiet = bool(checked)
        self.state.set("quiet", self.quiet)
        if not self.quiet:
            self.mark_user()

    def toggle_roam(self, checked):
        self.roam = bool(checked)
        self.state.set("roam", self.roam)
        if not self.roam:
            self.roam_anim = None

    def toggle_chatter(self, checked):
        self.chatter = bool(checked)
        self.state.set("chatter", self.chatter)

    def toggle_auto_dress(self, checked):
        self.auto_dress = bool(checked)
        self.state.set("auto_dress", self.auto_dress)
        if self.auto_dress:
            self.next_dress_time = time.time() + 60.0

    def toggle_top(self, checked):
        self.state.set("topmost", bool(checked))
        self.setWindowFlag(Qt.WindowStaysOnTopHint, checked)
        self.show()

    def shutdown(self):
        self.offline_timer.stop()
        self.stop_loaders()


def main():
    QApplication.setAttribute(Qt.AA_EnableHighDpiScaling, True)
    QApplication.setAttribute(Qt.AA_UseHighDpiPixmaps, True)
    app = QApplication(sys.argv)
    import ctypes
    dll=ctypes.WinDLL("kernel32",use_last_error=True)
    dll.CreateMutexW.restype=ctypes.c_void_p
    guard=dll.CreateMutexW(None,False,"Local\\Dandanhei2DOffline")
    if ctypes.get_last_error()==183:return
    app.setQuitOnLastWindowClosed(False)  # 关小窝或任何窗口都不许把桌宠一起带走
    pet = PetWindow()
    pet.show()
    app.aboutToQuit.connect(pet.shutdown)

    shot_path = None
    shot_action = "jump"
    for i, a in enumerate(sys.argv):
        if a == "--shot" and i + 1 < len(sys.argv):
            shot_path = sys.argv[i + 1]
        elif a.startswith("--shot="):
            shot_path = a.split("=", 1)[1]
        elif a.startswith("--action="):
            shot_action = a.split("=", 1)[1]

    if shot_path:
        pet.shot_mode = True
        def do_shot():
            if shot_action == "doze":
                pet.enter_doze()
            else:
                meta = ACTION_BY_NAME.get(shot_action)
                pet.start_action(shot_action, bubble=meta[2] if meta else None, user=True)
            QTimer.singleShot(360, lambda: (pet.grab().save(shot_path), app.quit()))
        QTimer.singleShot(220, do_shot)

    if "--selftest" in sys.argv:
        QTimer.singleShot(900, app.quit)
        QTimer.singleShot(350, lambda: pet.start_action("heart", bubble="……", user=True))

    sys.exit(app.exec_())


if __name__ == "__main__":
    main()