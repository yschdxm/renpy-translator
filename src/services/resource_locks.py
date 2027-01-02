"""Locks for local resources shared by independent project worker threads.

The desktop service owns the data-root process lock. Only short publication or
resource acquisition stages hold these locks, never a user's decision or a build.
"""
from contextlib import contextmanager
import os
import threading
from weakref import WeakValueDictionary

_guard = threading.Lock()
_active = WeakValueDictionary()


@contextmanager
def exclusive(path, check=lambda: None):
    # On Windows resolve() races with creation of intermediate directories.
    # The service passes canonical roots. Derive a stable key without touching disk.
    key = os.path.normcase(os.path.abspath(path))
    with _guard:
        lock = _active.setdefault(key, threading.RLock())
    while not lock.acquire(timeout=.1):
        check()
    try:
        check()
        yield
    finally:
        lock.release()
