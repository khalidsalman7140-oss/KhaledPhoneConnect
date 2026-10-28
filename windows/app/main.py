# -*- coding: utf-8 -*-
import os, sys, socket, threading, queue, time
from PySide6.QtWidgets import (QApplication, QMainWindow, QWidget, QVBoxLayout,
    QHBoxLayout, QLabel, QPushButton, QDialog, QListWidget, QListWidgetItem,
    QMessageBox, QStatusBar, QComboBox, QCheckBox, QDialogButtonBox, QToolBar)
from PySide6.QtCore import Qt, QObject, Signal, QTimer, QSize
from PySide6.QtGui import QPixmap, QIcon, QKeyEvent, QMouseEvent, QPalette, QColor, QFont

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import security, discovery, pc_stream_server, phone_client, pairing_server
from ui_strings import t

APP_DIR = os.path.dirname(os.path.abspath(__file__))

def resource_path(rel):
    base = getattr(sys, '_MEIPASS', APP_DIR)
    return os.path.join(base, rel)

PC_NAME = socket.gethostname()

class Emitter(QObject):
    frame = Signal(bytes)
    status = Signal(str)
    pairRequest = Signal(object)
    discovered = Signal(str, str)
    streaming = Signal(str)

class WifiDialog(QDialog):
    def __init__(self, parent, lang, phones, discovered, on_view, on_forget):
        super().__init__(parent)
        self.setWindowTitle(t(lang, 'wifi_title'))
        self.resize(520, 380)
        self.on_view = on_view
        self.on_forget = on_forget
        lay = QVBoxLayout(self)
        lay.addWidget(QLabel(t(lang, 'wifi_hint')))
        self.list = QListWidget()
        lay.addWidget(self.list)
        row = QHBoxLayout()
        self.btn_view = QPushButton(t(lang, 'wifi_view'))
        self.btn_forget = QPushButton(t(lang, 'wifi_forget'))
        row.addWidget(self.btn_view)
        row.addWidget(self.btn_forget)
        lay.addLayout(row)
        self.phones = phones
        self.discovered = discovered
        self.refresh()

    def refresh(self):
        self.list.clear()
        merged = {}
        for ip, name in self.discovered:
            merged[ip] = name
        for p in self.phones:
            merged[p['ip']] = p.get('name', 'Phone')
        for ip, name in merged.items():
            trusted = security.is_trusted(ip)
            mark = ' [%s]' % t(self.parent().lang, 'wifi_trusted') if trusted else ''
            QListWidgetItem('%s - %s%s' % (name, ip, mark), self.list)
        if not merged:
            QListWidgetItem(t(self.parent().lang, 'wifi_empty'), self.list)

    def selected_ip(self):
        item = self.list.currentItem()
        if not item:
            return None
        text = item.text()
        if ' - ' not in text:
            return None
        return text.rsplit(' - ', 1)[1].replace(' [%s]' % t(self.parent().lang, 'wifi_trusted'), '')

class OwnerDialog(QDialog):
    def __init__(self, parent, lang):
        super().__init__(parent)
        self.setWindowTitle(t(lang, 'owner_name'))
        self.setFixedSize(340, 560)
        lay = QVBoxLayout(self)
        lay.setAlignment(Qt.AlignmentFlag.AlignHCenter)
        img = QLabel()
        pix = QPixmap(resource_path(os.path.join('assets', 'owner.jpg')))
        if not pix.isNull():
            img.setPixmap(pix.scaled(280, 280, Qt.AspectRatioMode.KeepAspectRatio,
                                     Qt.TransformationMode.SmoothTransformation))
        img.setAlignment(Qt.AlignmentFlag.AlignHCenter)
        lay.addWidget(img)
        name = QLabel(t(lang, 'owner_name'))
        name.setFont(QFont('Segoe UI', 14, QFont.Weight.Bold))
        name.setAlignment(Qt.AlignmentFlag.AlignHCenter)
        lay.addWidget(name)
        for key in ('owner_title', 'owner_whatsapp', 'owner_email', 'owner_rights'):
            lbl = QLabel(t(lang, key))
            lbl.setAlignment(Qt.AlignmentFlag.AlignHCenter)
            lay.addWidget(lbl)

class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.lang = security.get_lang()
        self.emitter = Emitter()
        self.stream_client = None
        self.control = phone_client.ControlClient()
        self.paused = False
        self.pixmap = None
        self.frame_count = 0
        self.last_size = ''
        self.discovered = {}
        self.target_ip = None

        self.setWindowTitle(t(self.lang, 'app_title'))
        self.resize(1100, 720)
        icon_path = resource_path(os.path.join('assets', 'icon.png'))
        if os.path.exists(icon_path):
            self.setWindowIcon(QIcon(icon_path))

        central = QWidget()
        self.setCentralWidget(central)
        root = QVBoxLayout(central)
        root.setContentsMargins(10, 6, 10, 6)
        root.setSpacing(6)

        # title
        title = QLabel(t(self.lang, 'app_title'))
        title.setFont(QFont('Segoe UI', 18, QFont.Weight.Bold))
        title.setStyleSheet('color:#4FC3F7;')
        root.addWidget(title)

        # toolbar row 1
        bar1 = QHBoxLayout()
        self.btn_wifi = QPushButton(t(self.lang, 'btn_wifi'))
        self.btn_bluetooth = QPushButton(t(self.lang, 'btn_bluetooth'))
        self.btn_control = QPushButton(t(self.lang, 'btn_control'))
        self.btn_control.setCheckable(True)
        self.btn_pcview = QPushButton(t(self.lang, 'btn_pc_view'))
        for b in (self.btn_wifi, self.btn_bluetooth, self.btn_control, self.btn_pcview):
            b.setMinimumHeight(44)
            bar1.addWidget(b)
        root.addLayout(bar1)

        # toolbar row 2
        bar2 = QHBoxLayout()
        self.btn_pause = QPushButton(t(self.lang, 'btn_pause'))
        self.btn_full = QPushButton(t(self.lang, 'btn_fullscreen'))
        self.btn_full.setCheckable(True)
        self.btn_disconnect = QPushButton(t(self.lang, 'btn_disconnect'))
        self.combo_quality = QComboBox()
        self.combo_quality.addItems([t(self.lang, 'quality_high'),
                                     t(self.lang, 'quality_med'),
                                     t(self.lang, 'quality_low')])
        self.combo_quality.setCurrentIndex({70: 0, 55: 1, 40: 2}.get(security.get_quality(), 1))
        bar2.addWidget(self.btn_pause)
        bar2.addWidget(self.btn_full)
        bar2.addWidget(self.btn_disconnect)
        bar2.addStretch(1)
        bar2.addWidget(QLabel(t(self.lang, 'quality')))
        bar2.addWidget(self.combo_quality)
        self.btn_owner = QPushButton(t(self.lang, 'btn_owner'))
        self.btn_lang = QPushButton(t(self.lang, 'btn_lang'))
        bar2.addWidget(self.btn_owner)
        bar2.addWidget(self.btn_lang)
        root.addLayout(bar2)

        # control extra bar
        self.bar_control = QHBoxLayout()
        self.btn_back = QPushButton(t(self.lang, 'back'))
        self.btn_home = QPushButton(t(self.lang, 'home'))
        self.btn_recents = QPushButton(t(self.lang, 'recents'))
        self.chk_right = QCheckBox(t(self.lang, 'right_click'))
        self.lbl_control_hint = QLabel(t(self.lang, 'control_hint'))
        for w_ in (self.btn_back, self.btn_home, self.btn_recents, self.chk_right, self.lbl_control_hint):
            self.bar_control.addWidget(w_)
        self.bar_control.addStretch(1)
        root.addLayout(self.bar_control)
        self._set_control_bar(False)

        # screen area
        self.screen = QLabel(t(self.lang, 'no_stream'))
        self.screen.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.screen.setMinimumSize(640, 360)
        self.screen.setStyleSheet(
            'background:#05080c;color:#3a4a5a;border:1px solid #1c2a38;'
            'border-radius:10px;font-size:15px;')
        self.screen.setMouseTracking(True)
        root.addWidget(self.screen, 1)

        # status bar
        self.statusBar = QStatusBar()
        self.setStatusBar(self.statusBar)
        self.lbl_state = QLabel(t(self.lang, 'ready'))
        self.lbl_device = QLabel('-')
        self.lbl_quality = QLabel('-')
        self.statusBar.addWidget(self.lbl_state, 2)
        self.statusBar.addWidget(self.lbl_device, 2)
        self.statusBar.addWidget(self.lbl_quality, 2)

        # wiring
        self.btn_wifi.clicked.connect(self.open_wifi_dialog)
        self.btn_bluetooth.clicked.connect(self.open_bluetooth)
        self.btn_control.toggled.connect(self.toggle_control)
        self.btn_pcview.clicked.connect(self.start_pc_view)
        self.btn_pause.clicked.connect(self.toggle_pause)
        self.btn_full.toggled.connect(self.toggle_fullscreen)
        self.btn_disconnect.clicked.connect(self.disconnect)
        self.btn_owner.clicked.connect(lambda: OwnerDialog(self, self.lang).exec())
        self.btn_lang.clicked.connect(self.toggle_lang)
        self.combo_quality.currentIndexChanged.connect(self.change_quality)
        self.btn_back.clicked.connect(lambda: self.control.send({'t': 'global', 'a': 'back'}))
        self.btn_home.clicked.connect(lambda: self.control.send({'t': 'global', 'a': 'home'}))
        self.btn_recents.clicked.connect(lambda: self.control.send({'t': 'global', 'a': 'recents'}))

        self.screen.mousePressEvent = self.on_mouse_press
        self.screen.mouseMoveEvent = self.on_mouse_move
        self.screen.mouseReleaseEvent = self.on_mouse_release

        # background services
        discovery.start_beacon(PC_NAME)
        discovery.listen(on_phone=self._on_phone_discovered,
                         on_stream=self._on_phone_streaming)
        pairing_server.PairingServer(self._on_pair_request).start()
        pc_stream_server.start()

        # signals
        self.emitter.frame.connect(self.on_frame)
        self.emitter.status.connect(self.on_stream_status)
        self.emitter.pairRequest.connect(self.on_pair_request)
        self.emitter.discovered.connect(self._on_phone_discovered)
        self.emitter.streaming.connect(self._on_phone_streaming_gui)

        self.fps_timer = QTimer(self)
        self.fps_timer.timeout.connect(self.update_fps)
        self.fps_timer.start(1000)

    # ---------- helpers ----------
    def _set_control_bar(self, visible):
        for i in range(self.bar_control.count()):
            item = self.bar_control.itemAt(i)
            if item and item.widget():
                item.widget().setVisible(visible)

    def _on_phone_discovered(self, ip, name):
        self.discovered[ip] = name

    def _on_phone_streaming(self, ip):
        try:
            self.emitter.streaming.emit(ip)
        except Exception:
            pass

    def _on_phone_streaming_gui(self, ip):
        if security.is_trusted(ip) and (self.stream_client is None or not self.stream_client.is_alive()):
            self.start_stream(ip)

    def _on_pair_request(self, pending):
        self.emitter.pairRequest.emit(pending)

    # ---------- pairing ----------
    def on_pair_request(self, pending):
        dlg = QMessageBox(self)
        dlg.setWindowTitle(t(self.lang, 'pair_title'))
        dlg.setText(t(self.lang, 'pair_msg').format(name=pending.name, ip=pending.ip, pin=pending.pin))
        dlg.addButton(t(self.lang, 'pair_accept'), QMessageBox.ButtonRole.AcceptRole)
        reject = dlg.addButton(t(self.lang, 'pair_reject'), QMessageBox.ButtonRole.RejectRole)
        dlg.exec()
        clicked = dlg.clickedButton()
        if clicked is not None and clicked is not reject:
            token = security.new_token()
            pending.respond(True, token, PC_NAME)
            security.add_trusted_phone(pending.ip, pending.name, token)
            self.lbl_state.setText(t(self.lang, 'paired_ok').format(name=pending.name))
            self.start_stream(pending.ip)
        else:
            pending.respond(False)
            self.lbl_state.setText(t(self.lang, 'pair_rejected'))

    # ---------- streaming ----------
    def start_stream(self, ip):
        token = security.token_for(ip)
        if not token:
            return
        self.target_ip = ip
        self.disconnect_stream()
        self.paused = False
        self.btn_pause.setText(t(self.lang, 'btn_pause'))
        self.stream_client = phone_client.StreamClient(ip, token,
            on_frame=self._frame_cb, on_status=self._status_cb)
        self.stream_client.start()
        name = dict((p['ip'], p.get('name', 'Phone')) for p in security.load()['trusted_phones']).get(ip, 'Phone')
        self.lbl_device.setText('%s: %s (%s)' % (t(self.lang, 'device'), name, ip))

    def _frame_cb(self, data):
        try:
            self.emitter.frame.emit(data)
        except Exception:
            pass

    def _status_cb(self, state):
        try:
            self.emitter.status.emit(state)
        except Exception:
            pass

    def on_frame(self, data):
        if self.paused:
            return
        pix = QPixmap()
        pix.loadFromData(data)
        if pix.isNull():
            return
        self.pixmap = pix
        self.frame_count += 1
        self.last_size = '%dx%d' % (pix.width(), pix.height())
        self.redraw()

    def redraw(self):
        if self.pixmap is None:
            return
        aw = max(self.screen.width(), 50)
        ah = max(self.screen.height(), 50)
        scaled = self.pixmap.scaled(aw, ah, Qt.AspectRatioMode.KeepAspectRatio,
                                    Qt.TransformationMode.SmoothTransformation)
        self.screen.setPixmap(scaled)
        self._img_off = ((aw - scaled.width()) / 2.0, (ah - scaled.height()) / 2.0)
        self._img_size = (scaled.width(), scaled.height())

    def resizeEvent(self, event):
        self.redraw()
        super().resizeEvent(event)

    def on_stream_status(self, state):
        if state == 'connected':
            self.lbl_state.setText(t(self.lang, 'connected'))
        elif state == 'connecting':
            self.lbl_state.setText(t(self.lang, 'connecting'))
        elif state.startswith('error'):
            self.lbl_state.setText(state)

    def update_fps(self):
        fps = self.frame_count
        self.frame_count = 0
        self.lbl_quality.setText('%d %s | %s' % (fps, t(self.lang, 'fps'), self.last_size or '-'))

    # ---------- control ----------
    def toggle_control(self, on):
        self._set_control_bar(on)
        if not on:
            self.control.close()
            self.lbl_state.setText(t(self.lang, 'control_off'))
            return
        if not self.target_ip or not security.is_trusted(self.target_ip):
            self.btn_control.setChecked(False)
            QMessageBox.information(self, t(self.lang, 'app_title'), t(self.lang, 'err_no_phone'))
            return
        ok = self.control.connect(self.target_ip, security.token_for(self.target_ip))
        if ok:
            self.lbl_state.setText(t(self.lang, 'control_on'))
        else:
            self.lbl_state.setText(t(self.lang, 'control_no_acc'))

    def _norm_pos(self, pos):
        if not getattr(self, '_img_off', None) or not getattr(self, '_img_size', None):
            return None
        ox, oy = self._img_off
        w, h = self._img_size
        x = (pos.x() - ox) / float(w)
        y = (pos.y() - oy) / float(h)
        if x < 0 or x > 1 or y < 0 or y > 1:
            return None
        return x, y

    def on_mouse_press(self, event):
        if not self.btn_control.isChecked():
            return
        p = self._norm_pos(event.position())
        if p:
            self.control.send({'t': 'down', 'x': p[0], 'y': p[1],
                               'right': self.chk_right.isChecked()})

    def on_mouse_move(self, event):
        if not self.btn_control.isChecked():
            return
        if not (event.buttons() & Qt.MouseButton.LeftButton):
            return
        p = self._norm_pos(event.position())
        if p:
            self.control.send({'t': 'move', 'x': p[0], 'y': p[1]})

    def on_mouse_release(self, event):
        if not self.btn_control.isChecked():
            return
        p = self._norm_pos(event.position())
        self.control.send({'t': 'up', 'x': p[0] if p else 0.5, 'y': p[1] if p else 0.5,
                           'right': self.chk_right.isChecked()})

    def keyPressEvent(self, event):
        if self.btn_control.isChecked():
            key = event.key()
            mapping = {Qt.Key.Key_Return: 'enter', Qt.Key.Key_Backspace: 'backspace',
                       Qt.Key.Key_Space: 'space', Qt.Key.Key_Tab: 'tab',
                       Qt.Key.Key_Escape: 'escape', Qt.Key.Key_Up: 'up',
                       Qt.Key.Key_Down: 'down', Qt.Key.Key_Left: 'left',
                       Qt.Key.Key_Right: 'right', Qt.Key.Key_Delete: 'delete',
                       Qt.Key.Key_Home: 'home', Qt.Key.Key_End: 'end',
                       Qt.Key.Key_PageUp: 'pageup', Qt.Key.Key_PageDown: 'pagedown'}
            if key in mapping:
                self.control.send({'t': 'key', 'k': mapping[key]})
            else:
                text = event.text()
                if text and len(text) == 1 and ord(text) >= 32:
                    self.control.send({'t': 'key', 'k': text})
            return
        super().keyPressEvent(event)

    # ---------- actions ----------
    def open_wifi_dialog(self):
        phones = security.load()['trusted_phones']
        dlg = WifiDialog(self, self.lang, phones, list(self.discovered.items()),
                         self.start_stream, self.forget_phone)
        self._wifi_dlg = dlg
        dlg.exec()

    def forget_phone(self):
        dlg = self.sender()
        while dlg and not isinstance(dlg, WifiDialog):
            dlg = dlg.parent()
        if dlg:
            ip = dlg.selected_ip()
            if ip:
                security.remove_trusted_phone(ip)
                dlg.refresh()

    def open_bluetooth(self):
        QMessageBox.information(self, t(self.lang, 'bt_title'), t(self.lang, 'bt_msg'))
        try:
            os.startfile('ms-settings:bluetooth')
        except Exception:
            pass

    def start_pc_view(self):
        ip = pc_stream_server.local_ip()
        self.lbl_state.setText('PC view server: http://%s:8080/' % ip)
        QMessageBox.information(self, t(self.lang, 'app_title'),
            'http://%s:8080/\n\n' % ip + t(self.lang, 'wifi_hint'))

    def toggle_pause(self):
        self.paused = not self.paused
        self.btn_pause.setText(t(self.lang, 'btn_resume') if self.paused else t(self.lang, 'btn_pause'))
        self.lbl_state.setText(t(self.lang, 'paused') if self.paused else t(self.lang, 'connected') if self.stream_client else t(self.lang, 'ready'))
        if not self.paused:
            self.redraw()
        else:
            self.screen.setPixmap(QPixmap())

    def toggle_fullscreen(self, on):
        if on:
            self.showFullScreen()
            self.btn_full.setText(t(self.lang, 'btn_window'))
        else:
            self.showNormal()
            self.btn_full.setText(t(self.lang, 'btn_fullscreen'))

    def disconnect_stream(self):
        if self.stream_client:
            self.stream_client.stop()
            self.stream_client = None

    def disconnect(self):
        self.disconnect_stream()
        self.control.close()
        self.target_ip = None
        self.pixmap = None
        self.screen.setPixmap(QPixmap())
        self.screen.setText(t(self.lang, 'no_stream'))
        self.lbl_state.setText(t(self.lang, 'disconnected'))
        self.lbl_device.setText('-')

    def change_quality(self, idx):
        security.set_quality({0: 70, 1: 55, 2: 40}[idx])

    def toggle_lang(self):
        self.lang = 'en' if self.lang == 'ar' else 'ar'
        security.set_lang(self.lang)
        self.apply_lang()

    def apply_lang(self):
        L = self.lang
        self.setWindowTitle(t(L, 'app_title'))
        self.btn_wifi.setText(t(L, 'btn_wifi'))
        self.btn_bluetooth.setText(t(L, 'btn_bluetooth'))
        self.btn_control.setText(t(L, 'btn_control'))
        self.btn_pcview.setText(t(L, 'btn_pc_view'))
        self.btn_pause.setText(t(L, 'btn_pause'))
        self.btn_disconnect.setText(t(L, 'btn_disconnect'))
        self.btn_owner.setText(t(L, 'btn_owner'))
        self.btn_lang.setText(t(L, 'btn_lang'))
        self.btn_back.setText(t(L, 'back'))
        self.btn_home.setText(t(L, 'home'))
        self.btn_recents.setText(t(L, 'recents'))
        self.chk_right.setText(t(L, 'right_click'))
        self.lbl_control_hint.setText(t(L, 'control_hint'))
        self.btn_full.setText(t(L, 'btn_window') if self.btn_full.isChecked() else t(L, 'btn_fullscreen'))
        self.setLayoutDirection(Qt.LayoutDirection.RightToLeft if L == 'ar' else Qt.LayoutDirection.LeftToRight)

    def closeEvent(self, event):
        self.disconnect_stream()
        self.control.close()
        event.accept()

def apply_dark_theme(app):
    app.setStyle('Fusion')
    pal = QPalette()
    pal.setColor(QPalette.ColorRole.Window, QColor(15, 22, 30))
    pal.setColor(QPalette.ColorRole.WindowText, QColor(230, 237, 243))
    pal.setColor(QPalette.ColorRole.Base, QColor(10, 15, 21))
    pal.setColor(QPalette.ColorRole.AlternateBase, QColor(15, 22, 30))
    pal.setColor(QPalette.ColorRole.ToolTipBase, QColor(230, 237, 243))
    pal.setColor(QPalette.ColorRole.ToolTipText, QColor(230, 237, 243))
    pal.setColor(QPalette.ColorRole.Text, QColor(230, 237, 243))
    pal.setColor(QPalette.ColorRole.Button, QColor(28, 40, 54))
    pal.setColor(QPalette.ColorRole.ButtonText, QColor(230, 237, 243))
    pal.setColor(QPalette.ColorRole.BrightText, QColor(255, 80, 80))
    pal.setColor(QPalette.ColorRole.Highlight, QColor(21, 101, 192))
    pal.setColor(QPalette.ColorRole.HighlightedText, QColor(255, 255, 255))
    app.setPalette(pal)

def main():
    app = QApplication(sys.argv)
    apply_dark_theme(app)
    lang = security.get_lang()
    app.setLayoutDirection(Qt.LayoutDirection.RightToLeft if lang == 'ar' else Qt.LayoutDirection.LeftToRight)
    win = MainWindow()
    win.show()
    sys.exit(app.exec())

if __name__ == '__main__':
    main()
