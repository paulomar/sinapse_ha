"""Basic CLI smoke tests."""

from sinapse_cli.cli import main


def test_cli_help_returns_zero() -> None:
    """Running main with no arguments prints help and exits cleanly."""
    assert main([]) == 0
