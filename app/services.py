"""Business logic: sanitization, room code generation, presence tracking."""
import random
from string import ascii_uppercase
from threading import Lock
import bleach

from . import models

_presence_lock = Lock()
_presence: dict[str, set[str]] = {}  # room_code -> set of session ids


def sanitize_message(text: str, max_len: int = 1000) -> str:
    """Strip HTML, collapse whitespace, enforce max length."""
    cleaned = bleach.clean(text or "", tags=[], attributes={}, strip=True).strip()
    return cleaned[:max_len]


def sanitize_username(name: str, max_len: int = 32) -> str:
    return bleach.clean(name or "", tags=[], strip=True).strip()[:max_len]


def generate_unique_code(length: int = 4, max_attempts: int = 50) -> str:
    for _ in range(max_attempts):
        code = "".join(random.choice(ascii_uppercase) for _ in range(length))
        if not models.room_exists(code):
            return code
    # Fallback to longer code; astronomically unlikely.
    return generate_unique_code(length + 1, max_attempts)


# ---------- presence ----------
def add_presence(room: str, sid: str) -> int:
    with _presence_lock:
        _presence.setdefault(room, set()).add(sid)
        return len(_presence[room])


def remove_presence(room: str, sid: str) -> int:
    with _presence_lock:
        members = _presence.get(room)
        if not members:
            return 0
        members.discard(sid)
        count = len(members)
        if count == 0:
            _presence.pop(room, None)
        return count


def online_count(room: str) -> int:
    with _presence_lock:
        return len(_presence.get(room, ()))
