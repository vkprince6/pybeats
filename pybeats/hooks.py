"""
pybeats/hooks.py
----------------
THE MOST IMPORTANT FILE IN PYBEATS.

This module teaches IPython to call our sound functions automatically
after every cell execution — without the user having to do anything
other than call pybeats.enable() once.

HOW IPYTHON EVENTS WORK (beginner explanation)
───────────────────────────────────────────────
IPython has an internal "event bus". After every cell runs, it fires
an event called "post_run_cell". We can register a listener function
that IPython will call automatically whenever that event fires.

The listener receives an ExecutionResult object that tells us:
  - Did the cell succeed?
  - Did it raise an exception?
  - What was the exception type?

There is also a separate hook for SYNTAX ERRORS. Syntax errors are
caught before execution even starts, so they never reach post_run_cell.
IPython lets us override set_custom_exc() to intercept those too.

REGISTRATION FLOW
─────────────────
  pybeats.enable()
      └── hooks.register(shell)
              ├── shell.events.register('post_run_cell', _on_post_run_cell)
              └── shell.set_custom_exc((Exception,), _custom_exc_handler)

UNREGISTRATION FLOW
───────────────────
  pybeats.disable()
      └── hooks.unregister(shell)
              ├── shell.events.unregister('post_run_cell', _on_post_run_cell)
              └── shell.set_custom_exc((Exception,), shell.CustomTB)  ← restore default

DOUBLE-SOUND FIX
────────────────
For runtime errors (NameError, ZeroDivisionError, etc.), BOTH hooks fire:
  1. _custom_exc_handler  → called first by IPython's exception machinery
  2. _on_post_run_cell    → called after, sees error_in_exec is not None

Without coordination this plays the error sound twice.
Fix: _custom_exc_handler sets config.exc_already_handled = True.
     _on_post_run_cell checks the flag, skips if set, then resets it.

SyntaxError is ONLY caught by _custom_exc_handler (never reaches post_run_cell),
so it plays exactly once regardless.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from pybeats.config import config
from pybeats.sound import play_success, play_error

if TYPE_CHECKING:
    from IPython.core.interactiveshell import InteractiveShell


# ── Event handler: fires after EVERY cell run ─────────────────────────────────

def _on_post_run_cell(result) -> None:
    """
    IPython calls this automatically after every cell executes.

    `result` is an IPython ExecutionResult object with these key attributes:
      result.error_before_exec  → exception raised BEFORE execution (rare)
      result.error_in_exec      → exception raised DURING execution
      result.success            → bool: True if no exception

    We check for errors first, then success.
    The config guard at the top means if pybeats.disable() was called,
    this handler is still registered but simply does nothing.
    """
    if not config.enabled:
        return

    # If _custom_exc_handler already handled this error, skip — don't double-play.
    if config.exc_already_handled:
        config.exc_already_handled = False  # reset for next cell
        return

    # Did something go wrong?
    if result.error_before_exec is not None or result.error_in_exec is not None:
        if not config.quiet:
            exc = result.error_before_exec or result.error_in_exec
            print(f"[pybeats] ❌ {type(exc).__name__}")
        play_error(config.environment)
        return

    # All good — play success sound
    if result.success:
        if not config.quiet:
            print("[pybeats] ✅")
        play_success(config.environment)


# ── Custom exception handler: catches SyntaxErrors & bare exceptions ──────────

# We keep a reference to IPython's original exception handler so we can
# restore it when pybeats.disable() is called.
_original_exc_handler = None


def _custom_exc_handler(shell, etype, evalue, tb, tb_offset=None):
    """
    IPython calls this when an unhandled exception occurs, INCLUDING SyntaxError.

    Parameters mirror what IPython expects for set_custom_exc callbacks:
      shell      : the InteractiveShell instance
      etype      : exception class  (e.g. ZeroDivisionError)
      evalue     : exception instance
      tb         : traceback object
      tb_offset  : internal IPython offset hint (pass through)

    After playing the sound, we MUST call shell.showtraceback() so the
    user still sees the error message. Never suppress errors silently.

    We also set config.exc_already_handled = True so that _on_post_run_cell
    (which fires right after) knows to skip — otherwise the same error
    plays two sounds.
    """
    if config.enabled:
        if not config.quiet:
            print(f"[pybeats] ❌ {etype.__name__}")
        play_error(config.environment)
        config.exc_already_handled = True  # signal post_run_cell to skip

    # Always show the original traceback — this is critical UX
    shell.showtraceback((etype, evalue, tb), tb_offset=tb_offset)


# ── Registration / unregistration ─────────────────────────────────────────────

def register(shell: "InteractiveShell") -> None:
    """
    Attach pybeats hooks to the given IPython shell instance.
    Safe to call multiple times — checks hooks_registered flag.
    """
    global _original_exc_handler

    if config.hooks_registered:
        return  # Already registered — don't double-register

    # 1. Register the post_run_cell event listener
    shell.events.register("post_run_cell", _on_post_run_cell)

    # 2. Save the current exception handler so we can restore it on disable()
    _original_exc_handler = getattr(shell, "CustomTB", None)

    # 3. Override the exception handler with ours
    #    The first argument is a tuple of exception TYPES we want to intercept.
    #    (Exception,) means "catch everything".
    shell.set_custom_exc((Exception,), _custom_exc_handler)

    config.hooks_registered = True


def unregister(shell: "InteractiveShell") -> None:
    """
    Detach pybeats hooks from the IPython shell.
    Restores the original exception handler.
    """
    global _original_exc_handler

    if not config.hooks_registered:
        return  # Nothing to unregister

    # 1. Remove the post_run_cell listener
    try:
        shell.events.unregister("post_run_cell", _on_post_run_cell)
    except ValueError:
        pass  # Already removed — that's fine

    # 2. Restore original exception handler
    if _original_exc_handler is not None:
        shell.set_custom_exc((Exception,), _original_exc_handler)
    else:
        # Reset to IPython's built-in default
        shell.set_custom_exc((), None)

    config.hooks_registered = False
    _original_exc_handler = None
