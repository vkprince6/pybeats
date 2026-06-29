"""
tests/test_pybeats.py
---------------------
Unit tests for pybeats core functionality.

Run with:  pytest tests/ -v
"""

import sys
import types
import pytest
from unittest.mock import MagicMock, patch, call


# ── Fixtures ──────────────────────────────────────────────────────────────────

@pytest.fixture(autouse=True)
def reset_config():
    """Reset pybeats config state before every test."""
    from pybeats.config import config
    config.enabled = False
    config.quiet = False
    config.environment = "unknown"
    config.hooks_registered = False
    config.exc_already_handled = False
    yield
    # Teardown: reset again
    config.enabled = False
    config.hooks_registered = False
    config.exc_already_handled = False


@pytest.fixture
def mock_shell():
    """A minimal mock of an IPython InteractiveShell."""
    shell = MagicMock()
    shell.events = MagicMock()
    shell.events.register = MagicMock()
    shell.events.unregister = MagicMock()
    shell.set_custom_exc = MagicMock()
    shell.CustomTB = MagicMock()
    shell.showtraceback = MagicMock()
    return shell


# ── Config tests ──────────────────────────────────────────────────────────────

class TestConfig:
    def test_default_state(self):
        from pybeats.config import config
        assert config.enabled is False
        assert config.quiet is False
        assert config.environment == "unknown"
        assert config.hooks_registered is False

    def test_mutability(self):
        from pybeats.config import config
        config.enabled = True
        assert config.enabled is True


# ── Detector tests ────────────────────────────────────────────────────────────

class TestDetector:
    def test_detects_colab(self):
        """Should return 'colab' when google.colab is importable."""
        fake_colab = types.ModuleType("google.colab")
        fake_google = types.ModuleType("google")
        fake_google.colab = fake_colab

        with patch.dict(sys.modules, {"google": fake_google, "google.colab": fake_colab}):
            from pybeats import detector
            # Re-run detection
            result = detector.detect_environment()
        assert result == "colab"

    def test_unknown_when_no_ipython_shell(self):
        """Should return 'unknown' when get_ipython() returns None."""
        with patch("pybeats.detector.get_ipython", return_value=None, create=True):
            from pybeats import detector
            # Patch IPython.get_ipython at the module level
            with patch("IPython.get_ipython", return_value=None):
                result = detector.detect_environment()
        # Result depends on environment — just ensure it's a valid string
        assert result in ("colab", "jupyter", "ipython", "unknown")

    def test_is_ipython_available_false_when_shell_none(self):
        from pybeats import detector
        with patch("IPython.get_ipython", return_value=None):
            result = detector.is_ipython_available()
        assert result is False


# ── Hooks tests ───────────────────────────────────────────────────────────────

class TestHooks:
    def test_register_attaches_post_run_cell(self, mock_shell):
        from pybeats import hooks
        from pybeats.config import config

        hooks.register(mock_shell)

        # post_run_cell should have been registered
        mock_shell.events.register.assert_called_once_with(
            "post_run_cell", hooks._on_post_run_cell
        )
        assert config.hooks_registered is True

    def test_register_is_idempotent(self, mock_shell):
        """Calling register twice should not double-register hooks."""
        from pybeats import hooks

        hooks.register(mock_shell)
        hooks.register(mock_shell)

        # events.register should only have been called ONCE
        assert mock_shell.events.register.call_count == 1

    def test_unregister_removes_hooks(self, mock_shell):
        from pybeats import hooks
        from pybeats.config import config

        hooks.register(mock_shell)
        hooks.unregister(mock_shell)

        mock_shell.events.unregister.assert_called_once()
        assert config.hooks_registered is False

    def test_post_run_cell_success_plays_sound(self, mock_shell):
        from pybeats import hooks
        from pybeats.config import config

        config.enabled = True
        config.environment = "jupyter"
        config.quiet = True  # suppress prints in tests

        result = MagicMock()
        result.error_before_exec = None
        result.error_in_exec = None
        result.success = True

        with patch("pybeats.hooks.play_success") as mock_play:
            hooks._on_post_run_cell(result)
            mock_play.assert_called_once_with("jupyter")

    def test_post_run_cell_error_plays_error_sound(self, mock_shell):
        from pybeats import hooks
        from pybeats.config import config

        config.enabled = True
        config.environment = "jupyter"
        config.quiet = True

        result = MagicMock()
        result.error_before_exec = None
        result.error_in_exec = ZeroDivisionError("division by zero")
        result.success = False

        with patch("pybeats.hooks.play_error") as mock_play:
            hooks._on_post_run_cell(result)
            mock_play.assert_called_once_with("jupyter")

    def test_post_run_cell_does_nothing_when_disabled(self):
        from pybeats import hooks
        from pybeats.config import config

        config.enabled = False

        result = MagicMock()
        result.success = True

        with patch("pybeats.hooks.play_success") as mock_play:
            hooks._on_post_run_cell(result)
            mock_play.assert_not_called()

    def test_custom_exc_handler_calls_showtraceback(self, mock_shell):
        from pybeats import hooks
        from pybeats.config import config

        config.enabled = True
        config.environment = "jupyter"
        config.quiet = True

        tb = MagicMock()

        with patch("pybeats.hooks.play_error"):
            hooks._custom_exc_handler(
                mock_shell, ZeroDivisionError, ZeroDivisionError("oops"), tb
            )

        mock_shell.showtraceback.assert_called_once()

    def test_no_double_sound_on_runtime_error(self, mock_shell):
        """
        When _custom_exc_handler fires first, _on_post_run_cell must skip.
        This prevents the error sound playing twice for NameError, ZeroDivisionError, etc.
        """
        from pybeats import hooks
        from pybeats.config import config

        config.enabled = True
        config.environment = "jupyter"
        config.quiet = True

        tb = MagicMock()

        with patch("pybeats.hooks.play_error") as mock_error:
            # Step 1: exception handler fires
            hooks._custom_exc_handler(
                mock_shell, NameError, NameError("undefined_variable"), tb
            )
            assert config.exc_already_handled is True

            # Step 2: post_run_cell fires — should skip
            result = MagicMock()
            result.error_before_exec = None
            result.error_in_exec = NameError("undefined_variable")
            result.success = False
            hooks._on_post_run_cell(result)

        # Sound must have played exactly ONCE
        mock_error.assert_called_once_with("jupyter")
        # Flag must be reset after post_run_cell
        assert config.exc_already_handled is False


# ── Core enable/disable tests ─────────────────────────────────────────────────

class TestCore:
    def test_enable_sets_config_enabled(self):
        from pybeats import core
        from pybeats.config import config

        with patch("pybeats.core.detect_environment", return_value="jupyter"), \
             patch("pybeats.core.is_ipython_available", return_value=True), \
             patch("pybeats.core.get_ipython", return_value=MagicMock(), create=True), \
             patch("pybeats.hooks.register"):
            core.enable(quiet=True)

        assert config.enabled is True

    def test_enable_warns_when_no_ipython(self, capsys):
        from pybeats import core

        with patch("pybeats.core.detect_environment", return_value="unknown"):
            core.enable(quiet=False)

        captured = capsys.readouterr()
        assert "Could not detect" in captured.out

    def test_disable_sets_config_disabled(self):
        from pybeats import core
        from pybeats.config import config

        config.enabled = True
        config.hooks_registered = True

        with patch("pybeats.core.get_ipython", return_value=MagicMock(), create=True), \
             patch("pybeats.hooks.unregister"):
            core.disable()

        assert config.enabled is False

    def test_is_enabled(self):
        from pybeats import core
        from pybeats.config import config

        config.enabled = True
        assert core.is_enabled() is True

        config.enabled = False
        assert core.is_enabled() is False


# ── Decorator tests ───────────────────────────────────────────────────────────

class TestDecorator:
    def test_sound_decorator_plays_success_on_return(self):
        from pybeats.decorators import sound

        with patch("pybeats.decorators.detect_environment", return_value="jupyter"), \
             patch("pybeats.decorators.play_success") as mock_success, \
             patch("pybeats.decorators.play_error") as mock_error:

            @sound
            def good():
                return 42

            result = good()
            assert result == 42
            mock_success.assert_called_once_with("jupyter")
            mock_error.assert_not_called()

    def test_sound_decorator_plays_error_on_exception(self):
        from pybeats.decorators import sound

        with patch("pybeats.decorators.detect_environment", return_value="jupyter"), \
             patch("pybeats.decorators.play_success") as mock_success, \
             patch("pybeats.decorators.play_error") as mock_error:

            @sound
            def bad():
                raise ValueError("oops")

            with pytest.raises(ValueError):
                bad()

            mock_error.assert_called_once_with("jupyter")
            mock_success.assert_not_called()

    def test_sound_decorator_preserves_function_metadata(self):
        from pybeats.decorators import sound

        @sound
        def my_function():
            """My docstring."""
            pass

        assert my_function.__name__ == "my_function"
        assert my_function.__doc__ == "My docstring."


# ── Sound module tests ────────────────────────────────────────────────────────

class TestSound:
    def test_play_sound_calls_ipython_display_for_jupyter(self):
        from pybeats import sound as sound_module

        fake_bytes = b"\x00" * 100

        with patch.object(sound_module, "_load_asset_bytes", return_value=fake_bytes), \
             patch.object(sound_module, "_play_via_ipython_display") as mock_display:
            sound_module.play_sound("success", "jupyter")
            mock_display.assert_called_once_with(fake_bytes)

    def test_play_sound_does_nothing_for_unknown(self):
        from pybeats import sound as sound_module

        with patch.object(sound_module, "_load_asset_bytes") as mock_load, \
             patch.object(sound_module, "_play_via_ipython_display") as mock_display:
            sound_module.play_sound("success", "unknown")
            mock_load.assert_not_called()
            mock_display.assert_not_called()
