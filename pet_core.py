import os
import json
import random
import time
import datetime


class LineBook:
    """台词本：公开版已移除全部台词，可在 data/lines.txt 自行补充。"""

    CHAIN_3 = ["……"]
    CHAIN_5 = ["……"]
    CHAIN_10 = ["……"]
    DRESS_LINES = ["……"]
    DRESS_BY_SKIN = {
        "基础毛衣款": ["……"],
        "兔耳款": ["……"],
        "礼帽款": ["……"],
        "蓝白 0123": ["……"],
        "兔耳围裙": ["……"],
        "开心出发": ["……"],
        "小芽破壳": ["……"],
        "毛线帽": ["……"],
        "海岛花花": ["……"],
        "小熊帽": ["……"],
        "长耳朵": ["……"],
        "鸭舌帽": ["……"],
        "气鼓鼓": ["……"],
        "倒立探头": ["……"],
        "举高高": ["……"],
        "认真盯住": ["……"],
        "开心比耶": ["……"],
    }
    PAT_LINES = ["……"]
    FEED = ["……"]
    FOCUS_START = ["……"]
    FOCUS_DONE = ["……"]
    FOCUS_CANCEL = ["……"]
    SLACK = ["……"]
    PRIZE = ["……"]
    FOCUS_BUSY = ["……"]
    APP = {
        "pycharm": "……",
        "pycharm64": "……",
        "code": "……",
        "obsidian": "……",
        "sumatrapdf": "……",
        "acrord32": "……",
        "acrobat": "……",
        "foxitpdfreader": "……",
        "codex": "……",
        "winword": "……",
        "wps": "……",
        "powerpnt": "……",
    }

    def __init__(self, data_dir):
        self.lines = []
        self.deck = []
        self.cursor = 0
        self.last = None
        try:
            with open(os.path.join(data_dir, "lines.txt"), "r", encoding="utf-8") as fp:
                self.lines = [x.strip() for x in fp if x.strip()]
        except Exception:
            self.lines = []
        self.special = {}
        try:
            with open(os.path.join(data_dir, "special_days.txt"), "r", encoding="utf-8") as fp:
                for raw in fp:
                    if "|" in raw:
                        k, v = raw.strip().split("|", 1)
                        self.special[k.strip()] = v.strip()
        except Exception:
            pass
        self.memories = []
        try:
            with open(os.path.join(data_dir, "memories.txt"), "r", encoding="utf-8") as fp:
                for raw in fp:
                    if "|" in raw:
                        t, b = raw.strip().split("|", 1)
                        self.memories.append((t.strip(), b.strip()))
        except Exception:
            pass
        self.shuffle_deck()

    def shuffle_deck(self):
        self.deck = list(self.lines)
        random.shuffle(self.deck)
        if len(self.deck) > 1 and self.deck[0] == self.last:
            self.deck[0], self.deck[1] = self.deck[1], self.deck[0]
        self.cursor = 0

    def next_pat_line(self):
        pool = [x for x in self.PAT_LINES if x != getattr(self, "last_pat", None)] or self.PAT_LINES
        line = random.choice(pool)
        self.last_pat = line
        return line

    def next_dress_line(self, skin_name=None):
        specific = self.DRESS_BY_SKIN.get(skin_name or "", [])
        # 多数时候说和当前这套衣服有关的句子，偶尔说通用换装句
        pool = specific if specific and random.random() < 0.62 else list(self.DRESS_LINES)
        pool = [x for x in pool if x != getattr(self, "last_dress", None)] or pool
        line = random.choice(pool)
        self.last_dress = line
        return line

    def next_line(self):
        if not self.lines:
            return "……"
        if self.cursor >= len(self.deck):
            self.shuffle_deck()
        line = self.deck[self.cursor]
        self.cursor += 1
        self.last = line
        return line

    def special_today(self):
        today = datetime.date.today()
        for k in (today.strftime("%Y-%m-%d"), today.strftime("%m-%d")):
            if k in self.special:
                return self.special[k]
        return None


class LifeState:
    """相伴天数、摸摸、投喂、专注等数据，存在 exe 旁边。"""

    def __init__(self, path):
        self.path = path
        self.data = {
            "first_day": datetime.date.today().isoformat(),
            "last_day": datetime.date.today().isoformat(),
            "days": 1,
            "touches": 0,
            "feeds": 0,
            "studies": 0,
            "visits": 0,
            "last_touch": "",
            "last_gift": "",
            "picks": [0, 0, 0],
            "quiet": False,
            "roam": True,
            "chatter": True,
            "auto_dress": False,
            "topmost": True,
            "sound": False,
        }
        self.load()

    def load(self):
        try:
            with open(self.path, "r", encoding="utf-8") as fp:
                loaded = json.load(fp)
            if isinstance(loaded, dict):
                self.data.update(loaded)
        except Exception:
            pass
        self.day_roll()

    def save(self):
        try:
            folder = os.path.dirname(self.path)
            if folder:
                os.makedirs(folder, exist_ok=True)
            tmp = self.path + ".tmp"
            with open(tmp, "w", encoding="utf-8") as fp:
                json.dump(self.data, fp, ensure_ascii=False, indent=2)
            os.replace(tmp, self.path)
        except Exception:
            pass

    def day_roll(self):
        today = datetime.date.today().isoformat()
        if self.data.get("last_day") != today:
            self.data["last_day"] = today
            self.data["days"] = int(self.data.get("days", 1)) + 1
            self.data["visits"] = 0
            self.save()

    def touch(self):
        now = datetime.datetime.now()
        self.data["touches"] = int(self.data.get("touches", 0)) + 1
        self.data["visits"] = int(self.data.get("visits", 0)) + 1
        self.data["last_touch"] = now.strftime("%Y-%m-%d %H:%M")
        self.save()
        return self.data["visits"], self.data["touches"]

    def feed(self):
        self.data["feeds"] = int(self.data.get("feeds", 0)) + 1
        self.save()
        return self.data["feeds"]

    def study_done(self):
        self.data["studies"] = int(self.data.get("studies", 0)) + 1
        self.save()
        return self.data["studies"]

    def pick_skin(self, idx):
        picks = self.data.get("picks") or [0, 0, 0]
        # 现在一共 3 套 Live 2D + 14 套纯贴图，记录次数要够长
        while len(picks) <= idx:
            picks.append(0)
        picks[idx] = int(picks[idx]) + 1
        self.data["picks"] = picks
        self.save()

    def set(self, key, value):
        self.data[key] = value
        self.save()

    def get(self, key, default=None):
        return self.data.get(key, default)