import os
import yaml
import time
import threading
from scrapli import Scrapli

sessions = {}
session_last_used = {}
session_locks = {}
global_lock = threading.Lock()
SESSION_TIMEOUT = 300  # 5 minutes

# Valid keys accepted by Scrapli's constructor
VALID_SCRAPLI_KEYS = {
    "host", "port", "auth_username", "auth_password", "auth_private_key",
    "auth_private_key_passphrase", "auth_secondary", "auth_strict_key",
    "auth_bypass", "timeout_socket", "timeout_transport", "timeout_ops",
    "platform", "transport", "transport_options", "channel_lock"
}


def get_device_lock(device_key):
    """Returns a dedicated thread lock for each device."""
    with global_lock:
        if device_key not in session_locks:
            session_locks[device_key] = threading.Lock()
        return session_locks[device_key]


def load_devices(path="devices.yaml"):
    with open(path, "r") as f:
        raw = yaml.safe_load(f)

    def expand(value):
        if isinstance(value, str) and value.startswith("${") and value.endswith("}"):
            env_var = value[2:-1]
            return os.getenv(env_var)
        return value

    for group in raw.values():
        for device in group.values():
            for key, val in device.items():
                device[key] = expand(val)

    return raw


def get_session(device_key, device_params, force_new=False):
    now = time.time()

    if not force_new and device_key in sessions:
        if now - session_last_used.get(device_key, 0) < SESSION_TIMEOUT:
            session_last_used[device_key] = now
            return sessions[device_key]

    # Close stale session if present
    if device_key in sessions:
        try:
            sessions[device_key].close()
        except Exception:
            pass
        sessions.pop(device_key, None)
        session_last_used.pop(device_key, None)

    # Filter out custom keys like 'name' and 'category' before passing to Scrapli
    clean_params = {k: v for k, v in device_params.items()
                    if k in VALID_SCRAPLI_KEYS}
    clean_params.setdefault("timeout_socket", 3.0)
    clean_params.setdefault("timeout_transport", 3.0)
    clean_params.setdefault("timeout_ops", 5.0)

    conn = Scrapli(**clean_params)
    conn.open()

    sessions[device_key] = conn
    session_last_used[device_key] = now
    return conn


def cleanup_sessions():
    now = time.time()
    for key in list(sessions.keys()):
        lock = get_device_lock(key)
        if lock.acquire(blocking=False):
            try:
                if now - session_last_used.get(key, 0) > SESSION_TIMEOUT:
                    try:
                        sessions[key].close()
                    except Exception:
                        pass
                    sessions.pop(key, None)
                    session_last_used.pop(key, None)
            finally:
                lock.release()


def cleanup_worker():
    while True:
        time.sleep(60)
        cleanup_sessions()


threading.Thread(target=cleanup_worker, daemon=True).start()