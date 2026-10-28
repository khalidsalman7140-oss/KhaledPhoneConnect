# -*- coding: utf-8 -*-
# Connects to the Android app: reads the live screen stream (port 19000)
# and sends control events (port 19001). Reconnects automatically.
import json, socket, threading, time

STREAM_PORT = 19000
CONTROL_PORT = 19001

class StreamClient(threading.Thread):
    def __init__(self, ip, token, on_frame, on_status):
        super().__init__(daemon=True)
        self.ip = ip
        self.token = token
        self.on_frame = on_frame
        self.on_status = on_status
        self.stop_event = threading.Event()
        self.want = True

    def run(self):
        fail_count = 0
        while not self.stop_event.is_set() and self.want:
            sock = None
            try:
                self.on_status('connecting')
                sock = socket.create_connection((self.ip, STREAM_PORT), timeout=6)
                sock.settimeout(None)
                sock.sendall((json.dumps({'token': self.token}) + '\n').encode('utf-8'))
                self.on_status('connected')
                fail_count = 0
                while not self.stop_event.is_set() and self.want:
                    header = self._recv_exact(sock, 4)
                    if header is None:
                        break
                    n = int.from_bytes(header, 'big')
                    if n <= 0 or n > 8 * 1024 * 1024:
                        break
                    data = self._recv_exact(sock, n)
                    if data is None:
                        break
                    self.on_frame(data)
            except Exception as e:
                fail_count += 1
                self.on_status('error:%s' % e)
            finally:
                try:
                    if sock:
                        sock.close()
                except Exception:
                    pass
            if self.stop_event.is_set() or not self.want:
                break
            time.sleep(3)

    def _recv_exact(self, sock, n):
        data = b''
        while len(data) < n:
            try:
                chunk = sock.recv(n - len(data))
            except Exception:
                return None
            if not chunk:
                return None
            data += chunk
        return data

    def stop(self):
        self.want = False
        self.stop_event.set()

class ControlClient:
    def __init__(self):
        self.sock = None
        self.lock = threading.Lock()

    def connect(self, ip, token):
        try:
            s = socket.create_connection((ip, CONTROL_PORT), timeout=6)
            s.sendall((json.dumps({'token': token}) + '\n').encode('utf-8'))
            self.sock = s
            return True
        except Exception:
            self.sock = None
            return False

    def send(self, obj):
        with self.lock:
            if not self.sock:
                return
            try:
                self.sock.sendall((json.dumps(obj, ensure_ascii=False) + '\n').encode('utf-8'))
            except Exception:
                self.sock = None

    def close(self):
        with self.lock:
            try:
                if self.sock:
                    self.sock.close()
            except Exception:
                pass
            self.sock = None
