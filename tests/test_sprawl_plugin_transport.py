"""An ordinary plugin uses the client and node path. A relay is later."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from sprawl_plugin_transport import ObservationError, check_plugin_transport


def _path(**overrides: object) -> dict[str, object]:
    payload: dict[str, object] = {
        "plugin_id": "lamp",
        "path": "client_node",
        "ordinary": True,
        "default_path": True,
    }
    payload.update(overrides)
    return payload


def test_an_ordinary_plugin_uses_the_client_and_node_path() -> None:
    observed = check_plugin_transport(**_path())
    assert observed == {
        "kind": "plugin_transport",
        "readable": True,
        "stored": False,
        "joins": False,
        "installs": False,
        "opens": False,
        "plugin_id": "lamp",
        "path": "client_node",
        "ordinary": True,
        "default_path": True,
        "plugin_specific": False,
        "selects_relay": False,
        "dedicated_relay": False,
        "later_layer": False,
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
    }


@pytest.mark.parametrize("blank", ("", None))
def test_the_plugin_id_is_present(blank: object) -> None:
    with pytest.raises(ObservationError) as caught:
        check_plugin_transport(**_path(plugin_id=blank))
    assert caught.value.code == "plugin_id_missing"


def test_a_plugin_id_is_text() -> None:
    with pytest.raises(ObservationError) as caught:
        check_plugin_transport(**_path(plugin_id=1))
    assert caught.value.code == "plugin_id_missing"


@pytest.mark.parametrize("path", ("socket", "relay", "private", "dm", "normal", "client/node", ""))
def test_the_path_is_the_client_and_node_path(path: str) -> None:
    with pytest.raises(ObservationError) as caught:
        check_plugin_transport(**_path(path=path))
    assert caught.value.code == "bad_path"


def test_a_path_is_text() -> None:
    with pytest.raises(ObservationError) as caught:
        check_plugin_transport(**_path(path=None))
    assert caught.value.code == "bad_path"


def test_plugin_specific_transport_is_a_later_layer() -> None:
    with pytest.raises(ObservationError) as caught:
        check_plugin_transport(**_path(path="plugin_specific"))
    assert caught.value.code == "plugin_specific"


def test_a_plugin_specific_assumption_is_refused() -> None:
    with pytest.raises(ObservationError) as caught:
        check_plugin_transport(**_path(plugin_specific=True))
    assert caught.value.code == "plugin_specific"


def test_relay_selection_is_a_later_layer() -> None:
    with pytest.raises(ObservationError) as caught:
        check_plugin_transport(**_path(path="relay_selection"))
    assert caught.value.code == "selects_relay"


def test_an_ordinary_plugin_does_not_select_a_relay() -> None:
    with pytest.raises(ObservationError) as caught:
        check_plugin_transport(**_path(selects_relay=True))
    assert caught.value.code == "selects_relay"


def test_a_dedicated_relay_is_a_later_layer() -> None:
    with pytest.raises(ObservationError) as caught:
        check_plugin_transport(**_path(path="dedicated_relay"))
    assert caught.value.code == "dedicated_relay"


def test_an_ordinary_plugin_does_not_assume_a_dedicated_relay() -> None:
    with pytest.raises(ObservationError) as caught:
        check_plugin_transport(**_path(dedicated_relay=True))
    assert caught.value.code == "dedicated_relay"


def test_the_reading_is_an_ordinary_plugin() -> None:
    with pytest.raises(ObservationError) as caught:
        check_plugin_transport(**_path(ordinary=False))
    assert caught.value.code == "not_ordinary"


def test_the_client_and_node_path_is_the_default() -> None:
    with pytest.raises(ObservationError) as caught:
        check_plugin_transport(**_path(default_path=False))
    assert caught.value.code == "not_the_default"


def test_the_later_layer_is_not_this_reading() -> None:
    with pytest.raises(ObservationError) as caught:
        check_plugin_transport(**_path(later_layer=True))
    assert caught.value.code == "later_layer"


@pytest.mark.parametrize(
    ("field", "code"),
    (
        ("opens", "does_not_open"),
        ("joins", "does_not_join"),
        ("installs", "does_not_install"),
        ("holds_sol", "holds_sol"),
        ("writes_balance", "writes_balance"),
        ("routes_sol", "routes_sol"),
    ),
)
def test_the_check_does_not_act(field: str, code: str) -> None:
    with pytest.raises(ObservationError) as caught:
        check_plugin_transport(**_path(**{field: True}))
    assert caught.value.code == code


@pytest.mark.parametrize(
    "field",
    (
        "ordinary",
        "default_path",
        "plugin_specific",
        "selects_relay",
        "dedicated_relay",
        "later_layer",
        "opens",
        "joins",
        "installs",
        "holds_sol",
        "writes_balance",
        "routes_sol",
    ),
)
@pytest.mark.parametrize("claim", (None, 1, "true"))
def test_a_claim_is_a_bool(field: str, claim: object) -> None:
    with pytest.raises(ObservationError) as caught:
        check_plugin_transport(**_path(**{field: claim}))
    assert caught.value.code == field
