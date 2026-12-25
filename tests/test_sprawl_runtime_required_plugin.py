"""Tests for runtime required-plugin observation.

Cites protocol/specs/SPRAWL_NODE_RUNTIME_TECH_SPEC_V1.md section 3 Required Plugins.

Observation only. Enforcement is optional. When enforcement is active, login is
blocked until the listed plugins are installed and trusted. The refusal code is
missing_required_plugins. When enforcement is off, a missing plugin does not
block.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from sprawl_runtime_required_plugin import (  # noqa: E402
    ObservationError,
    check_runtime_required_plugin,
)


@pytest.mark.parametrize(
    ("installed", "trusted"),
    [(True, True), (True, False), (False, True), (False, False)],
)
def test_off_accepted_for_all_installed_trusted_pairs(installed: bool, trusted: bool) -> None:
    result = check_runtime_required_plugin(
        enforcement="off",
        installed=installed,
        trusted=trusted,
    )
    assert result == {"accepted": True, "enforcement": "off", "blocked": False}
    assert result["blocked"] is False


def test_active_installed_and_trusted_accepted() -> None:
    result = check_runtime_required_plugin(
        enforcement="active",
        installed=True,
        trusted=True,
    )
    assert result == {"accepted": True, "enforcement": "active", "blocked": False}
    assert result["blocked"] is False


@pytest.mark.parametrize(
    ("installed", "trusted"),
    [(False, True), (True, False), (False, False)],
)
def test_active_missing_required_plugins(installed: bool, trusted: bool) -> None:
    with pytest.raises(ObservationError) as exc_info:
        check_runtime_required_plugin(
            enforcement="active",
            installed=installed,
            trusted=trusted,
        )
    assert exc_info.value.code == "missing_required_plugins"


def test_enforcement_unknown() -> None:
    with pytest.raises(ObservationError) as exc_info:
        check_runtime_required_plugin(
            enforcement="required",
            installed=True,
            trusted=True,
        )
    assert exc_info.value.code == "enforcement_unknown"


@pytest.mark.parametrize("enforcement", ["", None])
def test_enforcement_missing(enforcement: object) -> None:
    with pytest.raises(ObservationError) as exc_info:
        check_runtime_required_plugin(
            enforcement=enforcement,
            installed=True,
            trusted=True,
        )
    assert exc_info.value.code == "enforcement_missing"


def test_dishonest_claim_installed_not_bool() -> None:
    with pytest.raises(ObservationError) as exc_info:
        check_runtime_required_plugin(
            enforcement="off",
            installed=1,
            trusted=True,
        )
    assert exc_info.value.code == "dishonest_claim"


def test_dishonest_claim_trusted_not_bool() -> None:
    with pytest.raises(ObservationError) as exc_info:
        check_runtime_required_plugin(
            enforcement="off",
            installed=True,
            trusted="yes",
        )
    assert exc_info.value.code == "dishonest_claim"


def test_positional_arguments_rejected() -> None:
    with pytest.raises(TypeError):
        check_runtime_required_plugin("off", True, True)  # type: ignore[misc]
