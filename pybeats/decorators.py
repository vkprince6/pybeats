"""
pybeats/decorators.py
---------------------
BONUS FEATURE: @pybeats.sound decorator

Wraps any function so it plays a sound on return (success) or exception (error).
This works even WITHOUT pybeats.enable() — it is completely standalone.

Usage
-----
    import pybeats

    @pybeats.sound
    def risky_function():
        return 1 / 0   # plays error sound

    @pybeats.sound
    def safe_function():
        return 42      # plays success sound

The decorator auto-detects the environment each call, so it works in
Colab, Jupyter, or a plain IPython session without any extra setup.
"""

from __future__ import annotations

import functools
from typing import Callable, Any

from pybeats.detector import detect_environment
from pybeats.sound import play_success, play_error


def sound(func: Callable) -> Callable:
    """
    Decorator that plays a sound based on whether the wrapped function
    succeeds or raises an exception.

    Can be used with or without pybeats.enable() — it's self-contained.

    Parameters
    ----------
    func : callable
        Any regular Python function.

    Returns
    -------
    callable
        The wrapped function with sound feedback added.
    """
    @functools.wraps(func)
    def wrapper(*args: Any, **kwargs: Any) -> Any:
        env = detect_environment()
        try:
            result = func(*args, **kwargs)
            play_success(env)
            return result
        except Exception:
            play_error(env)
            raise  # Re-raise so the caller still sees the exception

    return wrapper
