"""Tests for the TerraSig package foundation."""

import terrasig


def test_terrasig_package_can_be_imported() -> None:
    """The package is importable from the configured src layout."""
    assert terrasig.__name__ == "terrasig"
