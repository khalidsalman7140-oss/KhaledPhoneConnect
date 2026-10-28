import socket, threading, time

BEACON_PORT = 19010
LISTEN_PORT = 19011

def get_local_ip():
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(('192.0.2.1', 80))
        ip = s.getsockname()[0]
        s.close()
        return ip
    except Exception:
        try:
            return socket.gethostbyname(socket.gethostname())
        except Exception:
            return '127.0.0.1'

def _targets():
    ips = set()
    local = get_local_ip()
    ips.add(local)
    parts = local.split('.')
    if len(parts) == 4:
        ips.add('.'.join(parts[:3]) + '.255')
    ips.add('255.255.255.255')
    return list(ips)

def start_beacon(pc_name, interval=2.0):
    def loop():
        sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
        payload = ('KPC2 PC %s %s' % (pc_name, get_local_ip())).encode('utf-8')
        while True:
            for ip in _targets():
                try:
                    sock.sendto(payload, (ip, BEACON_PORT))
                except Exception:
                    pass
            time.sleep(interval)
    t = threading.Thread(target=loop, daemon=True)
    t.start()
    return t

def listen(on_pc=None, on_phone=None, on_stream=None):
    def loop():
        sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        try:
            sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            sock.bind(('0.0.0.0', LISTEN_PORT))
        except Exception:
            return
        sock.settimeout(1.0)
        while True:
            try:
                data, addr = sock.recvfrom(4096)
            except socket.timeout:
                continue
            except Exception:
                break
            try:
                text = data.decode('utf-8', 'ignore')
                parts = text.split(' ')
                if len(parts) < 2 or parts[0] != 'KPC2':
                    continue
                kind = parts[1]
                ip = addr[0]
                if kind == 'PC' and on_pc:
                    name = ' '.join(parts[2:]) if len(parts) > 2 else 'PC'
                    on_pc(ip, name)
                elif kind == 'PHONE' and on_phone:
                    name = ' '.join(parts[2:]) if len(parts) > 2 else 'Phone'
                    on_phone(ip, name)
                elif kind == 'STREAM' and on_stream:
                    on_stream(ip)
            except Exception:
                pass
    t = threading.Thread(target=loop, daemon=True)
    t.start()
    return t
