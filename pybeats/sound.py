"""
pybeats/sound.py
----------------
Plays sounds. Handles all three environments gracefully.

HOW AUDIO WORKS IN EACH ENV
────────────────────────────
• Colab / Jupyter:
    IPython.display.Audio(data=<bytes>, autoplay=True) injects an <audio>
    HTML element that the browser plays automatically. We load the bundled
    .wav file as raw bytes and pass them in — no filesystem path needed,
    which makes this work even in read-only cloud environments.

• IPython terminal:
    We try to use the 'playsound' package if installed, then fall back to
    system commands (afplay on macOS, aplay on Linux, start on Windows).
    If none work, we silently skip — never crash the user's session.

• Unknown / plain Python:
    We print a friendly warning that pybeats needs IPython.

All public calls go through play_success() and play_error().
"""

from __future__ import annotations

import importlib.resources
import sys
from typing import Optional


# ── Asset loading ─────────────────────────────────────────────────────────────

def _load_asset_bytes(filename: str) -> Optional[bytes]:
    """
    Load a bundled audio file as raw bytes using importlib.resources.
    Works whether pybeats is installed as a wheel, editable install, or zip.
    Returns None if the file cannot be found (safe fallback).
    """
    try:
        # Python 3.9+ preferred API
        ref = importlib.resources.files("pybeats.assets").joinpath(filename)
        with importlib.resources.as_file(ref) as path:
            return path.read_bytes()
    except Exception:
        # Fallback for Python 3.8 and edge cases
        try:
            with importlib.resources.open_binary("pybeats.assets", filename) as f:
                return f.read()
        except Exception:
            return None


def _get_asset_path(filename: str) -> Optional[str]:
    """
    Return the filesystem path to a bundled asset (needed for system players).
    Returns None if path cannot be resolved.
    """
    try:
        ref = importlib.resources.files("pybeats.assets").joinpath(filename)
        with importlib.resources.as_file(ref) as path:
            return str(path)
    except Exception:
        return None


# ── Playback strategies ───────────────────────────────────────────────────────

def _play_via_ipython_display(audio_bytes: bytes, sample_rate: int = 22050) -> bool:
    """
    Use IPython.display.Audio to play audio in the browser (Colab / Jupyter).
    The autoplay=True flag makes the browser start playing immediately.
    Returns True if successful.
    """
    try:
        from IPython.display import Audio, display
        audio_widget = Audio(data=audio_bytes, rate=sample_rate, autoplay=True)
        display(audio_widget)
        return True
    except Exception:
        return False


def _play_via_system(filepath: str) -> bool:
    """
    Try OS-level audio commands for terminal IPython sessions.
    Returns True if a command was successfully dispatched.
    """
    import subprocess
    import os

    platform = sys.platform

    try:
        if platform == "darwin":
            subprocess.Popen(["afplay", filepath],
                             stdout=subprocess.DEVNULL,
                             stderr=subprocess.DEVNULL)
            return True
        elif platform.startswith("linux"):
            # aplay for WAV; try paplay (PulseAudio) as fallback
            for cmd in [["aplay", "-q", filepath], ["paplay", filepath]]:
                try:
                    subprocess.Popen(cmd,
                                     stdout=subprocess.DEVNULL,
                                     stderr=subprocess.DEVNULL)
                    return True
                except FileNotFoundError:
                    continue
        elif platform == "win32":
            # winsound is built-in on Windows
            import winsound
            winsound.PlaySound(filepath, winsound.SND_FILENAME | winsound.SND_ASYNC)
            return True
    except Exception:
        pass

    return False


def _play_via_playsound(filepath: str) -> bool:
    """
    Optional: use the 'playsound' pip package if installed.
    playsound 1.3.0 works cross-platform.
    """
    try:
        from playsound import playsound  # type: ignore
        playsound(filepath, block=False)
        return True
    except Exception:
        return False


# ── Public API ────────────────────────────────────────────────────────────────

def play_sound(sound_type: str, environment: str) -> None:
    """
    Core dispatcher.

    sound_type  : 'success' or 'error'
    environment : value from detector.detect_environment()

    Strategy:
      1. For colab/jupyter → use IPython.display.Audio (bytes mode, no path needed)
      2. For ipython terminal → try playsound, then system command
      3. For unknown → do nothing (avoid crashing plain scripts)
    """
    # Choose the right filename
    wav_file = f"{sound_type}.wav"

    if environment in ("colab", "jupyter"):
        audio_bytes = _load_asset_bytes(wav_file)
        if audio_bytes:
            _play_via_ipython_display(audio_bytes)
        # Silently ignore if asset is missing — never crash user's session

    elif environment == "ipython":
        filepath = _get_asset_path(wav_file)
        if filepath:
            # Try playsound first (most reliable cross-platform), then OS fallback
            if not _play_via_playsound(filepath):
                _play_via_system(filepath)

    # environment == 'unknown': do nothing


def play_success(environment: str) -> None:
    """Play the success sound for the given environment."""
    play_sound("success", environment)


def play_error(environment: str) -> None:
    """Play the error sound for the given environment."""
    play_sound("error", environment)
