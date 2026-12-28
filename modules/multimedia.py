import ctypes

KEYS = {"volume_up": 175, "volume_down": 174, "mute": 173,
        "previous": 177, "next": 176, "play": 179, "screenshot": 44}


def send(action):
    user = ctypes.windll.user32
    if action == "lock":
        if not user.LockWorkStation():
            raise OSError("Blocco non disponibile")
        return
    key = KEYS[action]
    # Evento esteso di pressione e rilascio, anche per Stamp.
    user.keybd_event(key, 0, 1, 0)
    user.keybd_event(key, 0, 3, 0)
