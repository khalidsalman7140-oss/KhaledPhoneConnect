# -*- coding: utf-8 -*-
# Pairing server on port 19002: accepts requests from the phone,
# shows a verification PIN on the phone, asks the PC user for consent.
import json, queue, threading

PORT = 19002

class PendingPair:
    def __init__(self, name, ip, pin, sock):
        self.name = name
        self.ip = ip
        self.pin = pin
        self.sock = sock

    def respond(self, accepted, token=None, pc_name='PC'):
        try:
            if accepted:
                msg = {'op': 'paired', 'token': token, 'pc_name': pc_name}
            else:
                msg = {'op': 'rejected'}
            self.sock.sendall((json.dumps(msg) + '\n').encode('utf-8'))
        except Exception:
            pass
        finally:
            try:
                self.sock.close()
            except Exception:
                pass

class PairingServer(threading.Thread):
    def __init__(self, on_request):
        # on_request(pending_pair) called from a worker thread (put in queue / emit signal)
        super().__init__(daemon=True)
        self.on_request = on_request
        self.stop_event = threading.Event()

    def run(self):
        import socket as _s
        try:
            srv = _s.socket(_s.AF_INET, _s.SOCK_STREAM)
            srv.setsockopt(_s.SOL_SOCKET, _s.SO_REUSEADDR, 1)
            srv.bind(('0.0.0.0', PORT))
            srv.listen(5)
            srv.settimeout(1.0)
        except Exception:
            return
        while not self.stop_event.is_set():
            try:
                client, addr = srv.accept()
            except _s.timeout:
                continue
            except Exception:
                break
            threading.Thread(target=self._handle, args=(client, addr[0]), daemon=True).start()

    def _handle(self, client, ip):
        import security
        try:
            f = client.makefile('r', encoding='utf-8')
            line = f.readline()
            req = json.loads(line.strip()) if line.strip() else {}
            if req.get('op') != 'pair':
                client.close()
                return
            name = str(req.get('name', 'Phone'))[:60]
            pin = security.new_pin()
            pending = PendingPair(name, ip, pin, client)
            client.sendall((json.dumps({'op': 'show_pin', 'pin': pin}) + '\n').encode('utf-8'))
            self.on_request(pending)
        except Exception:
            try:
                client.close()
            except Exception:
                pass
