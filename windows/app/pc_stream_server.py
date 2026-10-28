# -*- coding: utf-8 -*-
# View-only MJPEG stream of the PC screen, for the phone to watch.
# Requires a valid pairing token if any phone is trusted.
import io, threading, time, urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

try:
    import mss
    HAVE_MSS = True
except ImportError:
    HAVE_MSS = False

from PIL import Image
if not HAVE_MSS:
    from PIL import ImageGrab

import security

HTTP_PORT = 8080
_running = True
_frame_lock = threading.Lock()
_latest_jpeg = None

def _capture_loop():
    global _latest_jpeg
    if HAVE_MSS:
        with mss.mss() as sct:
            mon = sct.monitors[1]
            while _running:
                try:
                    shot = sct.grab(mon)
                    img = Image.frombytes('RGB', shot.size, shot.bgra, 'raw', 'BGRX')
                    buf = io.BytesIO()
                    img.save(buf, 'JPEG', quality=security.get_quality())
                    with _frame_lock:
                        _latest_jpeg = buf.getvalue()
                except Exception:
                    pass
                time.sleep(0.04)
    else:
        while _running:
            try:
                img = ImageGrab.grab().convert('RGB')
                buf = io.BytesIO()
                img.save(buf, 'JPEG', quality=security.get_quality())
                with _frame_lock:
                    _latest_jpeg = buf.getvalue()
            except Exception:
                pass
            time.sleep(0.12)

def _authorized(path):
    tokens = [p.get('token') for p in security.load()['trusted_phones']]
    tokens = [t for t in tokens if t]
    if not tokens:
        return True
    try:
        query = urllib.parse.urlparse(path).query
        params = urllib.parse.parse_qs(query)
        tok = (params.get('token') or [''])[0]
        return tok in tokens
    except Exception:
        return False

INDEX_HTML = u'''<!DOCTYPE html>
<html dir="rtl" lang="ar"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Khaled Phone Connect - View Only</title></head>
<body style="margin:0;background:#0d1117;color:#e6edf3;font-family:sans-serif;text-align:center">
<h3 style="margin:6px">Khaled Phone Connect - شاشة الكمبيوتر (مشاهدة فقط)</h3>
<img id="s" src="/stream" style="width:100vw;height:calc(100vh - 70px);object-fit:fill">
<div style="font-size:12px;color:#7ee">عرض مباشر - بدون تحكم</div>
<script>
var q = location.search;
var img = document.getElementById('s');
img.src = '/stream' + q;
</script>
</body></html>'''

class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        path = urllib.parse.urlparse(self.path).path
        if path.startswith('/stream'):
            if not _authorized(self.path):
                self.send_error(403, 'Pairing required')
                return
            self.send_response(200)
            self.send_header('Content-Type', 'multipart/x-mixed-replace; boundary=frame')
            self.end_headers()
            try:
                while _running:
                    with _frame_lock:
                        data = _latest_jpeg
                    if data:
                        head = b'--frame\r\nContent-Type: image/jpeg\r\nContent-Length: %d\r\n\r\n' % len(data)
                        self.wfile.write(head + data + b'\r\n')
                        self.wfile.flush()
                    time.sleep(0.04)
            except Exception:
                pass
        else:
            if not _authorized(self.path):
                self.send_error(403, 'Pairing required')
                return
            body = INDEX_HTML.encode('utf-8')
            self.send_response(200)
            self.send_header('Content-Type', 'text/html; charset=utf-8')
            self.send_header('Content-Length', str(len(body)))
            self.end_headers()
            try:
                self.wfile.write(body)
            except Exception:
                pass

    def log_message(self, *a):
        pass

_started = False

def start():
    global _started
    if _started:
        return
    _started = True
    threading.Thread(target=_capture_loop, daemon=True).start()
    srv = ThreadingHTTPServer(('0.0.0.0', HTTP_PORT), Handler)
    threading.Thread(target=srv.serve_forever, daemon=True).start()

def local_ip():
    try:
        import discovery
        return discovery.get_local_ip()
    except Exception:
        return '127.0.0.1'
