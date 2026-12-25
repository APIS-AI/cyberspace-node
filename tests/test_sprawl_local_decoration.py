"""Local decoration observation tests.

Cites protocol/specs/SPRAWL_NODE_OPERATOR_TERMS_OF_SERVICE_V1.md
section 3.3.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

NODE_DIR = Path(__file__).resolve().parents[1]
if str(NODE_DIR / "src") not in sys.path:
    sys.path.insert(0, str(NODE_DIR / "src"))

from sprawl_local_decoration import ObservationError, check_local_decoration


@pytest.mark.parametrize("kind", ["house", "title", "label", "theme"])
@pytest.mark.parametrize("profile_scope", ["local", "none"])
def test_accepted_kind_and_scope(kind, profile_scope):
    assert check_local_decoration(
        kind=kind,
        presented_as_canonical=False,
        distinguishable=True,
        profile_scope=profile_scope,
    ) == {"accepted": True, "kind": kind, "scope": profile_scope}


def test_canonical_spoof():
    with pytest.raises(ObservationError) as caught:
        check_local_decoration(
            kind="house",
            presented_as_canonical=True,
            distinguishable=True,
            profile_scope="local",
        )
    assert caught.value.code == "canonical_spoof"


def test_not_distinguishable():
    with pytest.raises(ObservationError) as caught:
        check_local_decoration(
            kind="title",
            presented_as_canonical=False,
            distinguishable=False,
            profile_scope="none",
        )
    assert caught.value.code == "not_distinguishable"


def test_scope_spoof():
    with pytest.raises(ObservationError) as caught:
        check_local_decoration(
            kind="label",
            presented_as_canonical=False,
            distinguishable=True,
            profile_scope="canonical",
        )
    assert caught.value.code == "scope_spoof"


def test_kind_unknown_shield():
    with pytest.raises(ObservationError) as caught:
        check_local_decoration(
            kind="shield",
            presented_as_canonical=False,
            distinguishable=True,
            profile_scope="local",
        )
    assert caught.value.code == "kind_unknown"


def test_kind_unknown_star():
    with pytest.raises(ObservationError) as caught:
        check_local_decoration(
            kind="star",
            presented_as_canonical=False,
            distinguishable=True,
            profile_scope="none",
        )
    assert caught.value.code == "kind_unknown"


def test_scope_unknown():
    with pytest.raises(ObservationError) as caught:
        check_local_decoration(
            kind="theme",
            presented_as_canonical=False,
            distinguishable=True,
            profile_scope="profile",
        )
    assert caught.value.code == "scope_unknown"


def test_kind_missing_empty():
    with pytest.raises(ObservationError) as caught:
        check_local_decoration(
            kind="",
            presented_as_canonical=False,
            distinguishable=True,
            profile_scope="local",
        )
    assert caught.value.code == "kind_missing"


def test_kind_missing_non_str():
    with pytest.raises(ObservationError) as caught:
        check_local_decoration(
            kind=None,
            presented_as_canonical=False,
            distinguishable=True,
            profile_scope="local",
        )
    assert caught.value.code == "kind_missing"


def test_scope_missing_empty():
    with pytest.raises(ObservationError) as caught:
        check_local_decoration(
            kind="house",
            presented_as_canonical=False,
            distinguishable=True,
            profile_scope="",
        )
    assert caught.value.code == "scope_missing"


def test_scope_missing_non_str():
    with pytest.raises(ObservationError) as caught:
        check_local_decoration(
            kind="house",
            presented_as_canonical=False,
            distinguishable=True,
            profile_scope=None,
        )
    assert caught.value.code == "scope_missing"


def test_dishonest_claim():
    with pytest.raises(ObservationError) as caught:
        check_local_decoration(
            kind="label",
            presented_as_canonical=1,
            distinguishable=True,
            profile_scope="local",
        )
    assert caught.value.code == "dishonest_claim"
    with pytest.raises(ObservationError) as caught:
        check_local_decoration(
            kind="label",
            presented_as_canonical=False,
            distinguishable="yes",
            profile_scope="none",
        )
    assert caught.value.code == "dishonest_claim"


def test_positional_type_error():
    with pytest.raises(TypeError):
        check_local_decoration("house", False, True, "local")
