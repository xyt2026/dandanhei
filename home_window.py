import os
import sys
import math

from PyQt5.QtCore import Qt, QTimer, QSize
from PyQt5.QtGui import QPainter, QPixmap, QColor, QIcon
from PyQt5.QtWidgets import (
    QWidget, QLabel, QVBoxLayout, QHBoxLayout, QPushButton, QToolButton, QTabWidget,
    QScrollArea, QGridLayout, QFrame,
)

if getattr(sys, "frozen", False):
    _BASE = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(sys.executable)))
else:
    _BASE = os.path.dirname(os.path.abspath(__file__))
_ASSETS = os.path.join(_BASE, "assets")

LIVE_SKINS = [("基础毛衣款", "base"), ("兔耳款", "rabbit"), ("礼帽款", "hat")]
TEXTURE_SKINS = [
    ("蓝白 0123", "look0"), ("兔耳围裙", "look1"), ("开心出发", "look2"),
    ("小芽破壳", "look3"), ("毛线帽", "look4"), ("海岛花花", "look5"),
    ("小熊帽", "look6"), ("长耳朵", "look7"), ("鸭舌帽", "look8"),
    ("气鼓鼓", "look9"), ("倒立探头", "look10"), ("举高高", "look11"),
    ("认真盯住", "look12"), ("开心比耶", "look13"),
]
MUSE_SKIN = [("蛋仔蛋蛋黑", "muse")]
SKINS = LIVE_SKINS + TEXTURE_SKINS + MUSE_SKIN


class PetStage(QWidget):
    """小窝里的 2D 小舞台：Live 2D 用原立绘，贴图款用原版贴图，一律不用 3D。"""

    def __init__(self, pet, parent=None):
        super().__init__(parent)
        self.pet = pet
        self.setMinimumSize(250, 270)
        self.t = 0.0
        self.timer = QTimer(self)
        self.timer.timeout.connect(self._step)
        self.timer.start(40)

    def _step(self):
        self.t += 0.06
        self.update()

    def _pixmap(self):
        key = self.pet.skin_key
        if key.startswith("look"):
            pm = QPixmap(os.path.join(_ASSETS, "textures", key + ".png"))
            if not pm.isNull():
                return pm.scaledToHeight(222, Qt.SmoothTransformation)
            return QPixmap()
        pm = QPixmap(os.path.join(_ASSETS, key + ".png"))
        if pm.isNull():
            pm = QPixmap(os.path.join(_ASSETS, "base.png"))
        if not pm.isNull():
            return pm.scaledToHeight(215, Qt.SmoothTransformation)
        return QPixmap()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing, True)
        p.setRenderHint(QPainter.SmoothPixmapTransform, True)
        w, h = self.width(), self.height()
        cx = w / 2.0
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(255, 244, 248))
        r = min(w, h) * 0.42
        p.drawEllipse(int(cx - r), int(h / 2 - r + 4), int(r * 2), int(r * 2))
        p.setBrush(QColor(255, 251, 253))
        p.drawEllipse(int(cx - r * 0.78), int(h / 2 - r * 0.78 + 4), int(r * 1.56), int(r * 1.56))
        p.setBrush(QColor(180, 160, 178, 46))
        p.drawEllipse(int(cx - 62), int(h - 34), 124, 18)
        pm = self._pixmap()
        if not pm.isNull():
            bob = math.sin(self.t) * 4.0
            p.drawPixmap(int(cx - pm.width() / 2), int(h - pm.height() - 26 + bob), pm)


class StatChip(QFrame):
    def __init__(self, title, parent=None):
        super().__init__(parent)
        self.setStyleSheet(
            "QFrame { background: #fffaf7; border: 1px solid #f3e6ec; border-radius: 16px; }"
        )
        lay = QVBoxLayout(self)
        lay.setContentsMargins(14, 9, 14, 9)
        lay.setSpacing(2)
        self.value = QLabel("0")
        self.value.setStyleSheet("border: none; color: #e8759a; font-size: 21px; font-weight: 700;")
        self.value.setAlignment(Qt.AlignCenter)
        cap = QLabel(title)
        cap.setStyleSheet("border: none; color: #9a8792; font-size: 12px;")
        cap.setAlignment(Qt.AlignCenter)
        lay.addWidget(self.value)
        lay.addWidget(cap)

    def set_value(self, text):
        self.value.setText(str(text))


class HomeWindow(QWidget):
    def __init__(self, pet, parent=None):
        super().__init__(parent)
        self.pet = pet
        self.setWindowTitle("蛋蛋黑的小窝")
        self.setWindowFlags(Qt.Window | Qt.WindowStaysOnTopHint)
        self.setAttribute(Qt.WA_DeleteOnClose, False)
        self.setFixedSize(680, 570)
        self.setStyleSheet(
            "QWidget { font-family: 'Microsoft YaHei', 'Microsoft YaHei UI', sans-serif; color: #4a3c46; }"
            "QWidget#root { background: #fffdfb; border: 1px solid #f0e2e8; border-radius: 22px; }"
            "QLabel#title { font-size: 20px; font-weight: 700; color: #4a3c46; }"
            "QLabel#sub { font-size: 12px; color: #a08e98; }"
            "QPushButton { background: #fff3f7; border: 1px solid #f3d9e5; border-radius: 14px; padding: 9px 14px; color: #b04d75; font-size: 13px; }"
            "QPushButton:hover { background: #ffe7f0; }"
            "QPushButton:disabled { color: #cbbcc4; background: #fbf3f6; }"
            "QPushButton#close { background: transparent; border: none; font-size: 18px; color: #9a8792; padding: 2px 10px; }"
            "QPushButton#close:hover { color: #d65f89; }"
            "QTabWidget::pane { border: none; background: transparent; }"
            "QTabBar::tab { background: transparent; color: #a08e98; padding: 8px 18px; border-radius: 12px; font-size: 13px; margin-right: 4px; }"
            "QTabBar::tab:selected { background: #fff0f5; color: #c2537c; font-weight: 600; }"
            "QScrollArea { border: none; background: transparent; }"
            "QScrollBar:vertical { width: 8px; background: transparent; }"
            "QScrollBar::handle:vertical { background: #f0d6e2; border-radius: 4px; min-height: 24px; }"
        )
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        root = QWidget(self)
        root.setObjectName("root")
        outer.addWidget(root)

        lay = QVBoxLayout(root)
        lay.setContentsMargins(22, 16, 22, 16)
        lay.setSpacing(10)

        header = QHBoxLayout()
        titles = QVBoxLayout()
        t1 = QLabel("蛋蛋黑的小窝")
        t1.setObjectName("title")
        t2 = QLabel("今天也在安安静静陪着你")
        t2.setObjectName("sub")
        titles.addWidget(t1)
        titles.addWidget(t2)
        header.addLayout(titles)
        header.addStretch(1)
        btn_close = QPushButton("×")
        btn_close.setObjectName("close")
        btn_close.setCursor(Qt.PointingHandCursor)
        btn_close.clicked.connect(self.close)
        header.addWidget(btn_close)
        lay.addLayout(header)

        self.tabs = QTabWidget()
        self.tabs.addTab(self.build_daily(), "日常")
        self.tabs.addTab(self.build_memories(), "回忆录")
        self.tabs.addTab(self.build_collection(), "收藏室")
        self.tabs.addTab(self.build_wardrobe(), "衣柜")
        self.tabs.addTab(self.build_settings(), "设置")
        lay.addWidget(self.tabs, 1)
        try:
            self.pet.skinSwitched.connect(self.on_skin_switched)
        except Exception:
            pass
        self.refresh()
        self.mood_timer = QTimer(self)
        self.mood_timer.timeout.connect(self.refresh_mood)
        self.mood_timer.start(800)

    def refresh_mood(self):
        if not hasattr(self, "mood_label"):
            return
        try:
            label = self.pet.mood_label()
        except Exception:
            label = "平静"
        self.mood_label.setText(f"现在的心情：{label}")

    # ---------- window lifecycle：关小窝只隐藏，绝不退出桌宠 ----------

    def closeEvent(self, event):
        event.ignore()
        self.hide()

    def showEvent(self, event):
        super().showEvent(event)
        self.stage.timer.start(40)
        self.refresh()

    def hideEvent(self, event):
        super().hideEvent(event)
        self.stage.timer.stop()

    # ---------- tabs ----------

    def build_daily(self):
        w = QWidget()
        lay = QVBoxLayout(w)
        lay.setContentsMargins(4, 6, 4, 4)
        lay.setSpacing(12)
        top = QHBoxLayout()
        top.setSpacing(16)
        self.stage = PetStage(self.pet)
        top.addWidget(self.stage, 1)

        side = QVBoxLayout()
        side.setSpacing(10)
        grid = QGridLayout()
        grid.setSpacing(10)
        self.chip_days = StatChip("陪伴天数")
        self.chip_touches = StatChip("被摸摸")
        self.chip_feeds = StatChip("喂小饼干")
        self.chip_studies = StatChip("一起专注")
        grid.addWidget(self.chip_days, 0, 0)
        grid.addWidget(self.chip_touches, 0, 1)
        grid.addWidget(self.chip_feeds, 1, 0)
        grid.addWidget(self.chip_studies, 1, 1)
        side.addLayout(grid)
        self.tip_label = QLabel("戳戳下面的按钮，陪它玩一会儿吧。")
        self.tip_label.setWordWrap(True)
        self.tip_label.setAlignment(Qt.AlignCenter)
        self.tip_label.setStyleSheet(
            "background: #fff6fa; border: 1px dashed #f0d4e0; border-radius: 14px; padding: 10px 8px; color: #8a6d7c; font-size: 12px;"
        )
        self.tip_label.setMinimumHeight(64)
        side.addWidget(self.tip_label)
        self.mood_label = QLabel("现在的心情：平静")
        self.mood_label.setAlignment(Qt.AlignCenter)
        self.mood_label.setStyleSheet("color: #b04d75; font-size: 12px; padding: 2px;")
        side.addWidget(self.mood_label)
        side.addStretch(1)
        top.addLayout(side, 1)
        lay.addLayout(top)

        btns = QHBoxLayout()
        btns.setSpacing(8)
        for text, fn in [
            ("喂块小饼干", self.on_feed),
            ("换件衣服", self.on_dress),
            ("摸摸头", self.on_pat),
            ("专注 25 分钟", self.on_focus),
        ]:
            b = QPushButton(text)
            b.setCursor(Qt.PointingHandCursor)
            b.clicked.connect(fn)
            if text == "换件衣服":
                self.dress_btn = b
            btns.addWidget(b)
        lay.addLayout(btns)
        return w

    def build_memories(self):
        w = QWidget()
        lay = QVBoxLayout(w)
        lay.setContentsMargins(4, 6, 4, 4)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        inner = QWidget()
        inner.setStyleSheet("background: transparent;")
        v = QVBoxLayout(inner)
        v.setContentsMargins(2, 2, 8, 2)
        v.setSpacing(10)
        memories = getattr(self.pet.lines, "memories", []) or []
        if not memories:
            empty = QLabel("暂无内容。")
            empty.setAlignment(Qt.AlignCenter)
            empty.setStyleSheet("color: #a08e98; padding: 40px;")
            v.addWidget(empty)
        for title, body in memories:
            card = QFrame()
            card.setStyleSheet(
                "QFrame { background: #fffaf7; border: 1px solid #f3e6ec; border-radius: 16px; }"
            )
            cl = QVBoxLayout(card)
            cl.setContentsMargins(16, 12, 16, 12)
            cl.setSpacing(4)
            tl = QLabel(title)
            tl.setStyleSheet("border: none; font-size: 14px; font-weight: 600; color: #c2537c;")
            bl = QLabel(body)
            bl.setWordWrap(True)
            bl.setStyleSheet("border: none; font-size: 13px; color: #6b5a64; line-height: 1.6;")
            cl.addWidget(tl)
            cl.addWidget(bl)
            v.addWidget(card)
        v.addStretch(1)
        scroll.setWidget(inner)
        lay.addWidget(scroll)
        return w

    def build_collection(self):
        w = QWidget()
        lay = QVBoxLayout(w)
        lay.setContentsMargins(4, 6, 4, 4)
        lay.setSpacing(10)
        title1 = QLabel("小饼干罐子")
        title1.setStyleSheet("font-size: 14px; font-weight: 600; color: #c2537c;")
        lay.addWidget(title1)
        row = QHBoxLayout()
        row.setSpacing(14)
        for i in range(4):
            path = os.path.join(_ASSETS, f"cookie_{i}.png")
            lab = QLabel()
            lab.setAlignment(Qt.AlignCenter)
            lab.setFixedSize(108, 108)
            lab.setStyleSheet("background: #fffaf7; border: 1px solid #f3e6ec; border-radius: 20px; padding: 8px;")
            pm = QPixmap(path)
            if not pm.isNull():
                lab.setPixmap(pm.scaled(76, 76, Qt.KeepAspectRatio, Qt.SmoothTransformation))
            lab.setToolTip(f"咬过 {i} 口的饼干")
            row.addWidget(lab)
        row.addStretch(1)
        lay.addLayout(row)
        note = QLabel("小饼干被咬一口就会少一块，碎屑也会掉下来。")
        note.setStyleSheet("color: #a08e98; font-size: 12px;")
        lay.addWidget(note)
        lay.addStretch(1)
        return w

    def build_wardrobe(self):
        w = QWidget()
        outer = QVBoxLayout(w)
        outer.setContentsMargins(0, 4, 0, 0)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        inner = QWidget()
        inner.setStyleSheet("background: transparent;")
        v = QVBoxLayout(inner)
        v.setContentsMargins(2, 2, 8, 6)
        v.setSpacing(8)

        self.skin_buttons = []
        t_live = QLabel("Live 2D 款 · 会做动作")
        t_live.setStyleSheet("font-size: 13px; font-weight: 600; color: #c2537c;")
        v.addWidget(t_live)
        g1 = QGridLayout()
        g1.setSpacing(8)
        for idx in range(len(LIVE_SKINS)):
            g1.addWidget(self._make_skin_button(idx), 0, idx)
        g1.addWidget(self._make_skin_button(len(SKINS) - 1), 0, len(LIVE_SKINS))
        g1.setColumnStretch(len(LIVE_SKINS) + 1, 1)
        v.addLayout(g1)

        t_tex = QLabel("纯贴图款 · 原版 14 套（点一下就能换）")
        t_tex.setStyleSheet("font-size: 13px; font-weight: 600; color: #c2537c; margin-top: 4px;")
        v.addWidget(t_tex)
        g2 = QGridLayout()
        g2.setSpacing(8)
        for j in range(len(TEXTURE_SKINS)):
            idx = len(LIVE_SKINS) + j
            g2.addWidget(self._make_skin_button(idx), j // 5, j % 5)
        v.addLayout(g2)
        v.addStretch(1)
        scroll.setWidget(inner)
        outer.addWidget(scroll)
        return w

    def _make_skin_button(self, idx):
        name, key = SKINS[idx]
        b = QToolButton()
        b.setText(name)
        b.setToolButtonStyle(Qt.ToolButtonTextUnderIcon)
        b.setCheckable(True)
        b.setCursor(Qt.PointingHandCursor)
        b.setFixedSize(114, 112)
        b.setIconSize(QSize(64, 64))
        b.setStyleSheet(
            "QToolButton { background: #fffaf7; border: 1px solid #f3e6ec; border-radius: 16px; padding: 6px 2px 4px 2px; font-size: 11px; color: #6b5a64; }"
            "QToolButton:hover { background: #fff1f7; border-color: #eab8cd; }"
            "QToolButton:checked { background: #fff0f5; border: 2px solid #e28bb0; color: #c2537c; font-weight: 600; }"
        )
        path = os.path.join(_ASSETS, "textures", key + ".png") if key.startswith("look") else os.path.join(_ASSETS, key + ".png")
        pm = QPixmap(path)
        if not pm.isNull():
            b.setIcon(QIcon(pm.scaled(64, 64, Qt.KeepAspectRatio, Qt.SmoothTransformation)))
        b.clicked.connect(lambda checked=False, i=idx: self.choose_skin(i))
        self.skin_buttons.append(b)
        return b

    def build_settings(self):
        w = QWidget()
        lay = QVBoxLayout(w)
        lay.setContentsMargins(8, 10, 8, 10)
        lay.setSpacing(10)
        intro = QLabel("这里管着蛋蛋黑平时的小习惯，点一下就能开关，马上生效。")
        intro.setWordWrap(True)
        intro.setStyleSheet("color: #8a6d7c; font-size: 13px;")
        lay.addWidget(intro)

        self.setting_buttons = []
        for key, label in [
            ("quiet", "安静模式：不主动做动作、不主动说话"),
            ("roam", "蹦跳巡游：偶尔在桌面上跳着走一走"),
            ("chatter", "主动冒泡：隔一会儿自己说一句话"),
            ("auto_dress", "自动换装：每分钟自己换一件衣服"),
            ("topmost", "始终显示在最前面"),
        ]:
            b = QPushButton(label)
            b.setCheckable(True)
            b.setCursor(Qt.PointingHandCursor)
            b.setChecked(bool(self.pet.state.get("topmost", True) if key == "topmost" else getattr(self.pet, key, False)))
            b.setStyleSheet(
                "QPushButton { text-align: left; background: #fffaf7; border: 1px solid #f3e6ec; padding: 11px 16px; color: #6b5a64; font-size: 13px; }"
                "QPushButton:checked { background: #fff0f5; border: 1px solid #eab8cd; color: #c2537c; font-weight: 600; }"
            )
            b.toggled.connect(lambda checked, k=key: self.on_setting(k, checked))
            b._setting_key = key
            self.setting_buttons.append(b)
            lay.addWidget(b)
        tip = QLabel("右键桌宠可调整体型、查看 Codex 状态。关闭小窝后桌宠继续运行。")
        tip.setWordWrap(True)
        tip.setStyleSheet("color: #a08e98; font-size: 12px; margin-top: 4px;")
        lay.addWidget(tip)
        lay.addStretch(1)
        return w

    def on_setting(self, key, checked):
        if key == "quiet":
            self.pet.toggle_quiet(checked)
        elif key == "roam":
            self.pet.toggle_roam(checked)
        elif key == "chatter":
            self.pet.toggle_chatter(checked)
        elif key == "auto_dress":
            self.pet.toggle_auto_dress(checked)
        elif key == "topmost":
            self.pet.toggle_top(checked)

    # ---------- actions ----------

    def on_feed(self):
        self.pet.feed_cookie()
        self.tip_label.setText("咔嚓！小饼干递过去啦，看它一口一口吃掉。")
        self.refresh()

    def on_dress(self):
        if self.pet.skin_loading:
            return
        nxt = (self.pet.skin_idx + 1) % len(SKINS)
        self.choose_skin(nxt)

    def choose_skin(self, idx):
        if self.pet.skin_loading:
            self.tip_label.setText("还在换衣服，稍等一下下……")
            return
        if idx == self.pet.skin_idx:
            self.tip_label.setText(f"现在就穿着「{SKINS[idx][0]}」呀。")
            self.refresh()
            return
        self.tip_label.setText("正在换衣服……")
        if hasattr(self, "dress_btn"):
            self.dress_btn.setEnabled(False)
        self.pet.set_skin(idx, by_auto=False)

    def on_skin_switched(self, idx):
        if not (0 <= idx < len(SKINS)):
            return
        if hasattr(self, "dress_btn"):
            self.dress_btn.setEnabled(True)
        if hasattr(self, "tip_label"):
            self.tip_label.setText(f"换好啦：{SKINS[idx][0]}")
        self.refresh()
        if hasattr(self, "stage"):
            self.stage.update()

    def on_pat(self):
        line = self.pet.lines.next_pat_line()
        self.pet.set_mood("happy", 90)
        self.pet.start_action("pat", bubble=line, user=True)
        self.tip_label.setText("轻轻摸摸它的头，它可开心啦。")
        self.refresh()

    def on_focus(self):
        self.pet.toggle_focus()
        self.tip_label.setText(self.pet.bubble_text or "开始专注啦。")
        self.refresh()

    def refresh(self):
        data = self.pet.state.data
        self.chip_days.set_value(data.get("days", 1))
        self.chip_touches.set_value(data.get("touches", 0))
        self.chip_feeds.set_value(data.get("feeds", 0))
        self.chip_studies.set_value(data.get("studies", 0))
        if hasattr(self, "skin_buttons"):
            for i, b in enumerate(self.skin_buttons):
                b.blockSignals(True)
                b.setChecked(i == self.pet.skin_idx)
                b.blockSignals(False)
        if hasattr(self, "setting_buttons"):
            for b in self.setting_buttons:
                key = getattr(b, "_setting_key", "")
                val = bool(self.pet.state.get("topmost", True) if key == "topmost" else getattr(self.pet, key, False))
                if key == "topmost":
                    val = bool(self.pet.windowFlags() & Qt.WindowStaysOnTopHint)
                b.blockSignals(True)
                b.setChecked(val)
                b.blockSignals(False)
        self.refresh_mood()
        if hasattr(self, "stage"):
            self.stage.update()