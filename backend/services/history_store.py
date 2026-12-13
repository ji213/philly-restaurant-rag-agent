"""
Conversation history for /api/chat.

The rest of the app only talks to the HistoryStore interface, so a shared store
(Redis) can replace the in-memory one later without changing any chat code.
"""

import threading
import time
from collections import OrderedDict
from typing import Callable, List, Optional, Protocol, Tuple

from config import settings
from models.schemas import ChatMessage


class HistoryStore(Protocol):
    """What any history backend must provide."""

    def get(self, session_id: str) -> List[ChatMessage]:
        """Return the session's messages, oldest first ([] for an unknown or expired session)."""
        ...

    def append_turn(self, session_id: str, user_msg: ChatMessage, assistant_msg: ChatMessage) -> None:
        """Save one completed turn. Both messages are saved together, never one without the other."""
        ...


class InMemoryHistoryStore:
    """
    History kept in this process's memory.

    Works for one server process only: a restart forgets every session, and a
    second process would not see the first one's sessions.
    """

    def __init__(
        self,
        max_messages: int = 20,
        ttl_seconds: float = 24 * 3600,
        max_sessions: int = 1000,
        clock: Callable[[], float] = time.monotonic,
    ):
        # session_id -> (last_used, messages). Least recently used sessions sit at the front.
        self._sessions: "OrderedDict[str, Tuple[float, List[ChatMessage]]]" = OrderedDict()
        # FastAPI runs plain `def` endpoints on several threads, so every access takes this lock
        self._lock = threading.Lock()
        self._max_messages = max_messages
        self._ttl = ttl_seconds
        self._max_sessions = max_sessions
        self._clock = clock  # injectable so tests can move time forward without sleeping

    def _evict_expired(self, now: float) -> None:
        # The oldest session is first, so stop at the first one that is still fresh
        while self._sessions:
            _, (last_used, _) = next(iter(self._sessions.items()))
            if now - last_used <= self._ttl:
                break
            self._sessions.popitem(last=False)

    def get(self, session_id: str) -> List[ChatMessage]:
        with self._lock:
            self._evict_expired(self._clock())
            entry = self._sessions.get(session_id)
            # return a copy so callers cannot change the stored list
            return list(entry[1]) if entry else []

    def append_turn(self, session_id: str, user_msg: ChatMessage, assistant_msg: ChatMessage) -> None:
        with self._lock:
            now = self._clock()
            self._evict_expired(now)
            _, messages = self._sessions.pop(session_id, (now, []))
            messages = (messages + [user_msg, assistant_msg])[-self._max_messages:]
            # re-inserting puts the session at the end, marking it most recently used
            self._sessions[session_id] = (now, messages)
            while len(self._sessions) > self._max_sessions:
                self._sessions.popitem(last=False)

    def __len__(self) -> int:
        with self._lock:
            return len(self._sessions)


_store: Optional[HistoryStore] = None


def get_history_store() -> HistoryStore:
    """The app's single history store, created from settings on first use."""
    global _store
    if _store is None:
        _store = InMemoryHistoryStore(
            max_messages=settings.HISTORY_MAX_MESSAGES,
            ttl_seconds=settings.HISTORY_TTL_S,
            max_sessions=settings.HISTORY_MAX_SESSIONS,
        )
    return _store
