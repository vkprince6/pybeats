"""
pybeats-by-veera
================
Automatic sound feedback for Python code execution in Jupyter / Colab / IPython.

Quick start
-----------
    import pybeats
    pybeats.enable()

    10 + 5   # ✅ plays success sound
    1 / 0    # ❌ plays error sound

    pybeats.disable()   # turn off

Public API
----------
  enable(quiet=False) → activates sound hooks on the current IPython shell
  disable()           → deactivates sound hooks
  is_enabled()        → bool: current state
  status()            → prints a summary of current config
  sound               → decorator: @pybeats.sound wraps any function

Environment support
-------------------
  ✓ Google Colab
  ✓ Jupyter Notebook / JupyterLab
  ✓ IPython terminal
  ✗ Plain Python scripts (graceful no-op with warning)
"""

__version__ = "0.1.3"
__author__ = "Veerakumar"
__license__ = "MIT"

# ── Public API imports ────────────────────────────────────────────────────────

from pybeats.core import enable, disable, is_enabled, status
from pybeats.decorators import sound

# ── What `from pybeats import *` exports ─────────────────────────────────────
__all__ = [
    "enable",
    "disable",
    "is_enabled",
    "status",
    "sound",
    "__version__",
]
