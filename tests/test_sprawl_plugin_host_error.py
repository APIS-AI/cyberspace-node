"""A denial is explicit. This check does not return it."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from sprawl_plugin_host_error import ObservationError, check_plugin_host_error


def test_a_wider_code_is_not_the_light_client() -> None:
    observed = check_plugin_host_error(code="sandbox_unavailable")
    assert observed == {
        "kind": "plugin_host_error",
        "readable": True,
        "stored": False,
        "returns": False,
        "silent": False,
        "explicit": True,
        "code": "sandbox_unavailable",
        "scope": None,
        "wider": True,
        "light_client": False,
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
    }


@pytest.mark.parametrize(
    "code",
    (
        "capability_unavailable",
        "subscription_not_allowed",
        "surface_not_found",
        "action_not_supported",
        "plugin_unavailable",
        "sandbox_unavailable",
        "invalid_request",
    ),
)
def test_the_wider_list_stays_off_the_light_client(code: str) -> None:
    observed = check_plugin_host_error(code=code)
    assert observed["wider"] is True
    assert observed["light_client"] is False
    assert observed["scope"] is None


def test_a_wider_code_does_not_take_a_client_scope() -> None:
    with pytest.raises(ObservationError) as caught:
        check_plugin_host_error(code="invalid_request", scope="session")
    assert caught.value.code == "not_the_client"


@pytest.mark.parametrize("scope", ("session", "owner_network", "owner_files"))
def test_permission_denied_is_both(scope: str) -> None:
    observed = check_plugin_host_error(code="permission_denied", scope=scope)
    assert observed["wider"] is True
    assert observed["light_client"] is True
    assert observed["scope"] == scope
    assert observed["returns"] is False


def test_permission_denied_names_a_scope() -> None:
    with pytest.raises(ObservationError) as caught:
        check_plugin_host_error(code="permission_denied")
    assert caught.value.code == "bad_scope"


@pytest.mark.parametrize(
    "code",
    (
        "unsupported_action",
        "unsupported_signal",
        "unsupported_op",
        "plugin_id_mismatch",
        "delegation_denied",
        "plugin_disabled",
    ),
)
def test_a_dispatcher_code_has_no_scope(code: str) -> None:
    observed = check_plugin_host_error(code=code)
    assert observed["light_client"] is True
    assert observed["wider"] is False
    assert observed["scope"] is None


def test_a_dispatcher_code_does_not_take_a_scope() -> None:
    with pytest.raises(ObservationError) as caught:
        check_plugin_host_error(code="unsupported_op", scope="session")
    assert caught.value.code == "bad_scope"


@pytest.mark.parametrize("scope", ("session", "owner_network", "owner_files"))
def test_a_shared_client_code_names_its_scope(scope: str) -> None:
    observed = check_plugin_host_error(code="schema_rejected", scope=scope)
    assert observed["light_client"] is True
    assert observed["wider"] is False
    assert observed["scope"] == scope


def test_a_network_code_stays_on_that_scope() -> None:
    observed = check_plugin_host_error(code="url_rejected", scope="owner_network")
    assert observed["scope"] == "owner_network"
    with pytest.raises(ObservationError) as caught:
        check_plugin_host_error(code="url_rejected", scope="session")
    assert caught.value.code == "bad_scope"


def test_a_file_code_stays_on_that_scope() -> None:
    observed = check_plugin_host_error(code="path_rejected", scope="owner_files")
    assert observed["scope"] == "owner_files"
    with pytest.raises(ObservationError) as caught:
        check_plugin_host_error(code="access_denied", scope="owner_network")
    assert caught.value.code == "bad_scope"


@pytest.mark.parametrize("code", ("", "balance_held", "silent_failure", None))
def test_the_code_is_named(code: object) -> None:
    with pytest.raises(ObservationError) as caught:
        check_plugin_host_error(code=code)
    assert caught.value.code == "bad_code"


def test_a_shared_code_without_a_scope_is_refused() -> None:
    with pytest.raises(ObservationError) as caught:
        check_plugin_host_error(code="request_rejected")
    assert caught.value.code == "bad_scope"


def test_silence_is_not_a_denial() -> None:
    with pytest.raises(ObservationError) as caught:
        check_plugin_host_error(code="sandbox_unavailable", silent=True)
    assert caught.value.code == "explicit_denial"


@pytest.mark.parametrize(
    ("field", "code"),
    (
        ("returns", "does_not_return"),
        ("holds_sol", "holds_sol"),
        ("writes_balance", "writes_balance"),
        ("routes_sol", "routes_sol"),
    ),
)
def test_the_check_does_not_act(field: str, code: str) -> None:
    with pytest.raises(ObservationError) as caught:
        check_plugin_host_error(code="plugin_disabled", **{field: True})
    assert caught.value.code == code


@pytest.mark.parametrize(
    "field", ("silent", "returns", "holds_sol", "writes_balance", "routes_sol")
)
@pytest.mark.parametrize("claim", (None, 1, "true"))
def test_a_claim_is_a_bool(field: str, claim: object) -> None:
    with pytest.raises(ObservationError) as caught:
        check_plugin_host_error(code="plugin_disabled", **{field: claim})
    assert caught.value.code == field
