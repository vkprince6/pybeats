"""
pybeats/detector.py
-------------------
Figures out WHERE pybeats is running so the sound system picks
the right playback method.

The three environments we care about:

  colab   → Google Colab (runs in a browser, no speakers directly accessible,
             must use IPython.display.Audio with autoplay HTML trick)

  jupyter → Classic Jupyter Notebook or JupyterLab running locally
             (same IPython.display.Audio approach works here too)

  ipython → Plain IPython terminal / QtConsole (no HTML output,
             so we try a system-level audio player as fallback)

  unknown → Vanilla Python script — IPython isn't available at all,
             hooks can't be registered.
"""


def detect_environment() -> str:
    """
    Return one of: 'colab', 'jupyter', 'ipython', 'unknown'.
    Checks are ordered from most-specific to least-specific.
    """
    try:
        # Google Colab always has this module available
        import google.colab  # noqa: F401
        return "colab"
    except ImportError:
        pass

    try:
        from IPython import get_ipython
        shell = get_ipython()

        if shell is None:
            # IPython is installed but we are NOT inside an interactive session
            return "unknown"

        shell_type = type(shell).__name__

        # ZMQInteractiveShell is used by both Jupyter Notebook and JupyterLab
        if "ZMQInteractiveShell" in shell_type:
            return "jupyter"

        # TerminalInteractiveShell is plain IPython in a terminal
        if "TerminalInteractiveShell" in shell_type:
            return "ipython"

        # Anything else that has a shell (e.g. embedded IPython)
        return "ipython"

    except ImportError:
        return "unknown"


def is_ipython_available() -> bool:
    """Quick check: can we use IPython at all?"""
    try:
        from IPython import get_ipython
        return get_ipython() is not None
    except ImportError:
        return False
