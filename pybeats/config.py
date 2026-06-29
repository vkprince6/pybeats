"""
pybeats/config.py
-----------------
A simple shared config object that the whole library reads from.

Think of it like a global light-switch panel:
  - _enabled   : is the sound system on or off?
  - _quiet      : if True, print nothing to the console
  - _env        : which environment we detected ('colab', 'jupyter', 'ipython', 'unknown')
"""

from dataclasses import dataclass, field


@dataclass
class _Config:
    """Mutable singleton that stores pybeats runtime state."""

    enabled: bool = False
    quiet: bool = False
    environment: str = "unknown"   # filled in by detector.py at enable() time

    # Internal: track whether we have already registered IPython hooks
    # so we never register them twice.
    hooks_registered: bool = False

    # Internal: flag to prevent double sound when both _custom_exc_handler
    # AND _on_post_run_cell fire for the same runtime error.
    exc_already_handled: bool = False


# The single shared instance — import this everywhere.
config = _Config()
