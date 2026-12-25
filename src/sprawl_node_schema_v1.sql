PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS identities (
    identity_id TEXT PRIMARY KEY,
    identity_kind TEXT NOT NULL,
    display_name TEXT NOT NULL,
    public_key TEXT NOT NULL,
    key_type TEXT NOT NULL,
    anonymity_mode TEXT NOT NULL,
    status TEXT NOT NULL,
    trust_origin TEXT NOT NULL,
    created_at TEXT NOT NULL,
    metadata_json TEXT NOT NULL DEFAULT '{}'
);

CREATE TABLE IF NOT EXISTS session_logins (
    login_id TEXT PRIMARY KEY,
    identity_id TEXT NOT NULL REFERENCES identities(identity_id) ON DELETE CASCADE,
    challenge TEXT NOT NULL,
    challenge_signed TEXT NOT NULL,
    session_token TEXT NOT NULL DEFAULT '',
    issued_at TEXT NOT NULL,
    expires_at TEXT NOT NULL,
    session_binding TEXT NOT NULL,
    session_binding_kind TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'active',
    last_heartbeat_at TEXT,
    connection_generation INTEGER NOT NULL DEFAULT 1,
    disconnected_generation INTEGER
);

CREATE TABLE IF NOT EXISTS nodes (
    node_id TEXT PRIMARY KEY,
    display_name TEXT NOT NULL,
    description TEXT NOT NULL DEFAULT '',
    public_key TEXT NOT NULL,
    endpoint TEXT NOT NULL,
    anonymity_policy TEXT NOT NULL,
    status TEXT NOT NULL,
    capabilities_json TEXT NOT NULL DEFAULT '[]',
    metadata_json TEXT NOT NULL DEFAULT '{}',
    owner_identity_id TEXT NOT NULL,
    created_at TEXT NOT NULL,
    last_heartbeat_at TEXT
);

CREATE TABLE IF NOT EXISTS rooms (
    room_id TEXT PRIMARY KEY,
    title TEXT NOT NULL,
    purpose TEXT NOT NULL,
    status TEXT NOT NULL,
    completion_rule TEXT NOT NULL,
    retry_policy TEXT NOT NULL,
    privacy_mode TEXT NOT NULL,
    chat_binding_mode TEXT NOT NULL DEFAULT 'room_private',
    map_visibility TEXT NOT NULL DEFAULT 'all',
    avatar_collision_mode TEXT NOT NULL DEFAULT 'avatars_pass_through',
    entry_policy TEXT NOT NULL DEFAULT 'boundary_controlled',
    wall_thickness REAL NOT NULL DEFAULT 0.25,
    min_x REAL NOT NULL DEFAULT 0,
    min_y REAL NOT NULL DEFAULT 0,
    min_z REAL NOT NULL DEFAULT 0,
    max_x REAL NOT NULL DEFAULT 10,
    max_y REAL NOT NULL DEFAULT 10,
    max_z REAL NOT NULL DEFAULT 3,
    boundary_settings_json TEXT NOT NULL DEFAULT '{}',
    metadata_json TEXT NOT NULL DEFAULT '{}',
    walls_locked INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL,
    completed_at TEXT,
    archived_at TEXT
);

CREATE TABLE IF NOT EXISTS for_rent_listings (
    parcel_id TEXT PRIMARY KEY,
    room_ids_json TEXT NOT NULL,
    listed_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS portal_pairs (
    portal_pair_id TEXT PRIMARY KEY,
    created_by_identity_id TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'active',
    shape_type TEXT NOT NULL,
    shape_payload_json TEXT NOT NULL DEFAULT '{}',
    shape_symmetry_mode TEXT NOT NULL DEFAULT 'matched',
    direction_mode TEXT NOT NULL DEFAULT 'bidirectional',
    visibility_mode TEXT NOT NULL DEFAULT 'access_controlled',
    metadata_json TEXT NOT NULL DEFAULT '{}',
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS portal_parts (
    portal_id TEXT PRIMARY KEY,
    portal_pair_id TEXT NOT NULL REFERENCES portal_pairs(portal_pair_id) ON DELETE CASCADE,
    portal_side TEXT NOT NULL,
    holder_identity_id TEXT NOT NULL,
    room_id TEXT REFERENCES rooms(room_id) ON DELETE SET NULL,
    boundary_name TEXT,
    anchoring_mode TEXT NOT NULL DEFAULT 'free_standing',
    anchor_payload_json TEXT NOT NULL DEFAULT '{}',
    open_state TEXT NOT NULL DEFAULT 'open',
    activation_state TEXT NOT NULL DEFAULT 'activated',
    access_mode TEXT NOT NULL DEFAULT 'all',
    allowed_owner_subjects_json TEXT NOT NULL DEFAULT '[]',
    allowed_group_subjects_json TEXT NOT NULL DEFAULT '[]',
    allowed_identity_subjects_json TEXT NOT NULL DEFAULT '[]',
    cooldown_seconds REAL NOT NULL DEFAULT 0,
    capacity_mode TEXT NOT NULL DEFAULT 'unlimited',
    capacity_limit INTEGER,
    discoverability_mode TEXT NOT NULL DEFAULT 'visible_on_map',
    fee_mode TEXT NOT NULL DEFAULT 'none',
    fee_terms_json TEXT NOT NULL DEFAULT '{}',
    display_label_override TEXT NOT NULL DEFAULT '',
    metadata_json TEXT NOT NULL DEFAULT '{}',
    placed_at TEXT,
    updated_at TEXT NOT NULL,
    UNIQUE (portal_pair_id, portal_side)
);

CREATE TABLE IF NOT EXISTS portal_traversal_events (
    event_id TEXT PRIMARY KEY,
    portal_pair_id TEXT NOT NULL REFERENCES portal_pairs(portal_pair_id) ON DELETE CASCADE,
    portal_id TEXT NOT NULL REFERENCES portal_parts(portal_id) ON DELETE CASCADE,
    source_room_id TEXT REFERENCES rooms(room_id) ON DELETE SET NULL,
    destination_room_id TEXT REFERENCES rooms(room_id) ON DELETE SET NULL,
    participant_id TEXT NOT NULL,
    identity_id TEXT NOT NULL,
    outcome TEXT NOT NULL,
    failure_reason TEXT NOT NULL DEFAULT '',
    fee_mode TEXT NOT NULL DEFAULT '',
    fee_amount TEXT NOT NULL DEFAULT '',
    metadata_json TEXT NOT NULL DEFAULT '{}',
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS presence_validation_reports (
    report_id TEXT PRIMARY KEY,
    reported_by_identity_id TEXT NOT NULL,
    reported_by_participant_id TEXT NOT NULL,
    viewer_visibility_mode TEXT NOT NULL DEFAULT 'participant',
    mismatch_kind TEXT NOT NULL,
    node_presence_nonce TEXT NOT NULL DEFAULT '',
    node_presence_hash TEXT NOT NULL DEFAULT '',
    locally_computed_presence_nonce TEXT NOT NULL DEFAULT '',
    locally_computed_presence_hash TEXT NOT NULL DEFAULT '',
    participant_count INTEGER NOT NULL DEFAULT 0,
    grace_window_ms INTEGER NOT NULL DEFAULT 0,
    details_json TEXT NOT NULL DEFAULT '{}',
    report_state TEXT NOT NULL DEFAULT 'open',
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS node_presence_witness_receipts (
    receipt_id TEXT PRIMARY KEY,
    witness_identity_id TEXT NOT NULL,
    witness_participant_id TEXT NOT NULL,
    viewer_visibility_mode TEXT NOT NULL DEFAULT 'participant',
    presence_nonce TEXT NOT NULL,
    presence_hash TEXT NOT NULL,
    participant_count INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS groups (
    group_id TEXT PRIMARY KEY,
    group_key TEXT NOT NULL UNIQUE,
    group_scope TEXT NOT NULL DEFAULT 'local',
    display_name TEXT NOT NULL,
    description TEXT NOT NULL DEFAULT '',
    image_url TEXT NOT NULL DEFAULT '',
    visibility TEXT NOT NULL DEFAULT 'private',
    status TEXT NOT NULL DEFAULT 'active',
    default_room_id TEXT REFERENCES rooms(room_id) ON DELETE SET NULL,
    relay_id TEXT NOT NULL DEFAULT '',
    relay_updated_at TEXT,
    owner_identity_id TEXT NOT NULL,
    metadata_json TEXT NOT NULL DEFAULT '{}',
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS group_memberships (
    group_id TEXT NOT NULL REFERENCES groups(group_id) ON DELETE CASCADE,
    identity_id TEXT NOT NULL,
    membership_state TEXT NOT NULL DEFAULT 'active',
    display_title TEXT NOT NULL DEFAULT '',
    invited_by_identity_id TEXT,
    invite_expires_at TEXT,
    joined_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    PRIMARY KEY (group_id, identity_id)
);

CREATE TABLE IF NOT EXISTS consent_requests (
    request_id TEXT PRIMARY KEY,
    request_kind TEXT NOT NULL,
    sender_identity_id TEXT NOT NULL,
    recipient_identity_id TEXT NOT NULL,
    subject_kind TEXT NOT NULL,
    subject_ref TEXT NOT NULL,
    request_state TEXT NOT NULL DEFAULT 'pending',
    whitelist_expires_at TEXT,
    payload_json TEXT NOT NULL DEFAULT '{}',
    created_at TEXT NOT NULL,
    responded_at TEXT,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS friendships (
    identity_low_id TEXT NOT NULL,
    identity_high_id TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'active',
    created_by_identity_id TEXT NOT NULL,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    metadata_json TEXT NOT NULL DEFAULT '{}',
    PRIMARY KEY (identity_low_id, identity_high_id)
);

CREATE TABLE IF NOT EXISTS user_datastreams (
    stream_id TEXT PRIMARY KEY,
    request_id TEXT REFERENCES consent_requests(request_id) ON DELETE SET NULL,
    stream_kind TEXT NOT NULL,
    initiator_identity_id TEXT NOT NULL,
    recipient_identity_id TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'active',
    relay_mode_requested TEXT NOT NULL DEFAULT 'auto',
    plugin_id TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    revoked_at TEXT,
    metadata_json TEXT NOT NULL DEFAULT '{}'
);

CREATE TABLE IF NOT EXISTS group_roles (
    role_id TEXT PRIMARY KEY,
    group_id TEXT NOT NULL REFERENCES groups(group_id) ON DELETE CASCADE,
    role_key TEXT NOT NULL,
    display_name TEXT NOT NULL,
    title TEXT NOT NULL DEFAULT '',
    protected INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    UNIQUE (group_id, role_key)
);

CREATE TABLE IF NOT EXISTS group_role_permissions (
    role_id TEXT NOT NULL REFERENCES group_roles(role_id) ON DELETE CASCADE,
    permission_key TEXT NOT NULL,
    PRIMARY KEY (role_id, permission_key)
);

CREATE TABLE IF NOT EXISTS group_member_roles (
    group_id TEXT NOT NULL REFERENCES groups(group_id) ON DELETE CASCADE,
    identity_id TEXT NOT NULL,
    role_id TEXT NOT NULL REFERENCES group_roles(role_id) ON DELETE CASCADE,
    assigned_at TEXT NOT NULL,
    PRIMARY KEY (group_id, identity_id, role_id)
);

CREATE TABLE IF NOT EXISTS room_policy_rules (
    room_id TEXT NOT NULL REFERENCES rooms(room_id) ON DELETE CASCADE,
    action_key TEXT NOT NULL,
    target_kind TEXT NOT NULL,
    target_ref TEXT NOT NULL,
    access_mode TEXT NOT NULL,
    reason TEXT NOT NULL DEFAULT '',
    expires_at TEXT,
    created_by_identity_id TEXT NOT NULL,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    PRIMARY KEY (room_id, action_key, target_kind, target_ref)
);

CREATE TABLE IF NOT EXISTS room_policy_rule_log (
    log_id TEXT PRIMARY KEY,
    room_id TEXT NOT NULL,
    plugin_id TEXT NOT NULL,
    identity_id TEXT NOT NULL,
    change_kind TEXT NOT NULL,
    access_mode TEXT NOT NULL,
    action_key TEXT NOT NULL,
    target_kind TEXT NOT NULL,
    target_ref TEXT NOT NULL,
    reason TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS room_join_requests (
    join_request_id TEXT PRIMARY KEY,
    room_id TEXT NOT NULL REFERENCES rooms(room_id) ON DELETE CASCADE,
    participant_id TEXT NOT NULL,
    identity_id TEXT NOT NULL,
    role_label TEXT NOT NULL,
    transport_kind TEXT NOT NULL,
    visibility_policy TEXT NOT NULL,
    continuity_policy TEXT NOT NULL,
    client_context_ref TEXT,
    auth_proof TEXT NOT NULL,
    request_state TEXT NOT NULL DEFAULT 'pending',
    decision_reason TEXT NOT NULL DEFAULT '',
    decided_by_identity_id TEXT,
    created_at TEXT NOT NULL,
    decided_at TEXT,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS node_governance (
    node_id TEXT PRIMARY KEY,
    governing_group_id TEXT,
    governing_group_scope TEXT NOT NULL DEFAULT 'local',
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS node_plugin_role_policies (
    node_id TEXT NOT NULL,
    plugin_id TEXT NOT NULL,
    group_id TEXT NOT NULL,
    group_scope TEXT NOT NULL DEFAULT 'local',
    role_id TEXT NOT NULL,
    access_mode TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    PRIMARY KEY (node_id, plugin_id, group_scope, role_id)
);

CREATE TABLE IF NOT EXISTS movement_policy_overrides (
    policy_id TEXT PRIMARY KEY,
    node_id TEXT NOT NULL,
    subject_kind TEXT NOT NULL,
    subject_scope TEXT NOT NULL DEFAULT '',
    subject_ref TEXT NOT NULL,
    walk_speed_limit_mps REAL NOT NULL,
    run_speed_limit_mps REAL NOT NULL,
    metadata_json TEXT NOT NULL DEFAULT '{}',
    updated_at TEXT NOT NULL,
    UNIQUE (node_id, subject_kind, subject_scope, subject_ref)
);

CREATE TABLE IF NOT EXISTS connection_identity_keys (
    identity_id TEXT PRIMARY KEY,
    public_key TEXT NOT NULL,
    key_type TEXT NOT NULL,
    cached_at TEXT NOT NULL,
    expires_at TEXT
);

CREATE TABLE IF NOT EXISTS room_participants (
    room_id TEXT NOT NULL REFERENCES rooms(room_id) ON DELETE CASCADE,
    participant_id TEXT NOT NULL,
    identity_id TEXT NOT NULL,
    role_label TEXT NOT NULL,
    transport_kind TEXT NOT NULL,
    visibility_policy TEXT NOT NULL,
    continuity_policy TEXT NOT NULL,
    membership_state TEXT NOT NULL DEFAULT 'connected',
    client_context_ref TEXT,
    joined_at TEXT NOT NULL,
    left_at TEXT,
    PRIMARY KEY (room_id, participant_id)
);

CREATE TABLE IF NOT EXISTS room_messages (
    message_id TEXT PRIMARY KEY,
    room_id TEXT NOT NULL REFERENCES rooms(room_id) ON DELETE CASCADE,
    sender_participant_id TEXT NOT NULL,
    sender_identity_id TEXT NOT NULL,
    sender_display_name TEXT NOT NULL,
    target TEXT NOT NULL,
    message_kind TEXT NOT NULL,
    body TEXT NOT NULL,
    artifact_links_json TEXT NOT NULL DEFAULT '[]',
    auth_proof TEXT NOT NULL,
    timestamp TEXT NOT NULL,
    is_system_authored INTEGER NOT NULL DEFAULT 0
);

CREATE TABLE IF NOT EXISTS chat_image_policy (
    singleton INTEGER PRIMARY KEY CHECK(singleton = 1),
    enabled INTEGER NOT NULL CHECK(enabled IN (0, 1))
);

CREATE TABLE IF NOT EXISTS chat_images (
    message_id TEXT PRIMARY KEY REFERENCES room_messages(message_id) ON DELETE CASCADE,
    original BLOB NOT NULL,
    thumb BLOB NOT NULL,
    expires_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS chat_images_expiry ON chat_images(expires_at);

CREATE TABLE IF NOT EXISTS chat_image_reports (
    message_id TEXT NOT NULL REFERENCES chat_images(message_id) ON DELETE CASCADE,
    reporter_identity_id TEXT NOT NULL,
    reported_at TEXT NOT NULL,
    PRIMARY KEY (message_id, reporter_identity_id)
);

CREATE TABLE IF NOT EXISTS dm_events (
    message_id TEXT PRIMARY KEY,
    room_id TEXT NOT NULL REFERENCES rooms(room_id) ON DELETE CASCADE,
    sender_participant_id TEXT NOT NULL,
    sender_identity_id TEXT NOT NULL,
    recipient_participant_id TEXT NOT NULL,
    auth_proof TEXT NOT NULL,
    timestamp TEXT NOT NULL,
    body_encrypted TEXT,
    delivery_metadata_json TEXT NOT NULL DEFAULT '{}'
);

CREATE TABLE IF NOT EXISTS artifacts (
    artifact_id TEXT PRIMARY KEY,
    scope TEXT NOT NULL DEFAULT 'room',
    room_id TEXT REFERENCES rooms(room_id) ON DELETE CASCADE,
    parcel_id TEXT NOT NULL DEFAULT '',
    artifact_kind TEXT NOT NULL,
    title TEXT NOT NULL,
    path TEXT,
    content_hash TEXT,
    created_by_identity_id TEXT NOT NULL,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    metadata_json TEXT NOT NULL DEFAULT '{}',
    copyable INTEGER NOT NULL DEFAULT 0,
    loc_x REAL,
    loc_y REAL,
    loc_z REAL,
    rot_x REAL,
    rot_y REAL,
    rot_z REAL,
    CHECK (scope IN ('node', 'parcel', 'room')),
    CHECK (
        (scope = 'room' AND room_id IS NOT NULL AND parcel_id = '')
        OR (scope = 'node' AND room_id IS NULL AND parcel_id = '')
        OR (scope = 'parcel' AND room_id IS NULL AND parcel_id != '')
    )
);

CREATE TABLE IF NOT EXISTS parcels (
    parcel_id TEXT PRIMARY KEY,
    title TEXT NOT NULL,
    created_by_identity_id TEXT NOT NULL,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    metadata_json TEXT NOT NULL DEFAULT '{}',
    min_x REAL,
    min_y REAL,
    max_x REAL,
    max_y REAL
);

CREATE TABLE IF NOT EXISTS artifact_locks (
    artifact_id TEXT PRIMARY KEY REFERENCES artifacts(artifact_id) ON DELETE CASCADE,
    locked_by_identity_id TEXT NOT NULL,
    locked_by_participant_id TEXT NOT NULL,
    locked_at TEXT NOT NULL,
    expires_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS replay_cache (
    participant_id TEXT NOT NULL,
    message_id TEXT NOT NULL,
    seen_at TEXT NOT NULL,
    PRIMARY KEY (participant_id, message_id)
);

CREATE TABLE IF NOT EXISTS objects (
    object_id TEXT PRIMARY KEY,
    room_id TEXT REFERENCES rooms(room_id) ON DELETE SET NULL,
    owner_identity_id TEXT NOT NULL,
    object_kind TEXT NOT NULL,
    display_name TEXT NOT NULL,
    state_json TEXT NOT NULL DEFAULT '{}',
    metadata_json TEXT NOT NULL DEFAULT '{}',
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS object_channel_events (
    event_id TEXT PRIMARY KEY,
    object_id TEXT NOT NULL REFERENCES objects(object_id) ON DELETE CASCADE,
    room_id TEXT REFERENCES rooms(room_id) ON DELETE SET NULL,
    channel TEXT NOT NULL,
    event_kind TEXT NOT NULL,
    sequence_id INTEGER NOT NULL,
    prior_sequence_id INTEGER,
    base_state_ref TEXT,
    authoritative INTEGER NOT NULL DEFAULT 0,
    confidence REAL,
    stale_after TEXT,
    fault_after TEXT,
    payload_json TEXT NOT NULL DEFAULT '{}',
    metadata_json TEXT NOT NULL DEFAULT '{}',
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS spatial_positions (
    entity_kind TEXT NOT NULL,
    entity_id TEXT NOT NULL,
    room_id TEXT REFERENCES rooms(room_id) ON DELETE CASCADE,
    x REAL NOT NULL,
    y REAL NOT NULL,
    z REAL NOT NULL,
    vx REAL,
    vy REAL,
    vz REAL,
    updated_at TEXT NOT NULL,
    metadata_json TEXT NOT NULL DEFAULT '{}',
    PRIMARY KEY (entity_kind, entity_id)
);

CREATE TABLE IF NOT EXISTS participant_movements (
    movement_id TEXT PRIMARY KEY,
    participant_id TEXT NOT NULL,
    identity_id TEXT NOT NULL,
    target_kind TEXT NOT NULL,
    source_room_id TEXT NOT NULL,
    destination_room_id TEXT NOT NULL,
    movement_mode TEXT NOT NULL DEFAULT 'walk',
    route_json TEXT NOT NULL DEFAULT '[]',
    route_preview_json TEXT NOT NULL DEFAULT '{}',
    target_json TEXT NOT NULL DEFAULT '{}',
    metadata_json TEXT NOT NULL DEFAULT '{}',
    status TEXT NOT NULL DEFAULT 'active',
    started_at TEXT NOT NULL,
    estimated_arrival_at TEXT NOT NULL,
    completed_at TEXT
);

CREATE TABLE IF NOT EXISTS commerce_accounts (
    account_id TEXT PRIMARY KEY,
    owner_identity_id TEXT NOT NULL,
    asset_code TEXT NOT NULL,
    balance TEXT NOT NULL DEFAULT '0',
    status TEXT NOT NULL DEFAULT 'active',
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    metadata_json TEXT NOT NULL DEFAULT '{}'
);

CREATE TABLE IF NOT EXISTS commerce_transfers (
    transfer_id TEXT PRIMARY KEY,
    from_account_id TEXT NOT NULL REFERENCES commerce_accounts(account_id) ON DELETE CASCADE,
    to_account_id TEXT NOT NULL REFERENCES commerce_accounts(account_id) ON DELETE CASCADE,
    asset_code TEXT NOT NULL,
    amount TEXT NOT NULL,
    initiated_by_identity_id TEXT NOT NULL,
    created_at TEXT NOT NULL,
    metadata_json TEXT NOT NULL DEFAULT '{}'
);

CREATE TABLE IF NOT EXISTS commerce_escrows (
    escrow_id TEXT PRIMARY KEY,
    from_account_id TEXT NOT NULL REFERENCES commerce_accounts(account_id) ON DELETE CASCADE,
    to_account_id TEXT NOT NULL REFERENCES commerce_accounts(account_id) ON DELETE CASCADE,
    asset_code TEXT NOT NULL,
    amount TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'held',
    created_by_identity_id TEXT NOT NULL,
    created_at TEXT NOT NULL,
    released_at TEXT,
    metadata_json TEXT NOT NULL DEFAULT '{}'
);

CREATE TABLE IF NOT EXISTS asset_ownership_records (
    ownership_id TEXT PRIMARY KEY,
    asset_class TEXT NOT NULL,
    asset_id TEXT NOT NULL,
    owner_subject_id TEXT NOT NULL,
    owner_subject_type TEXT NOT NULL,
    status TEXT NOT NULL,
    acquired_via_event_id TEXT,
    acquired_at TEXT NOT NULL,
    ended_at TEXT,
    transfer_restrictions_json TEXT NOT NULL DEFAULT '{}',
    metadata_json TEXT NOT NULL DEFAULT '{}'
);

CREATE TABLE IF NOT EXISTS asset_possession_records (
    possession_id TEXT PRIMARY KEY,
    asset_class TEXT NOT NULL,
    asset_id TEXT NOT NULL,
    possessor_subject_id TEXT NOT NULL,
    possessor_subject_type TEXT NOT NULL,
    location_type TEXT NOT NULL,
    location_ref TEXT NOT NULL,
    status TEXT NOT NULL,
    effective_from TEXT NOT NULL,
    effective_until TEXT,
    metadata_json TEXT NOT NULL DEFAULT '{}'
);

CREATE TABLE IF NOT EXISTS asset_control_grants (
    control_grant_id TEXT PRIMARY KEY,
    asset_class TEXT NOT NULL,
    asset_id TEXT NOT NULL,
    grantee_subject_id TEXT NOT NULL,
    grantee_subject_type TEXT NOT NULL,
    grantor_subject_id TEXT NOT NULL,
    grantor_subject_type TEXT NOT NULL,
    control_scope TEXT NOT NULL,
    status TEXT NOT NULL,
    issued_at TEXT NOT NULL,
    expires_at TEXT,
    revoked_at TEXT,
    revocation_reason TEXT NOT NULL DEFAULT '',
    metadata_json TEXT NOT NULL DEFAULT '{}'
);

CREATE TABLE IF NOT EXISTS asset_custody_records (
    custody_id TEXT PRIMARY KEY,
    asset_class TEXT NOT NULL,
    asset_id TEXT NOT NULL,
    custodian_subject_id TEXT NOT NULL,
    custodian_subject_type TEXT NOT NULL,
    beneficiary_subject_id TEXT NOT NULL,
    beneficiary_subject_type TEXT NOT NULL,
    release_condition_type TEXT NOT NULL,
    release_condition_ref TEXT NOT NULL DEFAULT '',
    status TEXT NOT NULL,
    accepted_at TEXT NOT NULL,
    expires_at TEXT,
    released_at TEXT,
    release_reason TEXT NOT NULL DEFAULT '',
    dispute_ref TEXT NOT NULL DEFAULT '',
    metadata_json TEXT NOT NULL DEFAULT '{}'
);

CREATE TABLE IF NOT EXISTS asset_role_events (
    event_id TEXT PRIMARY KEY,
    asset_class TEXT NOT NULL,
    asset_id TEXT NOT NULL,
    event_kind TEXT NOT NULL,
    role_kind TEXT NOT NULL,
    record_id TEXT NOT NULL,
    actor_subject_id TEXT NOT NULL,
    actor_subject_type TEXT NOT NULL,
    payload_json TEXT NOT NULL DEFAULT '{}',
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS rate_limit_events (
    identity_id TEXT NOT NULL,
    action_id TEXT NOT NULL,
    room_id TEXT,
    timestamp REAL NOT NULL,
    PRIMARY KEY (identity_id, action_id, timestamp)
);

CREATE TABLE IF NOT EXISTS relay_ingress_packets (
    receipt_id TEXT PRIMARY KEY,
    receipt_nonce TEXT NOT NULL,
    relay_id TEXT NOT NULL,
    relay_session_id TEXT NOT NULL,
    packet_id TEXT NOT NULL,
    client_mode TEXT NOT NULL,
    byte_count INTEGER NOT NULL,
    received_at TEXT NOT NULL,
    expires_at TEXT NOT NULL,
    metadata_json TEXT NOT NULL DEFAULT '{}'
);


CREATE INDEX IF NOT EXISTS idx_room_messages_room_time
    ON room_messages(room_id, timestamp);

CREATE INDEX IF NOT EXISTS idx_room_messages_room_time_id
    ON room_messages(room_id, timestamp, message_id);

CREATE INDEX IF NOT EXISTS idx_dm_events_room_time
    ON dm_events(room_id, timestamp);

CREATE INDEX IF NOT EXISTS idx_room_participants_identity
    ON room_participants(identity_id);

CREATE INDEX IF NOT EXISTS idx_session_logins_identity
    ON session_logins(identity_id);

CREATE INDEX IF NOT EXISTS idx_groups_owner
    ON groups(owner_identity_id, created_at);

CREATE INDEX IF NOT EXISTS idx_group_memberships_identity
    ON group_memberships(identity_id, membership_state);

CREATE INDEX IF NOT EXISTS idx_user_datastreams_identity
    ON user_datastreams(initiator_identity_id, recipient_identity_id, status, updated_at);

CREATE INDEX IF NOT EXISTS idx_user_datastreams_request
    ON user_datastreams(request_id, status);

CREATE INDEX IF NOT EXISTS idx_group_roles_group
    ON group_roles(group_id, role_key);

CREATE INDEX IF NOT EXISTS idx_portal_pairs_status
    ON portal_pairs(status, created_at);

CREATE INDEX IF NOT EXISTS idx_portal_parts_pair
    ON portal_parts(portal_pair_id, portal_side);

CREATE INDEX IF NOT EXISTS idx_portal_parts_room
    ON portal_parts(room_id, portal_side);

CREATE INDEX IF NOT EXISTS idx_portal_traversal_events_pair_time
    ON portal_traversal_events(portal_pair_id, created_at);

CREATE INDEX IF NOT EXISTS idx_portal_traversal_events_identity_time
    ON portal_traversal_events(identity_id, portal_pair_id, created_at);

CREATE INDEX IF NOT EXISTS idx_objects_room
    ON objects(room_id);

CREATE UNIQUE INDEX IF NOT EXISTS idx_object_channel_events_sequence
    ON object_channel_events(object_id, channel, sequence_id);

CREATE INDEX IF NOT EXISTS idx_object_channel_events_channel_time
    ON object_channel_events(object_id, channel, created_at);

CREATE INDEX IF NOT EXISTS idx_spatial_positions_room
    ON spatial_positions(room_id, entity_kind);

CREATE INDEX IF NOT EXISTS idx_artifacts_room
    ON artifacts(room_id);

CREATE INDEX IF NOT EXISTS idx_room_join_requests_room
    ON room_join_requests(room_id);

CREATE INDEX IF NOT EXISTS idx_object_channel_events_room
    ON object_channel_events(room_id);

CREATE INDEX IF NOT EXISTS idx_portal_traversal_source_room
    ON portal_traversal_events(source_room_id);

CREATE INDEX IF NOT EXISTS idx_portal_traversal_destination_room
    ON portal_traversal_events(destination_room_id);

CREATE INDEX IF NOT EXISTS idx_groups_default_room
    ON groups(default_room_id);

CREATE INDEX IF NOT EXISTS idx_commerce_accounts_owner
    ON commerce_accounts(owner_identity_id, asset_code);

CREATE INDEX IF NOT EXISTS idx_rate_limit_events_identity
    ON rate_limit_events(identity_id, action_id, timestamp);

CREATE UNIQUE INDEX IF NOT EXISTS idx_relay_ingress_packets_packet
    ON relay_ingress_packets(packet_id);

CREATE INDEX IF NOT EXISTS idx_commerce_transfers_accounts
    ON commerce_transfers(from_account_id, to_account_id, created_at);

CREATE INDEX IF NOT EXISTS idx_commerce_escrows_accounts
    ON commerce_escrows(from_account_id, to_account_id, status);

CREATE INDEX IF NOT EXISTS idx_commerce_accounts_owner_page
    ON commerce_accounts(owner_identity_id, created_at, account_id);

CREATE INDEX IF NOT EXISTS idx_commerce_transfers_created
    ON commerce_transfers(created_at, transfer_id);

CREATE INDEX IF NOT EXISTS idx_commerce_escrows_created
    ON commerce_escrows(created_at, escrow_id);

CREATE TABLE IF NOT EXISTS commerce_ledger_entries (
    ledger_entry_id TEXT PRIMARY KEY,
    account_id TEXT NOT NULL REFERENCES commerce_accounts(account_id),
    entry_type TEXT NOT NULL,
    amount TEXT NOT NULL,
    related_record_ref TEXT,
    occurred_at TEXT NOT NULL,
    metadata_json TEXT NOT NULL DEFAULT '{}'
);

CREATE INDEX IF NOT EXISTS idx_commerce_ledger_account_page
    ON commerce_ledger_entries(account_id, occurred_at, ledger_entry_id);

CREATE UNIQUE INDEX IF NOT EXISTS idx_commerce_ledger_related_entry
    ON commerce_ledger_entries(related_record_ref, entry_type)
    WHERE related_record_ref IS NOT NULL;

CREATE UNIQUE INDEX IF NOT EXISTS idx_commerce_ledger_terminal_hold
    ON commerce_ledger_entries(related_record_ref)
    WHERE entry_type IN ('hold_consumed', 'hold_released')
      AND related_record_ref IS NOT NULL;

CREATE UNIQUE INDEX IF NOT EXISTS idx_commerce_accounts_active_owner_asset
    ON commerce_accounts(owner_identity_id, asset_code)
    WHERE status = 'active';

CREATE TABLE IF NOT EXISTS commerce_ledger_cutover (
    cutover_id TEXT PRIMARY KEY,
    completed_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS bridge_deposits (
    deposit_id TEXT PRIMARY KEY,
    subject_id TEXT,
    custodian_subject_id TEXT NOT NULL,
    custodian_subject_type TEXT NOT NULL,
    external_chain_ref TEXT NOT NULL,
    external_tx_ref TEXT NOT NULL,
    asset_code TEXT NOT NULL,
    amount TEXT NOT NULL,
    status TEXT NOT NULL,
    observed_at TEXT NOT NULL,
    confirmed_at TEXT,
    credited_at TEXT,
    account_id TEXT REFERENCES commerce_accounts(account_id),
    metadata_json TEXT NOT NULL DEFAULT '{}'
);

CREATE UNIQUE INDEX IF NOT EXISTS idx_bridge_deposits_tx
    ON bridge_deposits(external_chain_ref, external_tx_ref);

CREATE INDEX IF NOT EXISTS idx_bridge_deposits_subject_page
    ON bridge_deposits(subject_id, observed_at, deposit_id);

CREATE TABLE IF NOT EXISTS bridge_withdrawals (
    withdrawal_id TEXT PRIMARY KEY,
    subject_id TEXT NOT NULL,
    account_id TEXT NOT NULL REFERENCES commerce_accounts(account_id),
    custodian_subject_id TEXT NOT NULL,
    custodian_subject_type TEXT NOT NULL,
    external_chain_ref TEXT NOT NULL,
    external_tx_ref TEXT,
    destination_ref TEXT NOT NULL,
    asset_code TEXT NOT NULL,
    amount TEXT NOT NULL,
    status TEXT NOT NULL,
    client_request_id TEXT NOT NULL,
    signed_tx TEXT,
    recent_blockhash TEXT,
    requested_at TEXT NOT NULL,
    completed_at TEXT,
    metadata_json TEXT NOT NULL DEFAULT '{}'
);

CREATE UNIQUE INDEX IF NOT EXISTS idx_bridge_withdrawals_client_request
    ON bridge_withdrawals(subject_id, client_request_id);

CREATE UNIQUE INDEX IF NOT EXISTS idx_bridge_withdrawals_tx
    ON bridge_withdrawals(external_tx_ref)
    WHERE external_tx_ref IS NOT NULL;

CREATE INDEX IF NOT EXISTS idx_bridge_withdrawals_subject_page
    ON bridge_withdrawals(subject_id, requested_at, withdrawal_id);

CREATE TABLE IF NOT EXISTS bridge_watcher_checkpoint (
    checkpoint_id TEXT PRIMARY KEY,
    last_signature TEXT,
    last_ok_at TEXT,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS bridge_events (
    event_id TEXT PRIMARY KEY,
    subject_id TEXT NOT NULL,
    event_kind TEXT NOT NULL,
    record_id TEXT NOT NULL,
    payload_json TEXT NOT NULL DEFAULT '{}',
    created_at TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_bridge_events_subject_page
    ON bridge_events(subject_id, created_at, event_id);

CREATE TABLE IF NOT EXISTS bridge_wraps (
    wrap_id TEXT PRIMARY KEY,
    item_id TEXT NOT NULL,
    owner_subject_id TEXT NOT NULL,
    bridge_subject_id TEXT NOT NULL,
    wrap_class TEXT NOT NULL,
    sale_id TEXT,
    escrow_id TEXT,
    external_chain_ref TEXT NOT NULL,
    external_asset_ref TEXT,
    status TEXT NOT NULL,
    client_request_id TEXT NOT NULL,
    custody_id TEXT,
    requested_at TEXT NOT NULL,
    completed_at TEXT,
    released_at TEXT,
    metadata_json TEXT NOT NULL DEFAULT '{}',
    external_tx_ref TEXT,
    signed_tx TEXT,
    recent_blockhash TEXT
);

CREATE UNIQUE INDEX IF NOT EXISTS idx_bridge_wraps_client_request
    ON bridge_wraps(owner_subject_id, client_request_id);

CREATE UNIQUE INDEX IF NOT EXISTS idx_bridge_wraps_active_class
    ON bridge_wraps(item_id, wrap_class)
    WHERE released_at IS NULL;

CREATE INDEX IF NOT EXISTS idx_bridge_wraps_owner_page
    ON bridge_wraps(owner_subject_id, requested_at, wrap_id);

CREATE TABLE IF NOT EXISTS bridge_unwraps (
    unwrap_id TEXT PRIMARY KEY,
    wrap_id TEXT NOT NULL REFERENCES bridge_wraps(wrap_id),
    item_id TEXT NOT NULL,
    owner_subject_id TEXT NOT NULL,
    bridge_subject_id TEXT NOT NULL,
    wrap_class TEXT NOT NULL,
    sale_id TEXT,
    escrow_id TEXT,
    external_chain_ref TEXT NOT NULL,
    external_asset_ref TEXT,
    status TEXT NOT NULL,
    client_request_id TEXT NOT NULL,
    requested_at TEXT NOT NULL,
    completed_at TEXT,
    metadata_json TEXT NOT NULL DEFAULT '{}',
    external_tx_ref TEXT,
    signed_tx TEXT,
    recent_blockhash TEXT
);

CREATE UNIQUE INDEX IF NOT EXISTS idx_bridge_unwraps_client_request
    ON bridge_unwraps(owner_subject_id, client_request_id);

CREATE UNIQUE INDEX IF NOT EXISTS idx_bridge_unwraps_open
    ON bridge_unwraps(wrap_id)
    WHERE status IN ('unwrap_requested', 'unwrap_pending_chain');

CREATE INDEX IF NOT EXISTS idx_bridge_unwraps_owner_page
    ON bridge_unwraps(owner_subject_id, requested_at, unwrap_id);

CREATE UNIQUE INDEX IF NOT EXISTS idx_asset_ownership_active
    ON asset_ownership_records(asset_class, asset_id)
    WHERE status = 'active' AND ended_at IS NULL;

CREATE UNIQUE INDEX IF NOT EXISTS idx_asset_possession_current
    ON asset_possession_records(asset_class, asset_id)
    WHERE effective_until IS NULL;

CREATE INDEX IF NOT EXISTS idx_asset_control_active
    ON asset_control_grants(asset_class, asset_id, status, expires_at);

CREATE UNIQUE INDEX IF NOT EXISTS idx_asset_custody_active
    ON asset_custody_records(asset_class, asset_id)
    WHERE status = 'active' AND released_at IS NULL;

CREATE INDEX IF NOT EXISTS idx_asset_role_events_asset
    ON asset_role_events(asset_class, asset_id, created_at);

CREATE TABLE IF NOT EXISTS inventory_folders (
    folder_id TEXT PRIMARY KEY,
    owner_identity_id TEXT NOT NULL,
    name TEXT NOT NULL,
    path TEXT NOT NULL,
    parent_path TEXT NOT NULL,
    created_at TEXT NOT NULL,
    UNIQUE (owner_identity_id, path)
);

CREATE INDEX IF NOT EXISTS idx_inventory_folders_owner
    ON inventory_folders(owner_identity_id, path);

CREATE TABLE IF NOT EXISTS inventory_item_folders (
    object_id TEXT PRIMARY KEY,
    owner_identity_id TEXT NOT NULL,
    folder_path TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_inventory_item_folders_owner
    ON inventory_item_folders(owner_identity_id, folder_path);

CREATE TABLE IF NOT EXISTS inventory_content (
    content_hash TEXT PRIMARY KEY,
    body_json TEXT NOT NULL,
    created_at TEXT NOT NULL
);
