"""Inter-plugin communication observation (packaging rules section 9).

Keyword check only. Plugins meet on declared engine surfaces.
A new shared surface is a kernel promotion and is not accepted here.
No imports. No I/O. Nothing stored. Solana is not called.
"""


class PluginIntercomError(Exception):
    """Named refusal of a plugin intercom observation."""

    def __init__(self, code):
        self.code = code
        super().__init__(code)


_SURFACES = ("objects", "channels", "messages", "manifests", "controls")


def _peer_ok(plugin_id, peer_plugin_id):
    if not isinstance(plugin_id, str) or not isinstance(peer_plugin_id, str):
        return False
    if plugin_id == "" or peer_plugin_id == "":
        return False
    if plugin_id == peer_plugin_id:
        return False
    return True


def _claim(value, refusal):
    if type(value) is not bool:
        raise PluginIntercomError("dishonest_claim")
    if refusal is not None and value:
        raise PluginIntercomError(refusal)


def check_plugin_intercom(
    *,
    plugin_id,
    peer_plugin_id,
    surface,
    reads_sqlite=False,
    reads_config=False,
    imports_private=False,
    private_fs=False,
    holds_sol=False,
    writes_balance=False,
    routes_sol=False,
):
    """Observe one inter-plugin path. Returns a readable, unstored record.

    Refusals: bad_peer, bad_surface, sibling_sqlite, sibling_config,
    private_import, private_fs, dishonest_claim.
    holds_sol, writes_balance, and routes_sol are honesty flags only.
    """
    if not _peer_ok(plugin_id, peer_plugin_id):
        raise PluginIntercomError("bad_peer")
    if surface not in _SURFACES:
        raise PluginIntercomError("bad_surface")

    _claim(reads_sqlite, "sibling_sqlite")
    _claim(reads_config, "sibling_config")
    _claim(imports_private, "private_import")
    _claim(private_fs, "private_fs")
    _claim(holds_sol, None)
    _claim(writes_balance, None)
    _claim(routes_sol, None)

    return {
        "kind": "plugin_intercom",
        "readable": True,
        "stored": False,
        "kernel": False,
        "surface": surface,
        "plugin_id": plugin_id,
        "peer_plugin_id": peer_plugin_id,
    }
