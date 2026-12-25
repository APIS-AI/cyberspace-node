"""A fetch is a claim. This check does not dial."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from sprawl_plugin_network_fetch import ObservationError, check_plugin_network_fetch


def test_a_fetch_uses_the_owner_scope_and_does_not_dial():
    observed = check_plugin_network_fetch(
        url="  https://example.com/a  ",
        headers={"accept": "text/plain"},
        body="hi",
        credential_id="cred-1",
    )
    assert observed["method"] == "GET"
    assert observed["url"] == "https://example.com/a"
    assert observed["credential_id"] == "cred-1"
    assert observed["header_count"] == 1
    assert observed["body_bytes"] == 2
    assert observed["dialed"] is False
    assert observed["parsed"] is False
    assert observed["delegable"] is False
    assert observed["receives_secret"] is False
    assert observed["permission_id"] == "network.external"
    assert observed["holds_sol"] is False


def test_a_named_method_is_kept():
    observed = check_plugin_network_fetch(url="https://example.com", method="POST", body=b"\x00\x01")
    assert observed["method"] == "POST"
    assert observed["body_bytes"] == 2


@pytest.mark.parametrize("url", ("", "   ", None, 1))
def test_an_empty_url_is_rejected(url):
    with pytest.raises(ObservationError) as caught:
        check_plugin_network_fetch(url=url)
    assert caught.value.code == "url_rejected"


def test_a_method_must_be_text():
    with pytest.raises(ObservationError) as caught:
        check_plugin_network_fetch(url="https://example.com", method=1)
    assert caught.value.code == "method_rejected"


def test_a_header_must_be_text():
    with pytest.raises(ObservationError) as caught:
        check_plugin_network_fetch(url="https://example.com", headers={"n": 1})
    assert caught.value.code == "request_rejected"


def test_too_many_headers_are_rejected():
    headers = {str(i): "a" for i in range(33)}
    with pytest.raises(ObservationError) as caught:
        check_plugin_network_fetch(url="https://example.com", headers=headers)
    assert caught.value.code == "request_rejected"


def test_a_large_body_is_rejected():
    with pytest.raises(ObservationError) as caught:
        check_plugin_network_fetch(url="https://example.com", body="x" * (1024 * 1024 + 1))
    assert caught.value.code == "request_too_large"


def test_a_credential_id_is_text():
    with pytest.raises(ObservationError) as caught:
        check_plugin_network_fetch(url="https://example.com", credential_id=1)
    assert caught.value.code == "credential_rejected"


def test_a_missing_owner_scope_is_denied():
    with pytest.raises(ObservationError) as caught:
        check_plugin_network_fetch(url="https://example.com", owner_scope=False)
    assert caught.value.code == "network_scope_denied"


def test_the_plugin_does_not_receive_the_secret():
    with pytest.raises(ObservationError) as caught:
        check_plugin_network_fetch(url="https://example.com", receives_secret=True)
    assert caught.value.code == "receives_secret"


def test_the_check_does_not_dial():
    with pytest.raises(ObservationError) as caught:
        check_plugin_network_fetch(url="https://example.com", dials=True)
    assert caught.value.code == "does_not_dial"


def test_a_fetch_is_not_delegable():
    with pytest.raises(ObservationError) as caught:
        check_plugin_network_fetch(url="https://example.com", delegates=True)
    assert caught.value.code == "not_delegable"
