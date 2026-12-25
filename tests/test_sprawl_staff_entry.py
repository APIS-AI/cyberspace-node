"""Staff entry observation tests.

Cites protocol/specs/SPRAWL_NODE_OPERATOR_TERMS_OF_SERVICE_V1.md
section 5.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

NODE_DIR = Path(__file__).resolve().parents[1]
if str(NODE_DIR / "src") not in sys.path:
    sys.path.insert(0, str(NODE_DIR / "src"))

from sprawl_staff_entry import ObservationError, check_staff_entry


def test_admit_with_live_grant():
    assert check_staff_entry(
        credential_only=False,
        live_grant=True,
        action="admit",
        foreign_network=False,
    ) == {"accepted": True, "action": "admit", "listing": "kept"}


def test_refuse_without_grant():
    assert check_staff_entry(
        credential_only=False,
        live_grant=False,
        action="refuse",
        foreign_network=False,
    ) == {"accepted": True, "action": "refuse", "listing": "kept"}


@pytest.mark.parametrize("action", ["kick", "ban"])
def test_kick_and_ban_without_grant(action):
    assert check_staff_entry(
        credential_only=False,
        live_grant=False,
        action=action,
        foreign_network=False,
    ) == {"accepted": True, "action": action, "listing": "kept"}


@pytest.mark.parametrize("action", ["refuse", "kick", "ban"])
def test_staff_removal_with_live_grant(action):
    with pytest.raises(ObservationError) as caught:
        check_staff_entry(
            credential_only=False,
            live_grant=True,
            action=action,
            foreign_network=False,
        )
    assert caught.value.code == "staff_removal"


def test_credential_not_entry():
    with pytest.raises(ObservationError) as caught:
        check_staff_entry(
            credential_only=False,
            live_grant=False,
            action="admit",
            foreign_network=False,
        )
    assert caught.value.code == "credential_not_entry"


def test_claim_mismatch():
    with pytest.raises(ObservationError) as caught:
        check_staff_entry(
            credential_only=True,
            live_grant=True,
            action="admit",
            foreign_network=False,
        )
    assert caught.value.code == "claim_mismatch"


def test_foreign_not_bound():
    with pytest.raises(ObservationError) as caught:
        check_staff_entry(
            credential_only=False,
            live_grant=False,
            action="refuse",
            foreign_network=True,
        )
    assert caught.value.code == "foreign_not_bound"


def test_action_unknown():
    with pytest.raises(ObservationError) as caught:
        check_staff_entry(
            credential_only=False,
            live_grant=False,
            action="delist",
            foreign_network=False,
        )
    assert caught.value.code == "action_unknown"


@pytest.mark.parametrize("action", ["", None, 0])
def test_action_missing(action):
    with pytest.raises(ObservationError) as caught:
        check_staff_entry(
            credential_only=False,
            live_grant=False,
            action=action,
            foreign_network=False,
        )
    assert caught.value.code == "action_missing"


@pytest.mark.parametrize(
    ("credential_only", "live_grant", "foreign_network"),
    [
        (1, False, False),
        (False, 0, False),
        (False, False, None),
    ],
)
def test_dishonest_claim(credential_only, live_grant, foreign_network):
    with pytest.raises(ObservationError) as caught:
        check_staff_entry(
            credential_only=credential_only,
            live_grant=live_grant,
            action="admit",
            foreign_network=foreign_network,
        )
    assert caught.value.code == "dishonest_claim"


def test_positional_type_error():
    with pytest.raises(TypeError):
        check_staff_entry(False, False, "admit", False)
