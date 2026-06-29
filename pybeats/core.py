"""
pybeats/core.py
---------------
The controller layer.

enable() and disable() are the only two functions the user ever calls.
Everything else (detection, hooks, sounds) happens automatically.

WHAT ENABLE() DOES (step by step)
───────────────────────────────────
  1. Detect which environment we're in (Colab? Jupyter? IPython terminal?)
  2. Check that IPython is actually available — if not, warn and bail out
  3. Get the current IPython shell instance
  4. Register the post_run_cell event listener and custom exception hook
  5. Set config.enabled = True so the handlers actually play sounds
  6. Print a friendly confirmation (unless quiet mode is on)

WHAT DISABLE() DOES
────────────────────
  1. Set config.enabled = False (handlers keep running but do nothing)
  2. Unregister the hooks to keep things clean
  3. Print a confirmation

WHY WE KEEP HOOKS REGISTERED EVEN WHEN DISABLED
─────────────────────────────────────────────────
We could unregister hooks on disable() and re-register on enable().
But the simpler approach is: hooks stay attached, and the first line of
each handler checks `config.enabled`. This avoids edge cases where rapid
enable/disable cycles cause double-registration bugs.
(We DO unregister on explicit disable() for cleanliness, but it's optional.)
"""

from __future__ import annotations

from pybeats.config import config
from pybeats.detector import detect_environment, is_ipython_available
from pybeats import hooks


def enable(quiet: bool = False) -> None:
    """
    Activate pybeats sound feedback for all future cell executions.

    Parameters
    ----------
    quiet : bool
        If True, suppress the ✅ / ❌ console labels (sounds still play).
        Default is False.

    Example
    -------
    >>> import pybeats
    >>> pybeats.enable()          # normal mode
    >>> pybeats.enable(quiet=True) # sounds only, no console text
    """
    config.quiet = quiet

    # ── Step 1: Detect environment ──
    env = detect_environment()
    config.environment = env

    if env == "unknown":
        print(
            "[pybeats] ⚠️  Could not detect an IPython environment.\n"
            "           pybeats requires Jupyter, Google Colab, or IPython.\n"
            "           Sound hooks were NOT registered."
        )
        return

    # ── Step 2: Get IPython shell ──
    if not is_ipython_available():
        print("[pybeats] ⚠️  IPython is not available. Cannot register hooks.")
        return

    from IPython import get_ipython
    shell = get_ipython()

    if shell is None:
        print("[pybeats] ⚠️  No active IPython shell found.")
        return

    # ── Step 3: Register hooks ──
    hooks.register(shell)

    # ── Step 4: Activate ──
    config.enabled = True

    if not quiet:
        env_label = {
            "colab":   "Google Colab",
            "jupyter": "Jupyter Notebook / Lab",
            "ipython": "IPython terminal",
        }.get(env, env)
        print(
            f"[pybeats] 🎵 Sound feedback enabled ({env_label}).\n"
            f"           ✅ = successful execution  |  ❌ = exception\n"
            f"           Call pybeats.disable() to turn off."
        )


def disable() -> None:
    """
    Deactivate pybeats sound feedback.

    Hooks are unregistered and the original IPython exception handler
    is restored. Calling enable() again re-activates everything.

    Example
    -------
    >>> pybeats.disable()
    """
    if not config.enabled and not config.hooks_registered:
        print("[pybeats] ℹ️  pybeats is already disabled.")
        return

    # Unregister hooks if we have an active shell
    try:
        from IPython import get_ipython
        shell = get_ipython()
        if shell is not None:
            hooks.unregister(shell)
    except ImportError:
        pass

    config.enabled = False

    if not config.quiet:
        print("[pybeats] 🔇 Sound feedback disabled.")


def is_enabled() -> bool:
    """Return True if pybeats is currently active."""
    return config.enabled


def status() -> None:
    """Print a summary of the current pybeats configuration."""
    print(
        f"[pybeats] Status\n"
        f"  enabled     : {config.enabled}\n"
        f"  environment : {config.environment}\n"
        f"  quiet mode  : {config.quiet}\n"
        f"  hooks active: {config.hooks_registered}"
    )
