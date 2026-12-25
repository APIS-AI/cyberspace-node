from dataclasses import replace
from pathlib import Path
import sys

from fastapi.testclient import TestClient

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
import sprawl_node_api as api
from test_sprawl_node_api import _write_config, _login_headers, _route_map, _setup_governance


def test_owner_only(tmp_path):
    app = api.create_app(_write_config(tmp_path))
    routes = _route_map(app)
    admin, _ = _setup_governance(routes, api)
    owner = app.state.runtime.ensure_identity(display_name="Owner")
    runtime = app.state.runtime
    runtime.config = replace(runtime.config, registry_owner_identity_id=owner)
    def session(identity):
        login, token = _login_headers(routes, api, identity, "client-" + identity)
        return {"X-Sprawl-Login-Id": login, "X-Sprawl-Session-Token": token}
    url = "/node/owner/settings"
    with TestClient(app) as client:
        for headers in ({}, session(admin)):
            assert client.get(url, headers=headers).status_code == 404
            assert client.post(url, headers=headers, json={"action":"update"}).status_code == 404
        headers = session(owner)
        assert client.get(url, headers=headers).json()["item"] == {"mode":"manual","pending":False}
        def post(action):
            return client.post(url, headers=headers, json={"action":action})
        assert post("update").json()["item"]["pending"]
        assert post("automatic").json()["item"] == {"mode":"automatic","pending":False}
        assert post("update").status_code == 409
        assert "automatic" not in client.get("/node/settings").text
        assert post("manual").status_code == 200
