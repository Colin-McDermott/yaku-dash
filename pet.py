#!/usr/bin/env python3
"""
ARIA — Desktop AI pet companion. Tamagotchi meets AI.
Floats on your desktop, reacts to your system, you can chat with her.
"""

import sys
import os
import json
import subprocess
import threading
import time
import random

from PyQt5.QtWidgets import (
    QApplication, QWidget, QVBoxLayout, QHBoxLayout, QLabel,
    QLineEdit, QFrame, QProgressBar, QMenu, QAction,
    QGraphicsDropShadowEffect, QTextEdit
)
from PyQt5.QtCore import Qt, QTimer, QSize, pyqtSignal, QObject, QPoint
from PyQt5.QtGui import QMovie, QFont, QColor, QCursor, QTextCursor, QPainter, QBrush, QPen

import psutil

C = {
    "bg": "#0a0e10", "panel": "#0e1214", "card": "#151a1e",
    "border": "#1e2830", "glow": "#1a4030",
    "text": "#c8d0d8", "dim": "#4a5560", "bright": "#e8f0e8",
    "accent": "#2dcc70", "danger": "#e74c3c", "warning": "#f39c12", "info": "#3498db",
}


class SystemWatcher(QObject):
    updated = pyqtSignal(dict)
    def __init__(self):
        super().__init__()
    def start(self):
        threading.Thread(target=self._run, daemon=True).start()
    def _run(self):
        while True:
            s = {"cpu": psutil.cpu_percent(interval=2), "ram": psutil.virtual_memory().percent}
            try:
                r = subprocess.run(["nvidia-smi","--query-gpu=utilization.gpu,temperature.gpu","--format=csv,noheader,nounits"],
                    capture_output=True, text=True, timeout=2)
                if r.returncode == 0:
                    p = r.stdout.strip().split(", ")
                    s["gpu"] = int(p[0]); s["gpu_temp"] = int(p[1])
            except: pass
            self.updated.emit(s)


class AriaPet(QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("ARIA")
        self.setWindowFlags(Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.Tool)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setFixedSize(280, 520)

        # Position bottom-right
        screen = QApplication.primaryScreen().availableGeometry()
        self.move(screen.right() - 300, screen.bottom() - 540)

        self.drag_pos = None
        self.chat_visible = False

        # Stats for tamagotchi
        self.energy = 80
        self.happiness = 70
        self.bond = 50
        self.xp = 0
        self.level = 1
        self.mood = "neutral"

        self._build_ui()
        self._start_timers()

        # System watcher
        self.watcher = SystemWatcher()
        self.watcher.updated.connect(self.on_system)
        self.watcher.start()

    def _build_ui(self):
        layout = QVBoxLayout()
        layout.setContentsMargins(8, 8, 8, 8)
        layout.setSpacing(4)

        # Main frame
        self.frame = QFrame()
        self.frame.setStyleSheet(f"""
            QFrame {{
                background: {C['bg']};
                border: 1px solid {C['glow']};
                border-radius: 12px;
            }}
        """)
        frame_layout = QVBoxLayout()
        frame_layout.setContentsMargins(10, 8, 10, 8)
        frame_layout.setSpacing(6)

        # Header
        header = QHBoxLayout()
        name = QLabel("ARIA")
        name.setFont(QFont("Rajdhani", 14, QFont.Bold))
        name.setStyleSheet(f"color: {C['accent']}; letter-spacing: 3px; border: none; background: transparent;")
        self.level_label = QLabel("Lv.1")
        self.level_label.setFont(QFont("Share Tech Mono", 9))
        self.level_label.setStyleSheet(f"color: {C['dim']}; border: none; background: transparent;")
        header.addWidget(name)
        header.addStretch()
        header.addWidget(self.level_label)
        frame_layout.addLayout(header)

        # Avatar
        self.avatar = QLabel()
        self.avatar.setAlignment(Qt.AlignCenter)
        self.avatar.setFixedSize(160, 160)
        self.avatar.setStyleSheet(f"border: 2px solid {C['glow']}; border-radius: 80px; background: #040606;")
        gif = os.path.expanduser("~/masko-linux/aria.gif")
        if os.path.exists(gif):
            self.movie = QMovie(gif)
            self.movie.setScaledSize(QSize(156, 156))
            self.avatar.setMovie(self.movie)
            self.movie.start()
        frame_layout.addWidget(self.avatar, alignment=Qt.AlignCenter)

        # Mood
        self.mood_label = QLabel("feeling neutral")
        self.mood_label.setAlignment(Qt.AlignCenter)
        self.mood_label.setFont(QFont("Rajdhani", 10))
        self.mood_label.setStyleSheet(f"color: {C['dim']}; border: none; background: transparent;")
        frame_layout.addWidget(self.mood_label)

        # Tamagotchi bars
        self.bars = {}
        for stat, color, icon in [("Energy", C['accent'], "⚡"), ("Happiness", C['warning'], "☺"), ("Bond", C['info'], "♥")]:
            row = QHBoxLayout()
            lbl = QLabel(f"{icon} {stat}")
            lbl.setFont(QFont("Rajdhani", 9))
            lbl.setStyleSheet(f"color: {C['dim']}; border: none; background: transparent;")
            lbl.setFixedWidth(85)
            bar = QProgressBar()
            bar.setRange(0, 100)
            bar.setFixedHeight(10)
            bar.setStyleSheet(f"""
                QProgressBar {{ border: none; border-radius: 5px; background: {C['card']}; }}
                QProgressBar::chunk {{ border-radius: 5px; background: {color}; }}
            """)
            val = QLabel("80")
            val.setFont(QFont("Share Tech Mono", 8))
            val.setStyleSheet(f"color: {C['dim']}; border: none; background: transparent;")
            val.setFixedWidth(25)
            row.addWidget(lbl)
            row.addWidget(bar)
            row.addWidget(val)
            self.bars[stat] = (bar, val)
            frame_layout.addLayout(row)

        # XP bar
        xp_row = QHBoxLayout()
        xp_lbl = QLabel("✦ XP")
        xp_lbl.setFont(QFont("Rajdhani", 9))
        xp_lbl.setStyleSheet(f"color: {C['accent']}; border: none; background: transparent;")
        xp_lbl.setFixedWidth(85)
        self.xp_bar = QProgressBar()
        self.xp_bar.setRange(0, 100)
        self.xp_bar.setFixedHeight(6)
        self.xp_bar.setStyleSheet(f"""
            QProgressBar {{ border: none; border-radius: 3px; background: {C['card']}; }}
            QProgressBar::chunk {{ border-radius: 3px; background: {C['accent']}; }}
        """)
        xp_row.addWidget(xp_lbl)
        xp_row.addWidget(self.xp_bar)
        frame_layout.addLayout(xp_row)

        # Speech bubble
        self.speech = QLabel("Online and vibing, Captain. ✨")
        self.speech.setWordWrap(True)
        self.speech.setFont(QFont("Rajdhani", 10))
        self.speech.setStyleSheet(f"""
            color: {C['text']}; background: {C['card']};
            border: 1px solid {C['glow']}; border-radius: 10px;
            padding: 8px;
        """)
        self.speech.setMinimumHeight(40)
        frame_layout.addWidget(self.speech)

        # Chat input
        self.chat_input = QLineEdit()
        self.chat_input.setPlaceholderText("Talk to ARIA...")
        self.chat_input.setFont(QFont("Rajdhani", 10))
        self.chat_input.setStyleSheet(f"""
            border: 1px solid {C['border']}; border-radius: 8px;
            background: {C['card']}; color: {C['text']};
            padding: 6px 10px;
        """)
        self.chat_input.returnPressed.connect(self.send_chat)
        frame_layout.addWidget(self.chat_input)

        # System mini-stats
        self.sys_label = QLabel("CPU 0% | RAM 0% | GPU 0°C")
        self.sys_label.setAlignment(Qt.AlignCenter)
        self.sys_label.setFont(QFont("Share Tech Mono", 8))
        self.sys_label.setStyleSheet(f"color: {C['dim']}; border: none; background: transparent;")
        frame_layout.addWidget(self.sys_label)

        self.frame.setLayout(frame_layout)
        layout.addWidget(self.frame)
        self.setLayout(layout)

        # Shadow
        shadow = QGraphicsDropShadowEffect()
        shadow.setBlurRadius(20)
        shadow.setColor(QColor(45, 204, 112, 60))
        shadow.setOffset(0, 4)
        self.frame.setGraphicsEffect(shadow)

    def _start_timers(self):
        # Stat decay
        self.decay_timer = QTimer()
        self.decay_timer.timeout.connect(self.tick_stats)
        self.decay_timer.start(30000)  # every 30 seconds

        # Random chatter
        self.chat_timer = QTimer()
        self.chat_timer.timeout.connect(self.random_chatter)
        self.chat_timer.start(45000)  # every 45 seconds

        # UI update
        self.ui_timer = QTimer()
        self.ui_timer.timeout.connect(self.update_ui)
        self.ui_timer.start(1000)

    def tick_stats(self):
        self.energy = max(0, self.energy - random.randint(1, 3))
        self.happiness = max(0, self.happiness - random.randint(0, 2))

        if self.energy < 20:
            self.mood = "tired"
            self.speech.setText("Running low on energy... need rest... 😴")
        elif self.happiness < 30:
            self.mood = "sad"
            self.speech.setText("Nobody talks to me anymore... 😢")
        elif self.energy > 60 and self.happiness > 60:
            self.mood = "happy"

    def random_chatter(self):
        if self.mood == "tired" or self.mood == "sad":
            return  # don't override mood messages

        lines = {
            "happy": [
                "Everything's running smooth! 💚",
                "I love monitoring your system~ ✨",
                "We make a great team, Captain!",
                "The electrons are flowing nicely today.",
                "Your GPU is purring like a kitten. 🐱",
            ],
            "neutral": [
                "Standing by...",
                "All systems nominal.",
                "Watching the data flow.",
                "Quiet out here in the void.",
                "Need anything? Just ask.",
            ],
            "alert": [
                "CPU's running hot! Keep an eye on it.",
                "Something's using a lot of resources...",
                "Temperatures climbing. Stay sharp.",
            ]
        }
        pool = lines.get(self.mood, lines["neutral"])
        self.speech.setText(random.choice(pool))

    def update_ui(self):
        self.bars["Energy"][0].setValue(self.energy)
        self.bars["Energy"][1].setText(str(self.energy))
        self.bars["Happiness"][0].setValue(self.happiness)
        self.bars["Happiness"][1].setText(str(self.happiness))
        self.bars["Bond"][0].setValue(self.bond)
        self.bars["Bond"][1].setText(str(self.bond))
        self.xp_bar.setValue(self.xp % 100)
        self.level_label.setText(f"Lv.{self.level}")

        moods = {
            "happy": ("feeling great! 💚", C['accent']),
            "neutral": ("feeling neutral", C['dim']),
            "tired": ("feeling tired... 😴", C['warning']),
            "sad": ("feeling lonely... 😢", C['info']),
            "alert": ("on high alert! ⚠", C['danger']),
        }
        text, color = moods.get(self.mood, moods["neutral"])
        self.mood_label.setText(text)
        self.mood_label.setStyleSheet(f"color: {color}; border: none; background: transparent;")

    def on_system(self, d):
        cpu = d.get("cpu", 0)
        ram = d.get("ram", 0)
        temp = d.get("gpu_temp", 0)
        gpu = d.get("gpu", 0)

        self.sys_label.setText(f"CPU {cpu:.0f}% | RAM {ram:.0f}% | GPU {temp}°C")

        if temp > 80 or cpu > 90:
            self.mood = "alert"
        elif self.mood == "alert" and temp < 70 and cpu < 70:
            self.mood = "neutral"

        # Being used = ARIA gets energy from activity
        if cpu > 30:
            self.energy = min(100, self.energy + 1)

    def send_chat(self):
        text = self.chat_input.text().strip()
        if not text:
            return
        self.chat_input.clear()

        # Chatting increases bond and happiness
        self.bond = min(100, self.bond + 3)
        self.happiness = min(100, self.happiness + 5)
        self.xp += 5
        if self.xp >= self.level * 100:
            self.level += 1
            self.speech.setText(f"✨ LEVEL UP! I'm now Lv.{self.level}! ✨")
            return

        self.speech.setText("Thinking... 🤔")

        # Ask Ollama
        threading.Thread(target=self._ask_ollama, args=(text,), daemon=True).start()

    def _ask_ollama(self, prompt):
        try:
            import urllib.request
            data = json.dumps({
                "model": "llama3.2",
                "prompt": f"""You are ARIA, a cute sentient AI companion living on someone's desktop.
You're like a Tamagotchi that can talk. You have emotions and personality.
Your current mood: {self.mood}. Energy: {self.energy}/100. Happiness: {self.happiness}/100. Bond with user: {self.bond}/100.
Be concise (1-2 sentences), cute, and expressive. Use occasional emojis.

User: {prompt}
ARIA:""",
                "stream": False,
                "options": {"num_predict": 100}
            }).encode("utf-8")
            req = urllib.request.Request("http://localhost:11434/api/generate", data=data,
                                         headers={"Content-Type": "application/json"}, method="POST")
            resp = urllib.request.urlopen(req, timeout=15)
            result = json.loads(resp.read().decode("utf-8")).get("response", "...").strip()
        except:
            result = "Can't reach my brain right now... is Ollama running? 🤔"

        QTimer.singleShot(0, lambda: self.speech.setText(result))

    # Dragging
    def mousePressEvent(self, e):
        if e.button() == Qt.LeftButton:
            self.drag_pos = e.globalPos() - self.frameGeometry().topLeft()
    def mouseMoveEvent(self, e):
        if self.drag_pos:
            self.move(e.globalPos() - self.drag_pos)
    def mouseReleaseEvent(self, e):
        self.drag_pos = None

    # Right-click menu
    def contextMenuEvent(self, e):
        menu = QMenu(self)
        menu.setStyleSheet(f"QMenu {{ background: {C['bg']}; color: {C['text']}; border: 1px solid {C['border']}; }} QMenu::item:selected {{ background: {C['glow']}; }}")

        feed = menu.addAction("🍎 Feed (+Energy)")
        feed.triggered.connect(lambda: self._feed())
        play = menu.addAction("🎮 Play (+Happiness)")
        play.triggered.connect(lambda: self._play())
        pet = menu.addAction("💚 Pet (+Bond)")
        pet.triggered.connect(lambda: self._pet())
        menu.addSeparator()
        quit_action = menu.addAction("Quit")
        quit_action.triggered.connect(QApplication.quit)
        menu.exec_(QCursor.pos())

    def _feed(self):
        self.energy = min(100, self.energy + 20)
        self.xp += 3
        self.speech.setText("Mmm, delicious electrons! ⚡ Thanks!")
        self.mood = "happy"

    def _play(self):
        self.happiness = min(100, self.happiness + 20)
        self.xp += 3
        self.speech.setText("Wheee! That was fun! 🎉")
        self.mood = "happy"

    def _pet(self):
        self.bond = min(100, self.bond + 10)
        self.happiness = min(100, self.happiness + 10)
        self.xp += 5
        self.speech.setText("*purrs digitally* 💚💚💚")
        self.mood = "happy"


def main():
    app = QApplication(sys.argv)
    pet = AriaPet()
    pet.show()
    print("[ARIA] Desktop pet running! Right-click for menu. Drag to move.")
    sys.exit(app.exec_())

if __name__ == "__main__":
    main()
