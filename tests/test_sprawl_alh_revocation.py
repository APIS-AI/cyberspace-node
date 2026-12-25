import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from sprawl_alh_revocation import ObservationError, check_alh_revocation


def test_public_hard_fail_backend_kills_family_false():
    result = check_alh_revocation(
        subject_id="artifact-1",
        scope="backend",
        timing="hard_fail",
        public_network=True,
        kills_family=False,
    )
    assert result == {
        "kind": "alh_revocation",
        "readable": True,
        "stored": False,
        "explicit": True,
        "scope": "backend",
        "timing": "hard_fail",
        "subject_id": "artifact-1",
    }


def test_version_line_kills_family_true():
    result = check_alh_revocation(
        subject_id="artifact-2",
        scope="version_line",
        timing="next_load",
        kills_family=True,
    )
    assert result == {
        "kind": "alh_revocation",
        "readable": True,
        "stored": False,
        "explicit": True,
        "scope": "version_line",
        "timing": "next_load",
        "subject_id": "artifact-2",
    }


def test_bad_scope():
    with pytest.raises(ObservationError) as exc:
        check_alh_revocation(subject_id="s", scope="wallet", timing="hard_fail")
    assert exc.value.code == "bad_scope"


def test_bad_timing():
    with pytest.raises(ObservationError) as exc:
        check_alh_revocation(subject_id="s", scope="backend", timing="eventually")
    assert exc.value.code == "bad_timing"


def test_advisory_public():
    with pytest.raises(ObservationError) as exc:
        check_alh_revocation(
            subject_id="s",
            scope="manifest",
            timing="advisory",
            public_network=True,
        )
    assert exc.value.code == "advisory_public"


def test_continues():
    with pytest.raises(ObservationError) as exc:
        check_alh_revocation(
            subject_id="s",
            scope="creator_key",
            timing="next_refresh",
            continues_forever=True,
        )
    assert exc.value.code == "continues"


def test_kills_family():
    with pytest.raises(ObservationError) as exc:
        check_alh_revocation(
            subject_id="s",
            scope="backend",
            timing="hard_fail",
            kills_family=True,
        )
    assert exc.value.code == "kills_family"


def test_holds_sol():
    with pytest.raises(ObservationError) as exc:
        check_alh_revocation(
            subject_id="s",
            scope="portable_logic",
            timing="next_load",
            holds_sol=True,
        )
    assert exc.value.code == "holds_sol"


def test_writes_balance():
    with pytest.raises(ObservationError) as exc:
        check_alh_revocation(
            subject_id="s",
            scope="manifest",
            timing="next_refresh",
            writes_balance=True,
        )
    assert exc.value.code == "writes_balance"


def test_routes_sol():
    with pytest.raises(ObservationError) as exc:
        check_alh_revocation(
            subject_id="s",
            scope="creator_key",
            timing="hard_fail",
            routes_sol=True,
        )
    assert exc.value.code == "routes_sol"


def test_dishonest_claim():
    with pytest.raises(ObservationError) as exc:
        check_alh_revocation(
            subject_id="s",
            scope="backend",
            timing="hard_fail",
            holds_sol=1,
        )
    assert exc.value.code == "dishonest_claim"


def test_positional_call_raises_type_error():
    with pytest.raises(TypeError):
        check_alh_revocation("s", "backend", "hard_fail")
