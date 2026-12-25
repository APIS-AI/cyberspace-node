"""A file action is a claim. This check does not touch a file."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from sprawl_plugin_file_action import ObservationError, check_plugin_file_action


def test_a_read_stays_inside_a_granted_root():
    observed = check_plugin_file_action(action_id="files.read", root="notes", path="a.txt")
    assert observed["root"] == "notes"
    assert observed["path"] == "a.txt"
    assert observed["access"] == "read"
    assert observed["performed"] is False
    assert observed["returns_path"] is False
    assert observed["delegable"] is False
    assert observed["body_bytes"] == 0
    assert observed["holds_sol"] is False


def test_a_list_may_name_the_root_itself():
    observed = check_plugin_file_action(action_id="files.list", root="notes", path="")
    assert observed["path"] == ""
    assert observed["performed"] is False


def test_a_write_needs_write_access():
    observed = check_plugin_file_action(
        action_id="files.write",
        root="notes",
        path="a.txt",
        body="hi",
        access="write",
    )
    assert observed["body_bytes"] == 2
    assert observed["access"] == "write"


def test_a_write_on_a_read_root_is_denied():
    with pytest.raises(ObservationError) as caught:
        check_plugin_file_action(
            action_id="files.write",
            root="notes",
            path="a.txt",
            body=b"hi",
            access="read",
        )
    assert caught.value.code == "access_denied"


@pytest.mark.parametrize("root", ("", "   ", None, 1))
def test_an_empty_root_is_rejected(root):
    with pytest.raises(ObservationError) as caught:
        check_plugin_file_action(action_id="files.read", root=root, path="a.txt")
    assert caught.value.code == "root_rejected"


def test_a_root_name_outside_the_grant_pattern_is_not_granted():
    with pytest.raises(ObservationError) as caught:
        check_plugin_file_action(action_id="files.read", root="../notes", path="a.txt")
    assert caught.value.code == "root_not_granted"


def test_a_missing_grant_is_not_granted():
    with pytest.raises(ObservationError) as caught:
        check_plugin_file_action(action_id="files.read", root="notes", path="a.txt", granted=False)
    assert caught.value.code == "root_not_granted"


def test_a_missing_owner_scope_is_denied():
    with pytest.raises(ObservationError) as caught:
        check_plugin_file_action(action_id="files.read", root="notes", path="a.txt", owner_scope=False)
    assert caught.value.code == "file_scope_denied"


@pytest.mark.parametrize("path", ("", "/etc/passwd", "../a.txt", "a/../b", "a\\b", "a/./b"))
def test_a_read_path_that_leaves_the_root_is_rejected(path):
    with pytest.raises(ObservationError) as caught:
        check_plugin_file_action(action_id="files.read", root="notes", path=path)
    assert caught.value.code == "path_rejected"


def test_a_nested_relative_path_is_accepted():
    observed = check_plugin_file_action(action_id="files.read", root="notes", path="dir/a.txt")
    assert observed["path"] == "dir/a.txt"


def test_a_write_without_a_body_is_rejected():
    with pytest.raises(ObservationError) as caught:
        check_plugin_file_action(action_id="files.write", root="notes", path="a.txt", access="write")
    assert caught.value.code == "request_rejected"


def test_a_large_write_is_rejected():
    with pytest.raises(ObservationError) as caught:
        check_plugin_file_action(
            action_id="files.write",
            root="notes",
            path="a.txt",
            body="x" * (1024 * 1024 + 1),
            access="write",
        )
    assert caught.value.code == "file_too_large"


def test_a_read_does_not_take_a_body():
    with pytest.raises(ObservationError) as caught:
        check_plugin_file_action(action_id="files.read", root="notes", path="a.txt", body="hi")
    assert caught.value.code == "schema_rejected"


def test_the_result_does_not_return_a_host_path():
    with pytest.raises(ObservationError) as caught:
        check_plugin_file_action(action_id="files.read", root="notes", path="a.txt", returns_path=True)
    assert caught.value.code == "returns_path"


def test_the_check_does_not_perform_the_action():
    with pytest.raises(ObservationError) as caught:
        check_plugin_file_action(action_id="files.list", root="notes", performs=True)
    assert caught.value.code == "does_not_perform"


def test_a_file_action_is_not_delegable():
    with pytest.raises(ObservationError) as caught:
        check_plugin_file_action(action_id="files.list", root="notes", delegates=True)
    assert caught.value.code == "not_delegable"
