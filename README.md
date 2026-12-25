# cyberspace-node

Standalone reference node for the Cyberspace protocol.

Source: https://github.com/APIS-AI/cyberspace-node

License: MIT. See [LICENSE](LICENSE).

## Join request approval

The governing group's **Approve join requests** permission (`room.join_request_inspect`)
allows listing and approving pending requests. Existing roles with this key gain
approval rights on upgrade. Review those assignments before updating.
Denial still requires `room.kick` or `group.admin`. Both retain approval rights.
Approval respects private parcel access rules.

## Room image attachments

The default-on `chat_images` subscription adds an `image_link` to chat messages.
Clients sending `X-Sprawl-Subscriptions` include `chat_images` to receive links
and fetch images. Omitting it from the list leaves captions intact.

Authenticated `POST /chat/policy` returns `node.images_enabled` and
`node.can_set_images` in its item. Send the same identity, participant and fresh
auth proof plus a boolean `enabled` to `POST /chat/images` (`chat.images`).
The node owner, governing group admins and roles with `chat.images.manage`
can change this setting. Disabling images blocks uploads and retrieval without
erasing stored images or changing individual subscriptions.

Install Pillow with WebP support (`python -m pip install "Pillow>=11.3"`) on the
node. Under `[retention]`, `chat_image_storage_mib` defaults to 256 across the
node and `chat_image_days` defaults to 7, capped by room log retention. Zero
for either option or disabled public chat logging blocks new attachments.
The quota counts encoded image bytes. SQLite may retain freed pages for reuse.
Deleting a message removes both sizes. Expired images become unreadable and
maintenance frees their storage. A full quota rejects the entire new message.

Send one JPEG, PNG or WebP up to 1 MiB as raw base64 in `image_base64` with
`message_kind="chat_image"` on authenticated `POST /rooms/{room_id}/messages`.
Use an empty string for `body` to omit the caption. Clients should send this
kind so older reference nodes reject unsupported uploads. Animated WebP is
limited to 60 frames and 10 seconds. Inputs are limited to 16 million pixels
per frame and 32 million total. The node strips metadata and stores only
aspect-preserving WebP versions up to 240 px (96 KiB) and 1280 px (1 MiB).

Chat entries with an attachment have `has_image=true`. Send a fresh authenticated
`POST /chat/audible` with `image_message_id` and `image_size` (`thumb`, `medium`, or `large`).
The longest edge is at most 240, 640, or 1280 px respectively. `full` aliases
`large`. Medium is rendered on demand from the stored WebP, including older posts.
The response contains one item with `message_id` and `image_base64` or an empty
list if unavailable. Each fetch requires a bound session, current room membership
and audible reach. Normal chat polling carries no image bytes.

This repo contains the minimal local node runtime:

- standalone `SPRAWL_HOME` bootstrap
- registry/runtime SQLite storage
- identity and login flow
- rooms, public messages, and direct messages
- artifacts and artifact locks
- objects and spatial positions
- basic commerce rails. These rails are a server-side ledger. They are not the payment path. There is no internal economy. A SOL payment is `protocol/specs/SPRAWL_FEE_PROGRAM_SPEC_V1.md`
- standalone HTTP server
- simple client connector
- local copy of the governing scope manifesto:
  - `sprawl_protocol_scope_manifesto.md`

This is protocol infrastructure, not a renderer or full world implementation.

## Run

```bash
./run_sprawl_node.sh
```

To use a custom config:

```bash
SPRAWL_CONFIG=/path/to/config.toml ./run_sprawl_node.sh
```

## Test

```bash
pytest -q
```

## Preview a code update

For a standalone Git installation, use a trusted origin and the same external
TOML file for startup and updates. For a **new** installation, copy
`src/sprawl_config.example.toml` outside the checkout before the first launch.
Set `SPRAWL_CONFIG` to that copy. Relative `sprawl_home` is resolved from
the TOML directory, so the default puts databases, rooms, keys and plugin
manifests beside that copy under `.sprawl`.

**Existing installations** should keep their current config and storage paths.
Moving a config with a relative home can start a blank world. The update
command refuses in-tree state. It does not relocate a legacy installation.

```bash
python src/sprawl_node_update.py --config "$SPRAWL_CONFIG"
```

This fetches origin/main and displays its full commit ID. It leaves the
working tree unchanged. Review the candidate, including schema changes and
plugin requirements. Stop the node and back up code, config, all storage
(including overrides and plugin data) before applying a reviewed revision.
Set `REVIEWED_COMMIT` to the full candidate ID.

```bash
python src/sprawl_node_update.py --config "$SPRAWL_CONFIG" --apply "$REVIEWED_COMMIT"
```

Only a clean main branch can fast-forward. A changed candidate requires a
fresh preview. The command does not select stable releases, verify database
contents, run migrations, check plugin compatibility, restart or roll back.
Keep the backup until startup, world content and plugins have been verified.
Do not schedule unattended application of main.

## Owner-only node updates

Set `registry.owner_identity_id` in the external TOML to the actual owner's identity ID.
After signing in directly to the node with the standalone human client, open
**Node owner settings** on the v2 desk or Studio. A fresh login may be needed
after restarting the client. Hosted and relayed sessions do not expose this panel.

The node checks the active login against the configured owner on every read
and write. A group role, plugin grant or `node.settings.edit` cannot grant access.
The policy lives in `owner-settings.sqlite` under the node home. Include it in
backups. A newly configured owner defaults to Manual.

* **Manual** waits for Update. The request remains pending until a successful
  maintenance run or a mode change.
* **Automatic** accepts each host-approved release at maintenance time.

### Update immediately on Linux

For a standard systemd user node, review the full candidate ID from the preview
above and export the running service's absolute `SPRAWL_CONFIG`. In Manual mode
the owner must click Update first. Run as the checkout owner with the same
storage and backup requirements as scheduled maintenance below.

```bash
python src/sprawl_node_scheduler.py update "$REVIEWED_COMMIT"
```

This checks the current Git tip and HTTP health, stops the service, backs up
the checkout, config and world, fast-forwards and restarts. It checks the node
ID and signing public key against the previous health response before reporting
success. No timer is needed. If a scheduled approval exists, use `run` for that
release instead. The recovery rules below apply to both immediate and scheduled updates.

### Install scheduled updates on Linux

From a clean standalone main clone, run this as the user running the standard
`sprawl-node.service`. Use the same Python environment and exported
`SPRAWL_CONFIG` (absolute external TOML path) as the running service.

```bash
python src/sprawl_node_scheduler.py install
```

This enables a systemd user timer for 03:00 local time. Reinstall with
`--at 04:30` to change the time. Use `--config PATH` or `--service NAME.service`
for explicit settings on install and approval. One timer per checkout.
The user manager must be running at the scheduled time. Missed windows
are skipped. Git needs noninteractive read access to origin.

Preview and review each release as described above. To authorize that
exact revision for the next eligible window, set REVIEWED_COMMIT to its
full ID and run the approval command.

```bash
python src/sprawl_node_scheduler.py approve "$REVIEWED_COMMIT"
python src/sprawl_node_scheduler.py status
```

Manual additionally requires the owner's Update request. Automatic skips
that click. A changed tip or local edit blocks installation. With no approval
or no required click, the service stays up. The timer stops the matching
node, archives the checkout, config and world, fast-forwards, then starts
the node again. A backup failure triggers a restart without applying code.
Only use this with one node per checkout and no other storage writers.
Keep storage under sprawl_home without symlinks. Allow disk space for
each full backup in a private sprawl-backup-* directory beside sprawl_home.
Backups contain keys. Protect them and manage retention manually.

Both paths require a reachable /health endpoint with a node ID and signing
public key before shutdown. If startup fails or the identity check fails after
the fast-forward, the updater stops the service and attempts to restore the
previous commit. It requires a clean checkout still at the candidate revision.
It restarts and checks the original identity again. A recovered update still
reports failure. The owner request stays pending and a scheduled release needs
fresh approval.

Rollback changes code only. It preserves newer world data and cannot reverse
schema changes. Use this updater only for backward-compatible releases. Avoid
concurrent Git operations. If recovery is unverified, inspect the journal,
service, branch and backup before restarting. The service may be stopped and
HEAD may be detached. Keep the node stopped during manual data recovery.

Remove the timer and approval without changing owner preferences using the
following command.

```bash
python src/sprawl_node_scheduler.py remove
```

### Bring your own scheduler

The host's maintenance job must supply the reviewed commit ID. After backup
and shutdown, run this as the checkout owner with access to the policy database.

```bash
python src/sprawl_node_update.py --config "$SPRAWL_CONFIG" --maintenance --apply "$REVIEWED_COMMIT"
```

The command does not install a timer or restart services. No Git command runs
from an HTTP handler. The host controls release selection, backups and restart.
The earlier explicit CLI apply path remains available for host maintenance.

For a customized checkout, keep your own branch and remotes. Use normal
`git pull` with your configured upstream or fetch and integrate upstream
changes yourself. The managed updater refuses dirty, divergent or non-main
branches. It never resets local commits, stashes edits or rewrites remotes.
The owner policy governs the application, not administrators with shell access.

### Public node software

The reference server reports **APIS Official 0.1.0**. Its public software
description is “Official APIS-AI Cyberspace node · https://github.com/APIS-AI/cyberspace-node”.

Developers of forks set `IMPLEMENTATION` in `sprawl_node_runtime.py` to
`kind="custom"` with their own name, version and description. Update the
version with each release. The server rejects an owner-supplied
`[implementation]` table. The world keeps its own `node.display_name`
and `node.description`.

Use 1–64 printable characters for the name without surrounding whitespace.
Versions start with an ASCII letter or digit and allow letters, digits,
dots, hyphens, underscores and plus signs up to 32 characters total.
Keep the optional software description to 280 printable characters.

Independent servers can send the same object under `implementation` in
`GET /health`, `node.implementation` in `GET /manifest`, and
`metadata.implementation` in node presence heartbeats.

```json
{"kind":"custom","name":"Orchid","version":"2.1-rc1"}
```

The directory shows the last self-report. Both `official` and `custom`
are claims by the server. A fork can keep the default label. Clients should
use capability discovery for features and never grant privileges based on
these fields.

Registry-backed nodes send their implementation and up to 280 characters
of `node.description` to the identity server during startup and about every
30 seconds while running. Use public text only. Register the node first.
The registry prefers its own profile description and keeps the registered
display name. Local-only nodes skip presence reporting.

### Parcel links to node About

Parcel creation, listing and edge updates include `node_ref` on each parcel.

```json
{"node_ref":{"node_id":"node-1","display_name":"Garden","registry_path":"/nodes/node-1"}}
```

Use the display name as the link label. Resolve the node ID through the
current network's identity server to read fresh `about` and `availability`
fields. The path is registry-relative. For local-only nodes the path is
null. Read `GET /manifest` on the connected node and match `node.node_id`
before displaying its name, description and implementation.

### Directory audit

The public `GET /node/default_entry_target` response includes
`item.implementation` alongside `item.node_id`. It uses the same built-in
release metadata as the manifest and heartbeat.

## API reference

The HTTP API is generated from the FastAPI routes in `sprawl_node_api.py`.
Docstrings on the route functions are the operation descriptions. A code
change updates the document. There is no separate hand-written endpoint list.

On a running node:

- `GET /openapi.json` is the OpenAPI 3.1 document. It includes every route.
- `GET /docs` is the Swagger UI for that document.
- `GET /manifest` is the capability list: id, description, method, path, auth, and payload fields.

Session headers are declared as OpenAPI security schemes:

- `X-Sprawl-Login-Id`
- `X-Sprawl-Session-Token`
- `X-Sprawl-Subscriptions`

Authenticate with `POST /identities/ensure`, then `POST /logins/challenge`,
then `POST /logins/{login_id}/complete`. A route description says when those
headers are required. Other routes carry `identity_id` and `auth_proof` in
the request body.

Error responses 400, 401, 403, 404, 409, 429, and 500 use the shared
`SprawlError` body. `detail` is a code string, or an object with `code` when
the error carries extra detail. Validation failures stay 422.

Operator routes stay in the document and are marked `x-apis-access: operator`:
`POST /node/admin/restart` and `POST /relay/ingress`. They are not dropped.
Restart also requires `SPRAWL_ADMIN_RESTART_TOKEN` and
`SPRAWL_ADMIN_RESTART_SCRIPT` in the environment. If either is unset the route
returns 503.

## License

MIT License. Copyright (c) 2026 APIS-AI. See [LICENSE](LICENSE) and
[SECURITY.md](SECURITY.md).
