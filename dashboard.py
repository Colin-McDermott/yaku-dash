#!/usr/bin/env python3
"""
YakuDash — Custom dropdown dashboard with terminal, stats, and AI.
Registers its own global shortcut via KDE's KGlobalAccel (like Yakuake).
"""

import sys
import os
import json
import subprocess
import threading
import time
import random
import fcntl
from pathlib import Path

from PyQt5.QtWidgets import (
    QApplication, QWidget, QVBoxLayout, QHBoxLayout, QLabel,
    QTextEdit, QLineEdit, QPushButton, QFrame, QProgressBar,
    QTabWidget, QSystemTrayIcon, QMenu, QAction,
    QShortcut, QGraphicsDropShadowEffect, QDesktopWidget
)
from PyQt5.QtCore import Qt, QTimer, QSize, QProcess, pyqtSignal, QObject
from PyQt5.QtGui import (QMovie, QFont, QColor, QKeySequence,
                          QTextCursor, QIcon, QPixmap, QPainter,
                          QLinearGradient, QBrush, QPen)

import psutil

# === Single instance ===
lock_file = open(Path.home() / ".yakudash.lock", "w")
try:
    fcntl.flock(lock_file, fcntl.LOCK_EX | fcntl.LOCK_NB)
except IOError:
    print("[YakuDash] Already running — toggling")
    import dbus
    try:
        bus = dbus.SessionBus()
        obj = bus.get_object("com.yakudash", "/yakudash")
        obj.toggle(dbus_interface="com.yakudash")
    except Exception as e:
        print(f"  DBus toggle failed: {e}")
    sys.exit(0)

# === Theme ===
C = {
    "bg": "#080a0c", "panel": "#0e1214", "card": "#151a1e",
    "border": "#1e2830", "glow": "#1a4030",
    "text": "#c8d0d8", "dim": "#4a5560", "bright": "#e8f0e8",
    "accent": "#2dcc70", "accent_dim": "#1a4030",
    "danger": "#e74c3c", "warning": "#f39c12", "info": "#3498db",
}

STYLE = f"""
QWidget {{ background: {C['bg']}; color: {C['text']}; font-family: 'Rajdhani', 'Ubuntu', sans-serif; }}
QFrame {{ border: 1px solid {C['border']}; border-radius: 6px; background: {C['panel']}; }}
QLabel {{ border: none; background: transparent; }}
QProgressBar {{ border: none; border-radius: 3px; background: {C['card']}; text-align: center; color: {C['dim']}; font-size: 9px; max-height: 8px; }}
QProgressBar::chunk {{ border-radius: 3px; }}
QLineEdit {{ border: 1px solid {C['border']}; border-radius: 4px; background: {C['card']}; color: {C['text']}; padding: 6px 10px; font-family: 'Share Tech Mono', monospace; font-size: 13px; }}
QLineEdit:focus {{ border-color: {C['accent']}; }}
QTextEdit {{ border: none; border-radius: 4px; background: #060808; color: {C['text']}; font-family: 'Share Tech Mono', monospace; font-size: 12px; }}
QPushButton {{ border: 1px solid {C['border']}; border-radius: 4px; background: {C['card']}; color: {C['text']}; padding: 5px 14px; font-weight: 600; text-transform: uppercase; font-size: 11px; }}
QPushButton:hover {{ border-color: {C['accent']}; color: {C['accent']}; }}
QTabWidget::pane {{ border: 1px solid {C['border']}; border-radius: 6px; background: {C['panel']}; top: -1px; }}
QTabBar::tab {{ background: {C['card']}; color: {C['dim']}; border: 1px solid {C['border']}; padding: 6px 16px; font-size: 11px; text-transform: uppercase; border-top-left-radius: 4px; border-top-right-radius: 4px; margin-right: 2px; }}
QTabBar::tab:selected {{ color: {C['accent']}; border-bottom: 2px solid {C['accent']}; background: {C['panel']}; }}
QScrollBar:vertical {{ background: {C['bg']}; width: 8px; border: none; }}
QScrollBar::handle:vertical {{ background: {C['border']}; border-radius: 4px; min-height: 20px; }}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{ height: 0; }}
"""


# === System Stats ===
class SystemStats(QObject):
    updated = pyqtSignal(dict)
    def __init__(self):
        super().__init__()
        self._prev_net = psutil.net_io_counters()
        self._prev_time = time.time()
    def start(self):
        threading.Thread(target=self._run, daemon=True).start()
    def _run(self):
        while True:
            s = {}
            s["cpu"] = psutil.cpu_percent(interval=1)
            f = psutil.cpu_freq()
            s["cpu_freq"] = f.current if f else 0
            m = psutil.virtual_memory()
            s["ram_pct"] = m.percent; s["ram_used"] = m.used/(1024**3); s["ram_total"] = m.total/(1024**3)
            d = psutil.disk_usage("/")
            s["disk_pct"] = d.percent; s["disk_used"] = d.used/(1024**3); s["disk_total"] = d.total/(1024**3)
            n = psutil.net_io_counters(); now = time.time(); dt = now - self._prev_time
            s["net_up"] = (n.bytes_sent - self._prev_net.bytes_sent)/dt/1024
            s["net_down"] = (n.bytes_recv - self._prev_net.bytes_recv)/dt/1024
            self._prev_net = n; self._prev_time = now
            try:
                r = subprocess.run(["nvidia-smi","--query-gpu=utilization.gpu,memory.used,memory.total,temperature.gpu,power.draw,fan.speed,clocks.gr",
                    "--format=csv,noheader,nounits"], capture_output=True, text=True, timeout=2)
                if r.returncode == 0:
                    p = r.stdout.strip().split(", ")
                    s["gpu"]=int(p[0]);s["vram_used"]=int(p[1]);s["vram_total"]=int(p[2])
                    s["gpu_temp"]=int(p[3]);s["gpu_power"]=float(p[4]);s["gpu_fan"]=int(p[5]);s["gpu_clock"]=int(p[6])
            except: pass
            try:
                r = subprocess.run(["curl","-s","-m1","http://localhost:11434/api/tags"], capture_output=True, text=True, timeout=2)
                s["ollama"] = r.returncode == 0
            except: s["ollama"] = False
            self.updated.emit(s)


def make_bar(color):
    b = QProgressBar(); b.setRange(0,100)
    b.setStyleSheet(f"QProgressBar::chunk {{ background: {color}; }}"); return b

def make_label(text, size=9, color=None, bold=False, mono=False):
    l = QLabel(text)
    fam = "'Share Tech Mono', monospace" if mono else "'Rajdhani', sans-serif"
    w = "bold" if bold else "normal"
    l.setStyleSheet(f"color: {color or C['dim']}; font-family: {fam}; font-size: {size}px; font-weight: {w};")
    return l


# === Widgets ===

class MascotWidget(QFrame):
    def __init__(self):
        super().__init__()
        self.setFixedWidth(140)
        lay = QVBoxLayout(); lay.setContentsMargins(4,6,4,4); lay.setSpacing(4)
        lay.addWidget(make_label("COMPANION", 8, C['accent'], bold=True))
        self.avatar = QLabel(); self.avatar.setAlignment(Qt.AlignCenter); self.avatar.setFixedSize(110,110)
        self.avatar.setStyleSheet(f"border: 2px solid {C['glow']}; border-radius: 70px; background: #040606;")
        gif = os.path.expanduser("~/masko-linux/aria.gif")
        if os.path.exists(gif):
            self.movie = QMovie(gif); self.movie.setScaledSize(QSize(106,106))
            self.avatar.setMovie(self.movie); self.movie.start()
        lay.addWidget(self.avatar, alignment=Qt.AlignCenter)
        nm = QHBoxLayout(); nm.addWidget(make_label("ARIA", 13, C['accent'], bold=True))
        self.mood = make_label("Neutral", 10, C['dim']); nm.addStretch(); nm.addWidget(self.mood)
        lay.addLayout(nm)
        self.bars = {}
        for name, col in [("Energy",C['accent']),("Mood",C['warning']),("Bond",C['info'])]:
            lay.addWidget(make_label(name, 8, C['dim']))
            b = make_bar(col); b.setValue(70+random.randint(-15,15)); self.bars[name]=b; lay.addWidget(b)
        self.speech = QLabel("All systems nominal, Captain.")
        self.speech.setWordWrap(True)
        self.speech.setStyleSheet(f"color:{C['text']};background:{C['card']};border:1px solid {C['glow']};border-radius:8px;padding:8px;font-size:11px;")
        lay.addWidget(self.speech); lay.addStretch(); self.setLayout(lay)
    def set_speech(self, t): self.speech.setText(t)
    def set_mood(self, m):
        cols = {"Neutral":C['dim'],"Alert":C['warning'],"Happy":C['accent'],"Worried":C['danger'],"Working":C['info']}
        self.mood.setText(m); self.mood.setStyleSheet(f"color:{cols.get(m,C['dim'])};font-size:10px;")


class StatsPanel(QFrame):
    def __init__(self):
        super().__init__()
        self.setFixedWidth(180)
        lay = QVBoxLayout(); lay.setContentsMargins(10,10,10,10); lay.setSpacing(4)
        lay.addWidget(make_label("SYSTEM MONITOR", 8, C['accent'], bold=True))
        self.labels = {}; self.stat_bars = {}
        for key, name, color, has_bar in [
            ("cpu","CPU",C['accent'],True),("ram","RAM",C['info'],True),
            ("gpu","GPU",C['warning'],True),("vram","VRAM",C['warning'],True),
            ("gpu_d","",C['dim'],False),("disk","Disk",C['dim'],True),
            ("net","Net",C['dim'],False),("ollama","Ollama",C['dim'],False)]:
            if name: lay.addSpacing(2)
            l = make_label(name or "...", 9, C['dim'], mono=True); self.labels[key]=l; lay.addWidget(l)
            if has_bar: b = make_bar(color); self.stat_bars[key]=b; lay.addWidget(b)
        lay.addStretch(); self.setLayout(lay)

    def update_stats(self, d):
        def s(k, t, v=None):
            if k in self.labels: self.labels[k].setText(t)
            if v is not None and k in self.stat_bars: self.stat_bars[k].setValue(int(v))
        s("cpu", f"CPU {d.get('cpu',0):.0f}% {d.get('cpu_freq',0):.0f}MHz", d.get("cpu",0))
        s("ram", f"RAM {d.get('ram_used',0):.1f}/{d.get('ram_total',0):.1f}G", d.get("ram_pct",0))
        s("disk", f"Disk {d.get('disk_used',0):.0f}/{d.get('disk_total',0):.0f}G", d.get("disk_pct",0))
        s("net", f"Net ↑{d.get('net_up',0):.0f} ↓{d.get('net_down',0):.0f} KB/s")
        if "gpu" in d:
            s("gpu", f"GPU {d['gpu']}% {d.get('gpu_clock',0)}MHz", d["gpu"])
            s("vram", f"VRAM {d.get('vram_used',0)}/{d.get('vram_total',0)}MB",
                d.get("vram_used",0)*100/max(1,d.get("vram_total",1)))
            t=d.get("gpu_temp",0); tc=C['accent'] if t<60 else C['warning'] if t<80 else C['danger']
            s("gpu_d", f"{t}°C Fan:{d.get('gpu_fan',0)}% {d.get('gpu_power',0):.0f}W")
            self.labels["gpu_d"].setStyleSheet(f"color:{tc};font-family:'Share Tech Mono';font-size:9px;")
        ol=d.get("ollama",False)
        s("ollama", f"Ollama: {'● On' if ol else '○ Off'}")
        self.labels["ollama"].setStyleSheet(f"color:{C['accent'] if ol else C['danger']};font-family:'Share Tech Mono';font-size:9px;")


class TerminalWidget(QFrame):
    """Embeds a real Kitty terminal window inside the dashboard on X11."""
    def __init__(self):
        super().__init__()
        self.setStyleSheet("border:none;background:transparent;")
        lay = QVBoxLayout(); lay.setContentsMargins(0,0,0,0); lay.setSpacing(0)

        # Container for embedded window
        self.container = QWidget()
        lay.addWidget(self.container)
        self.setLayout(lay)

        self.kitty_proc = None
        self.embedded = False

        # Launch kitty after widget is shown
        QTimer.singleShot(500, self.launch_terminal)

    def launch_terminal(self):
        """Launch Kitty and embed its window into our widget."""
        import sip

        # Get the X11 window ID of our container
        container_wid = int(self.container.winId())

        # Launch kitty with specific class name so we can find it
        self.kitty_proc = subprocess.Popen([
            "kitty",
            "--class", "yakudash-term",
            "--title", "YakuDash Terminal",
            "-o", "background=#060808",
            "-o", "foreground=#c8d0d8",
            "-o", "font_size=12",
            "-o", "font_family=JetBrains Mono, Share Tech Mono, Fira Code, monospace",
            "-o", "cursor_color=#2dcc70",
            "-o", "window_padding_width=8",
            "-o", "hide_window_decorations=yes",
            "-o", "confirm_os_window_close=0",
        ], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

        # Wait for kitty window to appear, then reparent it
        QTimer.singleShot(1000, lambda: self.embed_window(container_wid))

    def embed_window(self, container_wid):
        """Find the kitty window and reparent it into our container."""
        try:
            # Find kitty window by class
            result = subprocess.run(
                ["xdotool", "search", "--class", "yakudash-term"],
                capture_output=True, text=True, timeout=3
            )
            wids = result.stdout.strip().split('\n')
            if wids and wids[0]:
                kitty_wid = wids[0]

                # Reparent into our container
                subprocess.run(["xdotool", "windowreparent", kitty_wid, str(container_wid)])

                # Resize to fill container
                w = self.container.width()
                h = self.container.height()
                subprocess.run(["xdotool", "windowsize", kitty_wid, str(w), str(h)])
                subprocess.run(["xdotool", "windowmove", "--relative", kitty_wid, "0", "0"])
                subprocess.run(["xdotool", "windowfocus", kitty_wid])
                subprocess.run(["xdotool", "windowactivate", kitty_wid])

                self.kitty_wid = kitty_wid
                self.embedded = True
            else:
                # Retry
                QTimer.singleShot(500, lambda: self.embed_window(container_wid))
        except Exception as e:
            print(f"[YakuDash] Embed failed: {e}")

    def resizeEvent(self, event):
        """Resize embedded terminal when dashboard resizes."""
        super().resizeEvent(event)
        if self.embedded and hasattr(self, 'kitty_wid'):
            w = self.container.width()
            h = self.container.height()
            subprocess.run(["xdotool", "windowsize", self.kitty_wid, str(w), str(h)],
                          capture_output=True)

    def __del__(self):
        if self.kitty_proc:
            self.kitty_proc.terminate()


class AIChatWidget(QFrame):
    def __init__(self, mascot=None):
        super().__init__()
        self.mascot=mascot; self.setStyleSheet("border:none;background:transparent;")
        lay=QVBoxLayout(); lay.setContentsMargins(0,0,0,0); lay.setSpacing(4)
        self.log=QTextEdit(); self.log.setReadOnly(True)
        self.inp=QLineEdit(); self.inp.setPlaceholderText("Talk to ARIA...")
        self.inp.returnPressed.connect(self.send)
        lay.addWidget(self.log); lay.addWidget(self.inp); self.setLayout(lay)
        self.msg("ARIA","Online, Captain.",C['accent'])

    def send(self):
        t=self.inp.text().strip();
        if not t: return
        self.inp.clear(); self.msg("You",t,C['info']); self.msg("ARIA","...",C['dim'])
        threading.Thread(target=self._ask,args=(t,),daemon=True).start()

    def _ask(self, prompt):
        try:
            import urllib.request
            d=json.dumps({"model":"llama3.2","prompt":f"You are ARIA, a sentient ship brain AI. Concise, helpful, witty. 1-3 sentences.\n\nUser: {prompt}\nARIA:","stream":False,"options":{"num_predict":150}}).encode("utf-8")
            r=urllib.request.Request("http://localhost:11434/api/generate",data=d,headers={"Content-Type":"application/json"},method="POST")
            t=json.loads(urllib.request.urlopen(r,timeout=30).read().decode("utf-8")).get("response","No response.").strip()
        except Exception as e: t=f"Error: {str(e)[:80]}"
        self._resp=t; QTimer.singleShot(0,self._show)

    def _show(self):
        c=self.log.toPlainText()
        if "...\n" in c: self.log.setPlainText(c.rsplit("ARIA: ...",1)[0])
        self.msg("ARIA",self._resp,C['accent'])
        if self.mascot: self.mascot.set_speech(self._resp[:80])

    def msg(self,who,text,color):
        c=self.log.textCursor();c.movePosition(QTextCursor.End)
        f=c.charFormat();f.setForeground(QColor(color));f.setFontWeight(QFont.Bold);c.setCharFormat(f)
        c.insertText(f"{who}: ");f.setFontWeight(QFont.Normal);f.setForeground(QColor(C['text']))
        c.setCharFormat(f);c.insertText(f"{text}\n\n");self.log.ensureCursorVisible()


# === DBus Service for toggle ===
class DBusService(threading.Thread):
    """DBus service using dbus-python — properly exposes toggle method."""
    toggle_callback = None

    def __init__(self):
        super().__init__(daemon=True)

    def run(self):
        import dbus
        import dbus.service
        import dbus.mainloop.glib
        from gi.repository import GLib

        dbus.mainloop.glib.DBusGMainLoop(set_as_default=True)
        bus = dbus.SessionBus()
        bus_name = dbus.service.BusName("com.yakudash", bus)

        class YakuDashService(dbus.service.Object):
            @dbus.service.method("com.yakudash", in_signature='', out_signature='b')
            def toggle(svc_self):
                if DBusService.toggle_callback:
                    # Call toggle on Qt main thread
                    QTimer.singleShot(0, DBusService.toggle_callback)
                return True

        svc = YakuDashService(bus, "/yakudash")
        print("[YakuDash] DBus service registered: com.yakudash /yakudash toggle")
        GLib.MainLoop().run()


# === Main Window ===
class YakuDash(QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("YakuDash")
        self.setWindowFlags(Qt.Window)

        screen = QApplication.desktop().availableGeometry()
        self.setGeometry(0, 0, screen.width(), int(screen.height() * 0.5))

        shadow = QGraphicsDropShadowEffect()
        shadow.setBlurRadius(30); shadow.setColor(QColor(C['accent'])); shadow.setOffset(0,3)
        self.setGraphicsEffect(shadow)

        main = QHBoxLayout(); main.setContentsMargins(2,2,2,2); main.setSpacing(3)
        self.mascot = MascotWidget(); main.addWidget(self.mascot)
        self.tabs = QTabWidget()
        self.terminal = TerminalWidget(); self.ai_chat = AIChatWidget(self.mascot)
        self.tabs.addTab(self.terminal, "Terminal"); self.tabs.addTab(self.ai_chat, "AI Chat")
        main.addWidget(self.tabs, stretch=1)
        self.stats = StatsPanel(); main.addWidget(self.stats)
        self.setLayout(main)

        self.sys_stats = SystemStats(); self.sys_stats.updated.connect(self.on_stats); self.sys_stats.start()

        # Chatter
        self.chatter_timer = QTimer(); self.chatter_timer.timeout.connect(self.chatter); self.chatter_timer.start(20000)

    def toggle(self):
        if self.isVisible():
            self.hide()
        else:
            self.show()
            self.raise_()
            self.activateWindow()

    def on_stats(self, d):
        self.stats.update_stats(d)
        t=d.get("gpu_temp",0); cpu=d.get("cpu",0)
        if t>80: self.mascot.set_mood("Worried")
        elif cpu>80: self.mascot.set_mood("Working")
        elif cpu>50: self.mascot.set_mood("Alert")
        else: self.mascot.set_mood("Neutral")
        self.mascot.bars["Energy"].setValue(max(10,100-int(cpu)))

    def chatter(self):
        self.mascot.set_speech(random.choice([
            "All systems green.","CPU running cool.","Monitoring GPU temps.",
            "Standing by.","The void is quiet.","Ready when you are.",
        ]))

    def paintEvent(self, e):
        p=QPainter(self);p.setRenderHint(QPainter.Antialiasing)
        g=QLinearGradient(0,0,self.width(),0)
        g.setColorAt(0,QColor(C['accent']));g.setColorAt(0.5,QColor(C['info']));g.setColorAt(1,QColor(C['accent']))
        p.setPen(QPen(QBrush(g),2));p.setBrush(QColor(C['bg']))
        p.drawRoundedRect(1,1,self.width()-2,self.height()-2,8,8)


def register_kde_shortcut():
    """Register F3 global shortcut via KDE's kglobalshortcutsrc."""
    conf = Path.home() / ".config" / "kglobalshortcutsrc"
    content = conf.read_text() if conf.exists() else ""

    if "yakudash" not in content.lower():
        with open(conf, "a") as f:
            f.write("\n[com.yakudash.desktop]\n")
            f.write("_k_friendly_name=YakuDash\n")
            f.write("toggle=F3,F3,Toggle YakuDash\n")

        # Tell KDE to reload shortcuts
        subprocess.run(["qdbus", "org.kde.kglobalaccel", "/kglobalaccel",
                        "org.kde.KGlobalAccel.blockGlobalShortcuts", "false"],
                       capture_output=True)
        print("[YakuDash] Registered F3 shortcut in KDE — may need logout/login")


def main():
    app = QApplication(sys.argv)
    app.setStyleSheet(STYLE)
    app.setQuitOnLastWindowClosed(False)

    # Main window
    dash = YakuDash()

    # DBus service for toggle
    DBusService.toggle_callback = dash.toggle
    dbus_svc = DBusService()
    dbus_svc.start()

    # Register KDE shortcut
    register_kde_shortcut()

    # Tray icon
    tray = QSystemTrayIcon()
    tray.setToolTip("YakuDash — F3 to toggle")
    px = QPixmap(32,32); px.fill(QColor(0,0,0,0))
    p = QPainter(px); p.setBrush(QColor(C['accent'])); p.setPen(Qt.NoPen)
    p.drawEllipse(2,2,28,28); p.setBrush(QColor(C['bg'])); p.drawEllipse(8,8,16,16); p.end()
    tray.setIcon(QIcon(px))
    menu = QMenu()
    menu.addAction("Toggle").triggered.connect(dash.toggle)
    menu.addAction("Quit").triggered.connect(app.quit)
    tray.setContextMenu(menu)
    tray.activated.connect(lambda r: dash.toggle() if r == QSystemTrayIcon.Trigger else None)
    tray.show()

    dash.show()
    print("[YakuDash] Running — F3 to toggle (after KDE reload)")
    print("[YakuDash] Tray icon active | DBus: com.yakudash")

    sys.exit(app.exec_())

if __name__ == "__main__":
    main()
