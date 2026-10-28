import json, os, secrets, threading

CONFIG_DIR = os.path.join(os.environ.get('APPDATA') or os.path.expanduser('~'), 'KhaledPhoneConnect')
CONFIG_FILE = os.path.join(CONFIG_DIR, 'config.json')
_lock = threading.Lock()

DEFAULTS = {
    "trusted_phones": [],
    "lang": "ar",
    "quality": 55,
    "auto_connect": True,
}

def load():
    with _lock:
        try:
            with open(CONFIG_FILE, 'r', encoding='utf-8') as f:
                data = json.load(f)
            cfg = dict(DEFAULTS)
            cfg.update(data)
            return cfg
        except Exception:
            return dict(DEFAULTS)

def save(cfg):
    with _lock:
        try:
            os.makedirs(CONFIG_DIR, exist_ok=True)
            with open(CONFIG_FILE, 'w', encoding='utf-8') as f:
                json.dump(cfg, f, ensure_ascii=False, indent=2)
        except Exception:
            pass

def new_token():
    return secrets.token_hex(16)

def new_pin():
    return '%06d' % secrets.randbelow(1000000)

def add_trusted_phone(ip, name, token):
    cfg = load()
    phones = cfg['trusted_phones']
    for p in phones:
        if p.get('ip') == ip:
            p['name'] = name
            p['token'] = token
            save(cfg)
            return
    phones.append({'ip': ip, 'name': name, 'token': token})
    save(cfg)

def remove_trusted_phone(ip):
    cfg = load()
    cfg['trusted_phones'] = [p for p in cfg['trusted_phones'] if p.get('ip') != ip]
    save(cfg)

def is_trusted(ip):
    return token_for(ip) is not None

def token_for(ip):
    for p in load()['trusted_phones']:
        if p.get('ip') == ip:
            return p.get('token')
    return None

def any_token_matches(token):
    if not token:
        return False
    return any(p.get('token') == token for p in load()['trusted_phones'])

def set_lang(lang):
    cfg = load(); cfg['lang'] = lang; save(cfg)

def get_lang():
    return load().get('lang', 'ar')

def set_quality(q):
    cfg = load(); cfg['quality'] = int(q); save(cfg)

def get_quality():
    return int(load().get('quality', 55))
