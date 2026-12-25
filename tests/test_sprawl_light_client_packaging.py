"""The light client packages a plugin. This check does not start it."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from sprawl_light_client_packaging import (
    ObservationError,
    check_light_client_packaging,
)

_BAD_ARTIFACTS = ("script", "link", "setuid", "second_hard_link")
_QUIET = ("manifest_only", "host_python", "debug")
_HOST_ACTIONS = ("network.fetch", "files.read", "files.write", "files.list")
_NEAR_RUNTIMES = ("python3", "elf", "bwrap", "socket", "interpreter")
_NEAR_ACTIONS = ("network", "fetch", "files", "socket", "action.execute")


def _reading(**overrides: object) -> dict[str, object]:
    payload: dict[str, object] = {
        "plugin_id": "language",
        "surface": "runtime",
        "runtime": "python",
    }
    payload.update(overrides)
    return payload


def test_python_is_a_runtime_and_names_no_elf() -> None:
    observed = check_light_client_packaging(**_reading())
    assert observed["kind"] == "light_client_packaging"
    assert observed["readable"] is True
    assert observed["stored"] is False
    assert observed["plugin_id"] == "language"
    assert observed["surface"] == "runtime"
    assert observed["runtime"] == "python"
    assert observed["artifact"] is None
    assert observed["names_interpreter"] is False
    assert observed["starts_process"] is False
    assert observed["freezes_wider_rules"] is False
    assert observed["installs"] is False
    assert observed["joins"] is False
    assert observed["holds_sol"] is False


def test_an_executable_is_one_elf() -> None:
    observed = check_light_client_packaging(
        **_reading(runtime="executable", artifact="elf")
    )
    assert observed["runtime"] == "executable"
    assert observed["artifact"] == "elf"
    assert observed["starts_process"] is False
    assert observed["names_interpreter"] is False


@pytest.mark.parametrize("artifact", _BAD_ARTIFACTS)
def test_a_script_a_link_a_setuid_or_a_second_hard_link_is_refused(
    artifact: str,
) -> None:
    with pytest.raises(ObservationError) as caught:
        check_light_client_packaging(
            **_reading(runtime="executable", artifact=artifact)
        )
    assert caught.value.code == "not_one_elf"


def test_python_does_not_name_an_elf() -> None:
    with pytest.raises(ObservationError) as caught:
        check_light_client_packaging(**_reading(artifact="elf"))
    assert caught.value.code == "python_names_no_elf"


def test_an_executable_without_an_elf_is_refused() -> None:
    with pytest.raises(ObservationError) as caught:
        check_light_client_packaging(**_reading(runtime="executable"))
    assert caught.value.code == "bad_artifact"


def test_the_plugin_does_not_name_an_interpreter() -> None:
    with pytest.raises(ObservationError) as caught:
        check_light_client_packaging(**_reading(names_interpreter=True))
    assert caught.value.code == "names_interpreter"


@pytest.mark.parametrize("runtime", _NEAR_RUNTIMES)
def test_a_near_runtime_name_is_not_one(runtime: str) -> None:
    with pytest.raises(ObservationError) as caught:
        check_light_client_packaging(**_reading(runtime=runtime))
    assert caught.value.code == "bad_runtime"


def test_a_process_is_the_pipe_inside_bubblewrap() -> None:
    observed = check_light_client_packaging(
        **_reading(
            surface="process",
            runtime="executable",
            pipe="subprocess_json_pipe",
            inside_bubblewrap=True,
            network_access="none",
        )
    )
    assert observed["surface"] == "process"
    assert observed["runtime"] == "executable"
    assert observed["pipe"] == "subprocess_json_pipe"
    assert observed["inside_bubblewrap"] is True
    assert observed["network_access"] == "none"
    assert observed["starts_process"] is False
    assert observed["falls_back_unsandboxed"] is False
    assert observed["bwrap_missing"] is False


def test_python_uses_that_same_pipe() -> None:
    observed = check_light_client_packaging(
        **_reading(
            surface="process",
            pipe="subprocess_json_pipe",
            inside_bubblewrap=True,
            network_access="none",
        )
    )
    assert observed["runtime"] == "python"
    assert observed["pipe"] == "subprocess_json_pipe"
    assert observed["inside_bubblewrap"] is True


@pytest.mark.parametrize("runtime", _QUIET)
def test_a_quiet_runtime_starts_no_process(runtime: str) -> None:
    observed = check_light_client_packaging(
        **_reading(surface="process", runtime=runtime, network_access="none")
    )
    assert observed["runtime"] == runtime
    assert observed["pipe"] is None
    assert observed["inside_bubblewrap"] is False
    assert observed["starts_process"] is False
    assert observed["network_access"] == "none"


@pytest.mark.parametrize("runtime", _QUIET)
def test_a_quiet_runtime_does_not_name_the_pipe(runtime: str) -> None:
    with pytest.raises(ObservationError) as caught:
        check_light_client_packaging(
            **_reading(
                surface="process",
                runtime=runtime,
                pipe="subprocess_json_pipe",
                network_access="none",
            )
        )
    assert caught.value.code == "starts_no_process"


def test_another_pipe_is_refused() -> None:
    with pytest.raises(ObservationError) as caught:
        check_light_client_packaging(
            **_reading(
                surface="process",
                pipe="socket",
                inside_bubblewrap=True,
                network_access="none",
            )
        )
    assert caught.value.code == "only_the_pipe"


def test_a_process_outside_bubblewrap_is_refused() -> None:
    with pytest.raises(ObservationError) as caught:
        check_light_client_packaging(
            **_reading(
                surface="process",
                pipe="subprocess_json_pipe",
                network_access="none",
            )
        )
    assert caught.value.code == "bubblewrap"


def test_a_missing_bwrap_does_not_start() -> None:
    observed = check_light_client_packaging(
        **_reading(
            surface="process",
            pipe="subprocess_json_pipe",
            bwrap_missing=True,
            network_access="none",
        )
    )
    assert observed["pipe"] is None
    assert observed["inside_bubblewrap"] is False
    assert observed["bwrap_missing"] is True
    assert observed["starts_process"] is False
    assert observed["falls_back_unsandboxed"] is False


def test_a_namespace_failure_does_not_start() -> None:
    observed = check_light_client_packaging(
        **_reading(
            surface="process",
            pipe="subprocess_json_pipe",
            namespace_failed=True,
            network_access="none",
        )
    )
    assert observed["pipe"] is None
    assert observed["namespace_failed"] is True
    assert observed["inside_bubblewrap"] is False
    assert observed["starts_process"] is False


def test_a_missing_bwrap_is_not_a_running_sandbox() -> None:
    with pytest.raises(ObservationError) as caught:
        check_light_client_packaging(
            **_reading(
                surface="process",
                pipe="subprocess_json_pipe",
                inside_bubblewrap=True,
                bwrap_missing=True,
                network_access="none",
            )
        )
    assert caught.value.code == "unavailable"


def test_an_unsandboxed_fallback_is_refused() -> None:
    with pytest.raises(ObservationError) as caught:
        check_light_client_packaging(
            **_reading(
                surface="process",
                pipe="subprocess_json_pipe",
                inside_bubblewrap=True,
                falls_back_unsandboxed=True,
                network_access="none",
            )
        )
    assert caught.value.code == "unsandboxed"


def test_network_access_stays_none() -> None:
    with pytest.raises(ObservationError) as caught:
        check_light_client_packaging(
            **_reading(
                surface="process",
                pipe="subprocess_json_pipe",
                inside_bubblewrap=True,
                network_access="open",
            )
        )
    assert caught.value.code == "network_none"


def test_this_check_does_not_start_a_process() -> None:
    with pytest.raises(ObservationError) as caught:
        check_light_client_packaging(
            **_reading(
                surface="process",
                pipe="subprocess_json_pipe",
                inside_bubblewrap=True,
                network_access="none",
                starts_process=True,
            )
        )
    assert caught.value.code == "does_not_start"


@pytest.mark.parametrize("action", _HOST_ACTIONS)
def test_a_host_action_reaches_and_the_mount_stays_the_data_dir(
    action: str,
) -> None:
    observed = check_light_client_packaging(
        **_reading(
            surface="reach",
            host_action=action,
            mounts_only_data_dir=True,
        )
    )
    assert observed["surface"] == "reach"
    assert observed["host_action"] == action
    assert observed["mounts_only_data_dir"] is True
    assert observed["reaches_by_socket"] is False
    assert observed["starts_process"] is False


def test_a_socket_is_not_the_network() -> None:
    with pytest.raises(ObservationError) as caught:
        check_light_client_packaging(
            **_reading(
                surface="reach",
                host_action="network.fetch",
                mounts_only_data_dir=True,
                reaches_by_socket=True,
            )
        )
    assert caught.value.code == "not_a_socket"


def test_a_wider_mount_is_refused() -> None:
    with pytest.raises(ObservationError) as caught:
        check_light_client_packaging(
            **_reading(surface="reach", host_action="files.read")
        )
    assert caught.value.code == "data_dir"


@pytest.mark.parametrize("action", _NEAR_ACTIONS)
def test_a_near_action_name_is_not_a_host_action(action: str) -> None:
    with pytest.raises(ObservationError) as caught:
        check_light_client_packaging(
            **_reading(
                surface="reach",
                host_action=action,
                mounts_only_data_dir=True,
            )
        )
    assert caught.value.code == "bad_action"


def test_a_dependency_is_presence_and_order() -> None:
    observed = check_light_client_packaging(
        **_reading(
            surface="dependency",
            dependency_id="viewport",
            for_presence_and_order=True,
        )
    )
    assert observed["dependency_id"] == "viewport"
    assert observed["for_presence_and_order"] is True
    assert observed["copies_grants"] is False
    assert observed["copies_files"] is False
    assert observed["copies_credentials"] is False


def test_a_plugin_is_not_its_own_dependency() -> None:
    with pytest.raises(ObservationError) as caught:
        check_light_client_packaging(
            **_reading(
                surface="dependency",
                dependency_id="language",
                for_presence_and_order=True,
            )
        )
    assert caught.value.code == "not_itself"


def test_a_dependency_without_presence_and_order_is_refused() -> None:
    with pytest.raises(ObservationError) as caught:
        check_light_client_packaging(
            **_reading(surface="dependency", dependency_id="viewport")
        )
    assert caught.value.code == "presence_and_order"


@pytest.mark.parametrize(
    ("flag", "code"),
    (
        ("copies_grants", "copies_grants"),
        ("copies_files", "copies_files"),
        ("copies_credentials", "copies_credentials"),
    ),
)
def test_a_dependency_does_not_copy(flag: str, code: str) -> None:
    with pytest.raises(ObservationError) as caught:
        check_light_client_packaging(
            **_reading(
                surface="dependency",
                dependency_id="viewport",
                for_presence_and_order=True,
                **{flag: True},
            )
        )
    assert caught.value.code == code


def test_an_object_schema_is_not_the_host_catalog() -> None:
    observed = check_light_client_packaging(
        **_reading(surface="catalog", catalog="object_control_surface")
    )
    assert observed["catalog"] == "object_control_surface"
    assert observed["is_host_catalog"] is False
    assert observed["accepted_as_execute"] is False


def test_an_object_schema_is_not_an_execute_action() -> None:
    with pytest.raises(ObservationError) as caught:
        check_light_client_packaging(
            **_reading(
                surface="catalog",
                catalog="object_control_surface",
                accepted_as_execute=True,
            )
        )
    assert caught.value.code == "not_execute"


def test_the_host_catalog_is_not_this_object_schema() -> None:
    with pytest.raises(ObservationError) as caught:
        check_light_client_packaging(
            **_reading(surface="catalog", catalog="host_actions")
        )
    assert caught.value.code == "bad_catalog"


def test_publishing_the_schema_does_not_grant_the_action() -> None:
    observed = check_light_client_packaging(
        **_reading(surface="schema", publishes_schema=True)
    )
    assert observed["surface"] == "schema"
    assert observed["publishes_schema"] is True
    assert observed["grants_action"] is False
    assert observed["freezes_wider_rules"] is False


def test_a_grant_from_the_schema_is_refused() -> None:
    with pytest.raises(ObservationError) as caught:
        check_light_client_packaging(
            **_reading(
                surface="schema",
                publishes_schema=True,
                grants_action=True,
            )
        )
    assert caught.value.code == "does_not_grant"


def test_a_schema_reading_publishes_the_schema() -> None:
    with pytest.raises(ObservationError) as caught:
        check_light_client_packaging(**_reading(surface="schema"))
    assert caught.value.code == "not_the_schema"


def test_the_check_does_not_freeze_the_wider_rules() -> None:
    with pytest.raises(ObservationError) as caught:
        check_light_client_packaging(**_reading(freezes_wider_rules=True))
    assert caught.value.code == "does_not_freeze"


@pytest.mark.parametrize(
    ("flag", "code"),
    (
        ("joins", "does_not_join"),
        ("installs", "does_not_install"),
        ("holds_sol", "holds_sol"),
        ("writes_balance", "writes_balance"),
        ("routes_sol", "routes_sol"),
    ),
)
def test_the_check_does_not_join_install_or_hold_a_balance(
    flag: str, code: str
) -> None:
    with pytest.raises(ObservationError) as caught:
        check_light_client_packaging(**_reading(**{flag: True}))
    assert caught.value.code == code


def test_a_missing_plugin_is_refused() -> None:
    with pytest.raises(ObservationError) as caught:
        check_light_client_packaging(**_reading(plugin_id=""))
    assert caught.value.code == "plugin_id_missing"


def test_a_near_surface_is_refused() -> None:
    with pytest.raises(ObservationError) as caught:
        check_light_client_packaging(**_reading(surface="client"))
    assert caught.value.code == "bad_surface"


def test_a_bool_claim_stays_a_bool() -> None:
    with pytest.raises(ObservationError) as caught:
        check_light_client_packaging(**_reading(inside_bubblewrap="yes"))
    assert caught.value.code == "inside_bubblewrap"
