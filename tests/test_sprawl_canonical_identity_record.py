import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from sprawl_canonical_identity_record import (
    ObservationError,
    check_canonical_identity_record,
)


def _valid(**overrides):
    payload = {
        "identity_id": "id-alice",
        "identity_kind": "person",
        "canonical_name_display": "Alice Mercer",
        "canonical_name_key": "alice mercer",
        "status": "active",
        "current_key_id": "key-1",
        "anonymity_mode": "public",
        "trust_origin": "local",
    }
    payload.update(overrides)
    return payload


def _expect(code, **overrides):
    with pytest.raises(ObservationError) as caught:
        check_canonical_identity_record(**_valid(**overrides))
    assert caught.value.code == code


def _success(**overrides):
    result = check_canonical_identity_record(**_valid(**overrides))
    assert result == {
        "kind": "canonical_identity_record",
        "readable": True,
        "stored": False,
        "registered": False,
        "name_is_proof": False,
        "identity_id": "id-alice",
        "continuity_unchanged": True,
    }
    return result


def test_active_public_record():
    _success()


def test_suspended_and_retired():
    _success(status="suspended")
    _success(status="retired")


def test_anonymous():
    _success(anonymity_mode="anonymous")


def test_overlay_public_display():
    result = _success(
        canonical_surname_overlay="OpenAI",
        public_display_name="Alice Mercer OpenAI",
    )
    assert result["stored"] is False
    assert result["name_is_proof"] is False


def test_overlay_is_not_a_replacement_name():
    _expect(
        "bad_public_display",
        canonical_surname_overlay="OpenAI",
        public_display_name="OpenAI",
    )
    _expect(
        "bad_public_display",
        canonical_surname_overlay="OpenAI",
        public_display_name="Alice OpenAI",
    )


def test_badge_display():
    glyph = "\U0001f451"
    _success(
        display_badge_glyph=glyph,
        authoritative_display_name=glyph + " Alice Mercer",
    )


def test_authoritative_without_badge_matches_public_or_badge_free():
    _success(authoritative_display_name="Alice Mercer")
    _success(
        public_display_name="Alice Mercer",
        authoritative_display_name="Alice Mercer",
    )
    _success(
        canonical_surname_overlay="OpenAI",
        public_display_name="Alice Mercer OpenAI",
        authoritative_display_name="Alice Mercer OpenAI",
    )


def test_bad_identity():
    _expect("bad_identity", identity_id="")
    _expect("bad_identity", identity_id=None)
    _expect("bad_identity", identity_id=1)


def test_bad_kind():
    _expect("bad_kind", identity_kind="")
    _expect("bad_kind", identity_kind=None)


def test_bad_key():
    _expect("bad_key", current_key_id="")
    _expect("bad_key", current_key_id=None)


def test_bad_trust():
    _expect("bad_trust", trust_origin="")
    _expect("bad_trust", trust_origin=None)


def test_bad_name():
    _expect("bad_name", canonical_name_display="Alice")
    _expect("bad_name", canonical_name_display="Alice Mercer OpenAI")
    _expect("bad_name", canonical_name_display="Alice  Mercer")
    _expect("bad_name", canonical_name_display="")
    _expect("bad_name", canonical_name_display=None)
    _expect("bad_name", canonical_name_display="Alice Mercer2")


def test_bad_key_name():
    _expect("bad_key_name", canonical_name_key="Alice Mercer")
    _expect("bad_key_name", canonical_name_key="alice")
    _expect("bad_key_name", canonical_name_key=None)


def test_bad_status():
    _expect("bad_status", status="pending")
    _expect("bad_status", status="")
    _expect("bad_status", status=None)


def test_bad_anonymity():
    _expect("bad_anonymity", anonymity_mode="secret")
    _expect("bad_anonymity", anonymity_mode="")
    _expect("bad_anonymity", anonymity_mode=None)


def test_bad_overlay():
    _expect("bad_overlay", canonical_surname_overlay="")
    _expect("bad_overlay", canonical_surname_overlay="Open AI")
    _expect("bad_overlay", canonical_surname_overlay="OpenAI!")
    _expect("bad_overlay", canonical_surname_overlay=1)


def test_bad_public_display():
    _expect("bad_public_display", public_display_name="Alice")
    _expect("bad_public_display", public_display_name="")
    _expect(
        "bad_public_display",
        canonical_surname_overlay="OpenAI",
        public_display_name="Alice Mercer",
    )


def test_bad_authoritative_display():
    _expect("bad_authoritative_display", authoritative_display_name="Alice")
    _expect(
        "bad_authoritative_display",
        public_display_name="Alice Mercer",
        authoritative_display_name="Alice Mercer OpenAI",
    )
    glyph = "\U0001f451"
    _expect(
        "bad_authoritative_display",
        display_badge_glyph=glyph,
        authoritative_display_name="Alice Mercer",
    )
    _expect(
        "bad_authoritative_display",
        display_badge_glyph=glyph,
        canonical_surname_overlay="OpenAI",
        public_display_name="Alice Mercer OpenAI",
        authoritative_display_name=glyph + " Alice Mercer",
    )


def test_bad_badge():
    _expect("bad_badge", display_badge_glyph="")
    _expect("bad_badge", display_badge_glyph=1)


def test_private_key():
    _expect("private_key", includes_private_key=True)


def test_name_as_proof():
    _expect("name_as_proof", name_is_proof=True)


def test_dishonest_claim():
    _expect("dishonest_claim", includes_private_key="yes")
    _expect("dishonest_claim", name_is_proof=1)
    _expect("dishonest_claim", holds_sol=None)
    _expect("dishonest_claim", writes_balance="false")
    _expect("dishonest_claim", routes_sol=0)


def test_holds_sol():
    _expect("holds_sol", holds_sol=True)


def test_writes_balance():
    _expect("writes_balance", writes_balance=True)


def test_routes_sol():
    _expect("routes_sol", routes_sol=True)


def test_positional_type_error():
    with pytest.raises(TypeError):
        check_canonical_identity_record(
            "id-alice",
            "person",
            "Alice Mercer",
            "alice mercer",
            "active",
            "key-1",
            "public",
            "local",
        )
