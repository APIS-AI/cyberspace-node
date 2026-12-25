"""Bind the live record stores to the node database.

The runtime calls this module. The stores still decide what is accepted.
A refused check leaves committed rows where they were. These methods do not
open an HTTP route, do not check a login, and do not call Solana. The tables
have no lamport, balance, or fee column.
"""

from __future__ import annotations

import sqlite3
from typing import Any

import sprawl_live_attached_good as attached_good
import sprawl_live_attachment_binding as attachment_binding
import sprawl_live_attachment_group as attachment_group
import sprawl_live_license as licenses
import sprawl_live_main_parcel as main_parcel
import sprawl_live_parcel_permission as parcel_permission
import sprawl_live_parcel_access as parcel_access
import sprawl_live_parcel_audio as parcel_audio
import sprawl_live_teleport as teleport
import sprawl_live_teleport_arrival as teleport_card
import sprawl_live_reshape as reshape
import sprawl_live_public_entry as public_entry
import sprawl_live_wall_segment as wall_segment
import sprawl_live_object_node as object_node
import sprawl_live_parcel_delete as parcel_delete
import sprawl_live_owner_pickup as owner_pickup
import sprawl_live_foreign_return as foreign_return
import sprawl_live_rental_end_objects as rental_end_objects
import sprawl_live_access_change as access_change
import sprawl_live_parcel_reshape as parcel_reshape
import sprawl_live_room_under_rental as room_under_rental
import sprawl_live_walls_for_rent as walls_for_rent
import sprawl_live_parcel_boundary_edit as parcel_boundary_edit
import sprawl_live_room_authoring as room_authoring
import sprawl_live_room_membership as room_membership
import sprawl_live_boundary_crossing as boundary_crossing
import sprawl_live_portal_pair as portal_pair
import sprawl_live_group as groups
import sprawl_live_group_membership as group_membership
import sprawl_live_group_role as group_role
import sprawl_live_role_permission as role_permission
import sprawl_live_plugin_policy as plugin_policy
import sprawl_live_authoring_grant as authoring_grant
import sprawl_live_request as consent_request
import sprawl_live_request_effect as request_effect
import sprawl_live_request_stream as request_stream
import sprawl_live_movement_state as movement_state
import sprawl_live_move_intent as move_intent
import sprawl_live_room_resolution as room_resolution
import sprawl_live_movement_event as movement_event
import sprawl_live_portal_traversal as portal_traversal
import sprawl_live_scene_envelope as scene_envelope
import sprawl_live_scene_card as scene_card
import sprawl_live_authoritative_state as authoritative_state
import sprawl_live_ghost_state as ghost_state
import sprawl_live_hard_telemetry as hard_telemetry
import sprawl_live_soft_telemetry as soft_telemetry
import sprawl_live_affordance as live_affordance
import sprawl_live_delta_envelope as delta_envelope
import sprawl_live_reconciliation as reconciliation
import sprawl_live_ghost_freshness as ghost_freshness
import sprawl_live_render_boundary as render_boundary
import sprawl_live_relay_carry as relay_carry
import sprawl_live_latency_tier as latency_tier
import sprawl_live_common_envelope as common_envelope
import sprawl_live_message_kind as live_message_kind
import sprawl_live_auth_proof as live_auth_proof
import sprawl_live_room_envelope as live_room_envelope
import sprawl_live_direct_envelope as live_direct_envelope
import sprawl_live_lock_envelope as live_lock_envelope
import sprawl_live_opaque_body as live_opaque_body
import sprawl_live_envelope_delta as live_envelope_delta
import sprawl_live_relay_privacy as live_relay_privacy
import sprawl_live_relay_service as live_relay_service
import sprawl_live_relay_session as live_relay_session
import sprawl_live_relay_receipt as live_relay_receipt
import sprawl_live_relay_outer as live_relay_outer
import sprawl_live_relay_transport as live_relay_transport
import sprawl_live_node_relay_mode as live_node_relay_mode
import sprawl_live_relay_lease as live_relay_lease
import sprawl_live_private_key_rule as live_private_key_rule
import sprawl_live_key_class as live_key_class
import sprawl_live_key_record as live_key_record
import sprawl_live_algorithm_agility as live_algorithm_agility
import sprawl_live_key_registration as live_key_registration
import sprawl_live_login_challenge as live_login_challenge
import sprawl_live_key_rotation as live_key_rotation
import sprawl_live_local_key_storage as live_local_key_storage
import sprawl_live_authority_bootstrap as live_authority_bootstrap
import sprawl_live_registry_key_storage as live_registry_key_storage
import sprawl_live_node_key_verification as live_node_key_verification
import sprawl_live_signed_flow_fields as live_signed_flow_fields
import sprawl_live_node_registry as live_node_registry
import sprawl_live_network_group_registry as live_network_group_registry
import sprawl_live_object_registry as live_object_registry
import sprawl_live_commerce_registry as live_commerce_registry
import sprawl_live_storage_split as live_storage_split
import sprawl_live_home_layout as live_home_layout
import sprawl_live_node_config as live_node_config
import sprawl_live_listing_eligibility as live_listing_eligibility
import sprawl_live_identity_storage_class as live_identity_storage_class
import sprawl_live_registry_independence as live_registry_independence
import sprawl_live_identity_registry as live_identity_registry
import sprawl_live_canonical_name as live_canonical_name
import sprawl_live_reserved_name as live_reserved_name
import sprawl_live_surname_overlay as live_surname_overlay
import sprawl_live_display_label as live_display_label
import sprawl_live_badge_display as live_badge_display
import sprawl_live_name_registration as live_name_registration
import sprawl_live_canonical_identity_record as live_canonical_identity_record
import sprawl_live_surname_catalog_entry as live_surname_catalog_entry
import sprawl_live_registry_boundary as live_registry_boundary
import sprawl_live_retention_minimization as live_retention_minimization
import sprawl_live_ip_retention as live_ip_retention
import sprawl_live_retention_log as live_retention_log
import sprawl_live_client_role as live_client_role
import sprawl_live_presence_gate as live_presence_gate
import sprawl_live_feature_manifest as live_feature_manifest
import sprawl_live_client_context as live_client_context
import sprawl_live_streaming_boundary as live_streaming_boundary
import sprawl_live_relay_access as live_relay_access
import sprawl_live_presence_heartbeat as live_presence_heartbeat
import sprawl_live_light_client_role as live_light_client_role
import sprawl_live_subscription_gate as live_subscription_gate
import sprawl_live_plugin_install as live_plugin_install
import sprawl_live_client_storage as live_client_storage
import sprawl_live_inbox_collect as live_inbox_collect
import sprawl_live_private_transport as live_private_transport
import sprawl_live_plugin_boundary as live_plugin_boundary
import sprawl_live_plugin_sandbox_rule as live_plugin_sandbox_rule
import sprawl_live_plugin_trust as live_plugin_trust
import sprawl_live_plugin_signal_subscribe as live_plugin_signal_subscribe
import sprawl_live_plugin_signal_privacy as live_plugin_signal_privacy
import sprawl_live_plugin_host_context as live_plugin_host_context
import sprawl_live_plugin_host_action as live_plugin_host_action
import sprawl_live_plugin_local_storage as live_plugin_local_storage
import sprawl_live_plugin_lifecycle as live_plugin_lifecycle
import sprawl_live_plugin_envelope as live_plugin_envelope
import sprawl_live_plugin_intercom as live_plugin_intercom
import sprawl_live_capability_badge as live_capability_badge
import sprawl_live_bouncer_decision as live_bouncer_decision
import sprawl_live_bouncer_contract as live_bouncer_contract
import sprawl_live_bouncer_storage as live_bouncer_storage
import sprawl_live_bouncer_flow as live_bouncer_flow
import sprawl_live_bouncer_lifecycle as live_bouncer_lifecycle
import sprawl_live_bouncer_acceptance as live_bouncer_acceptance
import sprawl_live_inventory_type as live_inventory_type
import sprawl_live_inventory_stamp as live_inventory_stamp
import sprawl_live_inventory_copy as live_inventory_copy
import sprawl_live_inventory_header as live_inventory_header
import sprawl_live_inventory_read as live_inventory_read
import sprawl_live_inventory_edit as live_inventory_edit
import sprawl_live_inventory_document as live_inventory_document
import sprawl_live_inventory_type_gate as live_inventory_type_gate
import sprawl_live_item_create as live_item_create
import sprawl_live_item_lifecycle as live_item_lifecycle
import sprawl_live_location_change as live_location_change
import sprawl_live_node_spawn as live_node_spawn
import sprawl_live_node_return as live_node_return
import sprawl_live_container_place as live_container_place
import sprawl_live_container_remove as live_container_remove
import sprawl_live_container_moved as live_container_moved
import sprawl_live_container_destroyed as live_container_destroyed
import sprawl_live_stack_split as live_stack_split
import sprawl_live_stack_merge as live_stack_merge
import sprawl_live_item_suspend as live_item_suspend
import sprawl_live_item_quarantine as live_item_quarantine
import sprawl_live_item_clear as live_item_clear
import sprawl_live_item_destroy as live_item_destroy
import sprawl_live_inventory_home as live_inventory_home
import sprawl_live_vault_role as live_vault_role
import sprawl_live_vault_class as live_vault_class
import sprawl_live_inventory_home_ref as live_inventory_home_ref
import sprawl_live_vault_handoff as live_vault_handoff
import sprawl_live_vault_delivery as live_vault_delivery
import sprawl_live_vault_migration as live_vault_migration
import sprawl_live_vault_provider as live_vault_provider
import sprawl_live_vault_failure as live_vault_failure
import sprawl_live_vault_payload as live_vault_payload
import sprawl_live_vault_topology as live_vault_topology
import sprawl_live_persistence_trinity as live_persistence_trinity
import sprawl_live_vault_nonloss as live_vault_nonloss
import sprawl_live_local_frame as live_local_frame
import sprawl_live_node_footprint as live_node_footprint
import sprawl_live_node_edge as live_node_edge
import sprawl_live_chat_binding as live_chat_binding
import sprawl_live_avatar_collision as live_avatar_collision
import sprawl_live_home_destination as live_home_destination
import sprawl_live_movement_cap as live_movement_cap
import sprawl_live_presence_consensus as live_presence_consensus
import sprawl_live_portal_shape as live_portal_shape
import sprawl_live_portal_limits as live_portal_limits
import sprawl_live_portal_asset as live_portal_asset
import sprawl_live_map_visibility as live_map_visibility
import sprawl_live_zone_overlay as live_zone_overlay
import sprawl_live_alh_role as live_alh_role
import sprawl_live_alh_manifest as live_alh_manifest
import sprawl_live_alh_layers as live_alh_layers
import sprawl_live_alh_identity as live_alh_identity
import sprawl_live_alh_signature as live_alh_signature
import sprawl_live_alh_input_scope as live_alh_input_scope
import sprawl_live_alh_fallback as live_alh_fallback
import sprawl_live_alh_budget as live_alh_budget
import sprawl_live_alh_decision as live_alh_decision
import sprawl_live_alh_audit as live_alh_audit
import sprawl_live_alh_revocation as live_alh_revocation
import sprawl_live_alh_privacy as live_alh_privacy
import sprawl_live_alh_portability as live_alh_portability
import sprawl_live_shard_cost_origin as live_shard_cost_origin
import sprawl_live_skeleton_forbidden as live_skeleton_forbidden
import sprawl_live_skeleton_intent as live_skeleton_intent
import sprawl_live_static_inspection as live_static_inspection
import sprawl_live_live_benchmark as live_live_benchmark
import sprawl_live_benchmark_cache as live_benchmark_cache
import sprawl_live_render_decision as live_render_decision
import sprawl_live_local_render_policy as live_local_render_policy
import sprawl_live_room_prediction as live_room_prediction
import sprawl_live_benchmark_threat as live_benchmark_threat
import sprawl_live_benchmark_isolation as live_benchmark_isolation
import sprawl_live_shard_economy as live_shard_economy
import sprawl_live_shard_open as live_shard_open
import sprawl_live_skeleton_core as live_skeleton_core
import sprawl_live_skeleton_goal as live_skeleton_goal
import sprawl_live_skeleton_plugin_boundary as live_skeleton_plugin_boundary
import sprawl_live_skeleton_move_ops as live_skeleton_move_ops
import sprawl_live_skeleton_move_validation as live_skeleton_move_validation
import sprawl_live_skeleton_determinism as live_skeleton_determinism
import sprawl_live_skeleton_room_authoring as live_skeleton_room_authoring
import sprawl_live_skeleton_topology as live_skeleton_topology
import sprawl_live_skeleton_portal as live_skeleton_portal
import sprawl_live_skeleton_portal_result as live_skeleton_portal_result
import sprawl_live_skeleton_scene as live_skeleton_scene
import sprawl_live_skeleton_commands as live_skeleton_commands
import sprawl_live_skeleton_acceptance as live_skeleton_acceptance
import sprawl_live_speech_position as live_speech_position
import sprawl_live_speech_enforcement as live_speech_enforcement
import sprawl_live_speech_ideology as live_speech_ideology
import sprawl_live_speech_sovereignty as live_speech_sovereignty
import sprawl_live_speech_participation as live_speech_participation
import sprawl_live_speech_jurisdiction as live_speech_jurisdiction
import sprawl_live_operator_standing as live_operator_standing
import sprawl_live_badge_operator as live_badge_operator
import sprawl_live_badge_holder as live_badge_holder
import sprawl_live_local_decoration as live_local_decoration
import sprawl_live_presentation_spoof as live_presentation_spoof
import sprawl_live_staff_entry as live_staff_entry
import sprawl_live_operator_enforcement as live_operator_enforcement
import sprawl_live_runtime_duty as live_runtime_duty
import sprawl_live_runtime_login as live_runtime_login
import sprawl_live_runtime_room as live_runtime_room
import sprawl_live_runtime_visibility as live_runtime_visibility
import sprawl_live_runtime_required_plugin as live_runtime_required_plugin
import sprawl_live_runtime_ghost as live_runtime_ghost
import sprawl_live_runtime_avatar as live_runtime_avatar
import sprawl_live_runtime_message as live_runtime_message
import sprawl_live_runtime_object as live_runtime_object
import sprawl_live_runtime_artifact as live_runtime_artifact
import sprawl_live_runtime_subscription as live_runtime_subscription
import sprawl_live_runtime_commerce as live_runtime_commerce
import sprawl_live_runtime_constraint as live_runtime_constraint
import sprawl_live_plugin_code_share as live_plugin_code_share
import sprawl_live_light_client_packaging as live_light_client_packaging
import sprawl_live_plugin_surface as live_plugin_surface
import sprawl_live_plugin_succession as live_plugin_succession
import sprawl_live_plugin_priority as live_plugin_priority
import sprawl_live_movement_request as live_movement_request
import sprawl_live_translation as live_translation
import sprawl_live_client_language as live_client_language
import sprawl_live_plugin_definition as live_plugin_definition
import sprawl_live_plugin_may as live_plugin_may
import sprawl_live_plugin_item_class as live_plugin_item_class
import sprawl_live_plugin_item_addition as live_plugin_item_addition
import sprawl_live_plugin_promotion as live_plugin_promotion
import sprawl_live_plugin_manifest as live_plugin_manifest
import sprawl_live_plugin_agent_first as live_plugin_agent_first
import sprawl_live_plugin_reference as live_plugin_reference
import sprawl_live_plugin_transport as live_plugin_transport
import sprawl_live_plugin_decision as live_plugin_decision
import sprawl_live_plugin_practical as live_plugin_practical
import sprawl_live_plugin_topology_view as live_plugin_topology_view
import sprawl_live_plugin_bridge as live_plugin_bridge
import sprawl_live_plugin_envelope_shape as live_plugin_envelope_shape
import sprawl_live_plugin_surface_boundary as live_plugin_surface_boundary
import sprawl_live_plugin_permissions as live_plugin_permissions
import sprawl_live_plugin_subscribe_result as live_plugin_subscribe_result
import sprawl_live_plugin_signal_naming as live_plugin_signal_naming
import sprawl_live_plugin_unsubscribe as live_plugin_unsubscribe
import sprawl_live_plugin_inspect as live_plugin_inspect
import sprawl_live_plugin_action_execute as live_plugin_action_execute
import sprawl_live_plugin_event_ack as live_plugin_event_ack
import sprawl_live_plugin_signal_event as live_plugin_signal_event
import sprawl_live_plugin_host_disable as live_plugin_host_disable
import sprawl_live_plugin_host_revocation as live_plugin_host_revocation
import sprawl_live_plugin_host_termination as live_plugin_host_termination
import sprawl_live_plugin_host_error as live_plugin_host_error
import sprawl_live_plugin_host_deferral as live_plugin_host_deferral
import sprawl_live_plugin_host_summary as live_plugin_host_summary
import sprawl_live_plugin_action_table as live_plugin_action_table
import sprawl_live_plugin_action_shape as live_plugin_action_shape
import sprawl_live_plugin_delegation as live_plugin_delegation
import sprawl_live_plugin_client_op as live_plugin_client_op
import sprawl_live_plugin_signal_delivery as live_plugin_signal_delivery
import sprawl_live_plugin_network_fetch as live_plugin_network_fetch
import sprawl_live_plugin_file_action as live_plugin_file_action
import sprawl_live_plugin_artifact_list as live_plugin_artifact_list
import sprawl_live_plugin_sound_publish as live_plugin_sound_publish
import sprawl_live_plugin_datastream as live_plugin_datastream
import sprawl_live_plugin_global_message as live_plugin_global_message
import sprawl_live_plugin_signal_catalog as live_plugin_signal_catalog
import sprawl_live_stream_pull as live_stream_pull
import sprawl_live_stored_stream_pull as live_stored_stream_pull
import sprawl_live_stream_wire as live_stream_wire
import sprawl_live_scaffold_pose as live_scaffold_pose
import sprawl_live_scaffold_handoff as live_scaffold_handoff
import sprawl_live_scaffold_frame as live_scaffold_frame
import sprawl_live_scaffold_profile as live_scaffold_profile
import sprawl_live_scaffold_portal as live_scaffold_portal
import sprawl_live_scaffold_carrier as live_scaffold_carrier
import sprawl_live_scaffold_swap as live_scaffold_swap
import sprawl_live_scaffold_agent as live_scaffold_agent
import sprawl_live_scaffold_overlay as live_scaffold_overlay
import sprawl_live_scaffold_ghost as live_scaffold_ghost
import sprawl_live_scaffold_provenance as live_scaffold_provenance
import sprawl_live_scaffold_shell as live_scaffold_shell
import sprawl_live_scaffold_figure as live_scaffold_figure
import sprawl_live_scaffold_object as live_scaffold_object
import sprawl_live_scaffold_aperture as live_scaffold_aperture
import sprawl_live_scaffold_bind as live_scaffold_bind
import sprawl_live_scaffold_cache as live_scaffold_cache
import sprawl_live_scaffold_stage as live_scaffold_stage
import sprawl_live_scaffold_conditioning as live_scaffold_conditioning
import sprawl_live_scaffold_label as live_scaffold_label
import sprawl_live_scaffold_layout as live_scaffold_layout
import sprawl_live_scaffold_flow as live_scaffold_flow
import sprawl_live_scaffold_smelt as live_scaffold_smelt
import sprawl_live_object_stream as live_object_stream
import sprawl_live_stream_rule as live_stream_rule
import sprawl_live_stream_tick as live_stream_tick
import sprawl_live_stream_write as live_stream_write
import sprawl_live_stream_delivery as live_stream_delivery
import sprawl_live_stream_sight as live_stream_sight
import sprawl_live_stream_grant as live_stream_grant
import sprawl_live_stream_reach as live_stream_reach
import sprawl_live_stream_reader as live_stream_reader
import sprawl_live_stream_wall as live_stream_wall
import sprawl_live_stream_view as live_stream_view
import sprawl_live_stream_neighbor as live_stream_neighbor
import sprawl_live_stream_fanout as live_stream_fanout
import sprawl_live_stream_guess as live_stream_guess
import sprawl_live_stream_paint as live_stream_paint
import sprawl_live_stream_stop as live_stream_stop
import sprawl_live_stream_act as live_stream_act
import sprawl_live_attachments as attachments
import sprawl_live_item_container as item_container
import sprawl_live_item_event as item_event
import sprawl_live_item_governance as item_governance
import sprawl_live_item_location as item_location
import sprawl_live_item_stack as item_stack
import sprawl_live_item_wrap as item_wrap
import sprawl_live_wrapped_action as live_wrapped_action
import sprawl_live_parcel_face as live_parcel_face
import sprawl_live_room_interior as live_room_interior
import sprawl_live_stream_fidelity as live_stream_fidelity
import sprawl_live_sound_reach as live_sound_reach
import sprawl_live_escrow as escrow
import sprawl_live_lease as lease
import sprawl_live_lineage as lineage
import sprawl_live_provenance_root as provenance_root
import sprawl_live_offer as offer
import sprawl_live_ownership as ownership
import sprawl_seen_fee as seen_fee
import sprawl_seen_rent as seen_rent
import sprawl_seen_ad as seen_ad
import sprawl_live_possession as possession
import sprawl_live_control_grant as control_grant
import sprawl_live_custody as custody
import sprawl_live_owner_recall as owner_recall
import sprawl_live_parcels as parcels
import sprawl_live_trade as trade
from sprawl_live_inventory import LiveInventory


LIVE_TABLES = (
    "live_parcel",
    "live_parcel_cell",
    "live_main_parcel",
    "live_parcel_permission",
    "live_parcel_access",
    "live_parcel_audio",
    "live_teleport",
    "live_teleport_card",
    "live_reshape",
    "live_public_entry",
    "live_wall_segment",
    "live_object_node",
    "live_parcel_delete",
    "live_owner_pickup",
    "live_foreign_return",
    "live_rental_end_objects",
    "live_access_change",
    "live_parcel_reshape",
    "live_room_under_rental",
    "live_walls_for_rent",
    "live_parcel_boundary_edit",
    "live_room_authoring",
    "live_room_membership",
    "live_boundary_crossing",
    "live_portal_pair",
    "live_group",
    "live_group_membership",
    "live_group_role",
    "live_role_permission",
    "live_plugin_policy",
    "live_authoring_grant",
    "live_request",
    "live_request_effect",
    "live_request_stream",
    "live_movement_state",
    "live_move_intent",
    "live_room_resolution",
    "live_movement_event",
    "live_portal_traversal",
    "live_scene_envelope",
    "live_scene_card",
    "live_authoritative_state",
    "live_ghost_state",
    "live_hard_telemetry",
    "live_soft_telemetry",
    "live_affordance",
    "live_delta_envelope",
    "live_reconciliation",
    "live_ghost_freshness",
    "live_render_boundary",
    "live_relay_carry",
    "live_latency_tier",
    "live_common_envelope",
    "live_message_kind",
    "live_auth_proof",
    "live_room_envelope",
    "live_direct_envelope",
    "live_lock_envelope",
    "live_opaque_body",
    "live_envelope_delta",
    "live_relay_privacy",
    "live_relay_service",
    "live_relay_session",
    "live_relay_receipt",
    "live_relay_outer",
    "live_relay_transport",
    "live_node_relay_mode",
    "live_relay_lease",
    "live_private_key_rule",
    "live_key_class",
    "live_key_record",
    "live_algorithm_agility",
    "live_key_registration",
    "live_login_challenge",
    "live_key_rotation",
    "live_local_key_storage",
    "live_authority_bootstrap",
    "live_registry_key_storage",
    "live_node_key_verification",
    "live_signed_flow_fields",
    "live_node_registry",
    "live_network_group_registry",
    "live_object_registry",
    "live_commerce_registry",
    "live_storage_split",
    "live_home_layout",
    "live_node_config",
    "live_listing_eligibility",
    "live_identity_storage_class",
    "live_registry_independence",
    "live_identity_registry",
    "live_canonical_name",
    "live_reserved_name",
    "live_surname_overlay",
    "live_display_label",
    "live_badge_display",
    "live_name_registration",
    "live_canonical_identity_record",
    "live_surname_catalog_entry",
    "live_registry_boundary",
    "live_retention_minimization",
    "live_ip_retention",
    "live_retention_log",
    "live_client_role",
    "live_presence_gate",
    "live_feature_manifest",
    "live_client_context",
    "live_streaming_boundary",
    "live_relay_access",
    "live_presence_heartbeat",
    "live_light_client_role",
    "live_subscription_gate",
    "live_plugin_install",
    "live_client_storage",
    "live_inbox_collect",
    "live_private_transport",
    "live_plugin_boundary",
    "live_plugin_sandbox_rule",
    "live_plugin_trust",
    "live_plugin_signal_subscribe",
    "live_plugin_signal_privacy",
    "live_plugin_host_context",
    "live_plugin_host_action",
    "live_plugin_local_storage",
    "live_plugin_lifecycle",
    "live_plugin_envelope",
    "live_plugin_intercom",
    "live_capability_badge",
    "live_bouncer_decision",
    "live_bouncer_contract",
    "live_bouncer_storage",
    "live_bouncer_flow",
    "live_bouncer_lifecycle",
    "live_bouncer_acceptance",
    "live_inventory_type",
    "live_inventory_stamp",
    "live_inventory_copy",
    "live_inventory_header",
    "live_inventory_read",
    "live_inventory_edit",
    "live_inventory_document",
    "live_inventory_type_gate",
    "live_item_created",
    "live_item_lifecycle",
    "live_location_change",
    "live_node_spawn",
    "live_node_return",
    "live_container_place",
    "live_container_remove",
    "live_container_moved",
    "live_container_destroyed",
    "live_stack_split",
    "live_stack_merge",
    "live_item_suspend",
    "live_item_quarantine",
    "live_item_clear",
    "live_item_destroy",
    "live_inventory_home",
    "live_vault_role",
    "live_vault_class",
    "live_inventory_home_ref",
    "live_vault_handoff",
    "live_vault_delivery",
    "live_vault_migration",
    "live_vault_provider",
    "live_vault_failure",
    "live_vault_payload",
    "live_vault_topology",
    "live_persistence_trinity",
    "live_vault_nonloss",
    "live_local_frame",
    "live_node_footprint",
    "live_node_edge",
    "live_chat_binding",
    "live_avatar_collision",
    "live_home_destination",
    "live_movement_cap",
    "live_presence_consensus",
    "live_portal_shape",
    "live_portal_limits",
    "live_portal_asset",
    "live_map_visibility",
    "live_zone_overlay",
    "live_alh_role",
    "live_alh_manifest",
    "live_alh_layers",
    "live_alh_identity",
    "live_alh_signature",
    "live_alh_input_scope",
    "live_alh_fallback",
    "live_alh_budget",
    "live_alh_decision",
    "live_alh_audit",
    "live_alh_revocation",
    "live_alh_privacy",
    "live_alh_portability",
    "live_shard_cost_origin",
    "live_skeleton_forbidden",
    "live_skeleton_intent",
    "live_static_inspection",
    "live_live_benchmark",
    "live_benchmark_cache",
    "live_render_decision",
    "live_local_render_policy",
    "live_room_prediction",
    "live_benchmark_threat",
    "live_benchmark_isolation",
    "live_shard_economy",
    "live_shard_open",
    "live_skeleton_core",
    "live_skeleton_goal",
    "live_skeleton_plugin_boundary",
    "live_skeleton_move_ops",
    "live_skeleton_move_validation",
    "live_skeleton_determinism",
    "live_skeleton_room_authoring",
    "live_skeleton_topology",
    "live_skeleton_portal",
    "live_skeleton_portal_result",
    "live_skeleton_scene",
    "live_skeleton_commands",
    "live_skeleton_acceptance",
    "live_speech_position",
    "live_speech_enforcement",
    "live_speech_ideology",
    "live_speech_sovereignty",
    "live_speech_participation",
    "live_speech_jurisdiction",
    "live_operator_standing",
    "live_badge_operator",
    "live_badge_holder",
    "live_local_decoration",
    "live_presentation_spoof",
    "live_staff_entry",
    "live_operator_enforcement",
    "live_runtime_duty",
    "live_runtime_login",
    "live_runtime_room",
    "live_runtime_visibility",
    "live_runtime_required_plugin",
    "live_runtime_ghost",
    "live_runtime_avatar",
    "live_runtime_message",
    "live_runtime_object",
    "live_runtime_artifact",
    "live_runtime_subscription",
    "live_runtime_commerce",
    "live_runtime_constraint",
    "live_plugin_code_share",
    "live_light_client_packaging",
    "live_plugin_surface",
    "live_plugin_succession",
    "live_plugin_priority",
    "live_movement_request",
    "live_translation",
    "live_client_language",
    "live_plugin_definition",
    "live_plugin_may",
    "live_plugin_item_class",
    "live_plugin_item_addition",
    "live_plugin_promotion",
    "live_plugin_manifest",
    "live_plugin_agent_first",
    "live_plugin_reference",
    "live_plugin_transport",
    "live_plugin_decision",
    "live_plugin_practical",
    "live_plugin_topology_view",
    "live_plugin_bridge",
    "live_plugin_envelope_shape",
    "live_plugin_surface_boundary",
    "live_plugin_permissions",
    "live_plugin_subscribe_result",
    "live_plugin_signal_naming",
    "live_plugin_unsubscribe",
    "live_plugin_inspect",
    "live_plugin_action_execute",
    "live_plugin_event_ack",
    "live_plugin_signal_event",
    "live_plugin_host_disable",
    "live_plugin_host_revocation",
    "live_plugin_host_termination",
    "live_plugin_host_error",
    "live_plugin_host_deferral",
    "live_plugin_host_summary",
    "live_plugin_action_table",
    "live_plugin_action_shape",
    "live_plugin_delegation",
    "live_plugin_client_op",
    "live_plugin_signal_delivery",
    "live_plugin_network_fetch",
    "live_plugin_file_action",
    "live_plugin_artifact_list",
    "live_plugin_sound_publish",
    "live_plugin_datastream",
    "live_plugin_global_message",
    "live_plugin_signal_catalog",
    "live_stream_pull",
    "live_stored_stream_pull",
    "live_stream_wire",
    "live_scaffold_pose",
    "live_scaffold_handoff",
    "live_scaffold_frame",
    "live_scaffold_profile",
    "live_scaffold_portal",
    "live_scaffold_carrier",
    "live_scaffold_swap",
    "live_scaffold_agent",
    "live_scaffold_overlay",
    "live_scaffold_ghost",
    "live_scaffold_provenance",
    "live_scaffold_shell",
    "live_scaffold_figure",
    "live_scaffold_object",
    "live_scaffold_aperture",
    "live_scaffold_bind",
    "live_scaffold_cache",
    "live_scaffold_stage",
    "live_scaffold_conditioning",
    "live_scaffold_label",
    "live_scaffold_layout",
    "live_scaffold_flow",
    "live_scaffold_smelt",
    "live_object_stream_body",
    "live_stream_rule",
    "live_stream_tick",
    "live_stream_write",
    "live_stream_delivery",
    "live_stream_sight",
    "live_stream_grant",
    "live_stream_reach",
    "live_stream_reader",
    "live_stream_wall",
    "live_stream_view",
    "live_stream_neighbor",
    "live_stream_fanout",
    "live_stream_guess",
    "live_stream_paint",
    "live_stream_stop",
    "live_stream_act",
    "live_item_definition",
    "live_item_instance",
    "live_attached_good",
    "live_attachment",
    "live_attachment_binding",
    "live_attachment_group",
    "live_license",
    "live_provenance_event",
    "live_lineage_edge",
    "live_provenance_root",
    "live_listing",
    "live_offer",
    "live_escrow",
    "live_lease",
    "live_ownership",
    "seen_fee_signature",
    "seen_rent_signature",
    "seen_ad_signature",
    "live_possession",
    "live_control_grant",
    "live_custody",
    "live_owner_recall",
    "live_item_container",
    "live_item_event",
    "live_item_governance",
    "live_item_location",
    "live_item_stack",
    "live_item_wrap",
    "live_wrapped_action",
    "live_parcel_face",
    "live_room_interior",
    "live_stream_fidelity",
    "live_sound_reach",
)


def ensure_live_records(conn: sqlite3.Connection) -> None:
    """Create the live tables and no commerce table."""
    parcels.ensure_schema(conn)
    main_parcel.ensure_schema(conn)
    parcel_permission.ensure_schema(conn)
    parcel_access.ensure_schema(conn)
    parcel_audio.ensure_schema(conn)
    teleport.ensure_schema(conn)
    teleport_card.ensure_schema(conn)
    reshape.ensure_schema(conn)
    public_entry.ensure_schema(conn)
    wall_segment.ensure_schema(conn)
    object_node.ensure_schema(conn)
    parcel_delete.ensure_schema(conn)
    owner_pickup.ensure_schema(conn)
    foreign_return.ensure_schema(conn)
    rental_end_objects.ensure_schema(conn)
    access_change.ensure_schema(conn)
    parcel_reshape.ensure_schema(conn)
    room_under_rental.ensure_schema(conn)
    walls_for_rent.ensure_schema(conn)
    parcel_boundary_edit.ensure_schema(conn)
    room_authoring.ensure_schema(conn)
    room_membership.ensure_schema(conn)
    boundary_crossing.ensure_schema(conn)
    portal_pair.ensure_schema(conn)
    groups.ensure_schema(conn)
    group_membership.ensure_schema(conn)
    group_role.ensure_schema(conn)
    role_permission.ensure_schema(conn)
    plugin_policy.ensure_schema(conn)
    authoring_grant.ensure_schema(conn)
    consent_request.ensure_schema(conn)
    request_effect.ensure_schema(conn)
    request_stream.ensure_schema(conn)
    movement_state.ensure_schema(conn)
    move_intent.ensure_schema(conn)
    room_resolution.ensure_schema(conn)
    movement_event.ensure_schema(conn)
    portal_traversal.ensure_schema(conn)
    scene_envelope.ensure_schema(conn)
    scene_card.ensure_schema(conn)
    authoritative_state.ensure_schema(conn)
    ghost_state.ensure_schema(conn)
    hard_telemetry.ensure_schema(conn)
    soft_telemetry.ensure_schema(conn)
    live_affordance.ensure_schema(conn)
    delta_envelope.ensure_schema(conn)
    reconciliation.ensure_schema(conn)
    ghost_freshness.ensure_schema(conn)
    render_boundary.ensure_schema(conn)
    relay_carry.ensure_schema(conn)
    latency_tier.ensure_schema(conn)
    common_envelope.ensure_schema(conn)
    live_message_kind.ensure_schema(conn)
    live_auth_proof.ensure_schema(conn)
    live_room_envelope.ensure_schema(conn)
    live_direct_envelope.ensure_schema(conn)
    live_lock_envelope.ensure_schema(conn)
    live_opaque_body.ensure_schema(conn)
    live_envelope_delta.ensure_schema(conn)
    live_relay_privacy.ensure_schema(conn)
    live_relay_service.ensure_schema(conn)
    live_relay_session.ensure_schema(conn)
    live_relay_receipt.ensure_schema(conn)
    live_relay_outer.ensure_schema(conn)
    live_relay_transport.ensure_schema(conn)
    live_node_relay_mode.ensure_schema(conn)
    live_relay_lease.ensure_schema(conn)
    live_private_key_rule.ensure_schema(conn)
    live_key_class.ensure_schema(conn)
    live_key_record.ensure_schema(conn)
    live_algorithm_agility.ensure_schema(conn)
    live_key_registration.ensure_schema(conn)
    live_login_challenge.ensure_schema(conn)
    live_key_rotation.ensure_schema(conn)
    live_local_key_storage.ensure_schema(conn)
    live_authority_bootstrap.ensure_schema(conn)
    live_registry_key_storage.ensure_schema(conn)
    live_node_key_verification.ensure_schema(conn)
    live_signed_flow_fields.ensure_schema(conn)
    live_node_registry.ensure_schema(conn)
    live_network_group_registry.ensure_schema(conn)
    live_object_registry.ensure_schema(conn)
    live_commerce_registry.ensure_schema(conn)
    live_storage_split.ensure_schema(conn)
    live_home_layout.ensure_schema(conn)
    live_node_config.ensure_schema(conn)
    live_listing_eligibility.ensure_schema(conn)
    live_identity_storage_class.ensure_schema(conn)
    live_registry_independence.ensure_schema(conn)
    live_identity_registry.ensure_schema(conn)
    live_canonical_name.ensure_schema(conn)
    live_reserved_name.ensure_schema(conn)
    live_surname_overlay.ensure_schema(conn)
    live_display_label.ensure_schema(conn)
    live_badge_display.ensure_schema(conn)
    live_name_registration.ensure_schema(conn)
    live_canonical_identity_record.ensure_schema(conn)
    live_surname_catalog_entry.ensure_schema(conn)
    live_registry_boundary.ensure_schema(conn)
    live_retention_minimization.ensure_schema(conn)
    live_ip_retention.ensure_schema(conn)
    live_retention_log.ensure_schema(conn)
    live_client_role.ensure_schema(conn)
    live_presence_gate.ensure_schema(conn)
    live_feature_manifest.ensure_schema(conn)
    live_client_context.ensure_schema(conn)
    live_streaming_boundary.ensure_schema(conn)
    live_relay_access.ensure_schema(conn)
    live_presence_heartbeat.ensure_schema(conn)
    live_light_client_role.ensure_schema(conn)
    live_subscription_gate.ensure_schema(conn)
    live_plugin_install.ensure_schema(conn)
    live_client_storage.ensure_schema(conn)
    live_inbox_collect.ensure_schema(conn)
    live_private_transport.ensure_schema(conn)
    live_plugin_boundary.ensure_schema(conn)
    live_plugin_sandbox_rule.ensure_schema(conn)
    live_plugin_trust.ensure_schema(conn)
    live_plugin_signal_subscribe.ensure_schema(conn)
    live_plugin_signal_privacy.ensure_schema(conn)
    live_plugin_host_context.ensure_schema(conn)
    live_plugin_host_action.ensure_schema(conn)
    live_plugin_local_storage.ensure_schema(conn)
    live_plugin_lifecycle.ensure_schema(conn)
    live_plugin_envelope.ensure_schema(conn)
    live_plugin_intercom.ensure_schema(conn)
    live_capability_badge.ensure_schema(conn)
    live_bouncer_decision.ensure_schema(conn)
    live_bouncer_contract.ensure_schema(conn)
    live_bouncer_storage.ensure_schema(conn)
    live_bouncer_flow.ensure_schema(conn)
    live_bouncer_lifecycle.ensure_schema(conn)
    live_bouncer_acceptance.ensure_schema(conn)
    live_inventory_type.ensure_schema(conn)
    live_inventory_stamp.ensure_schema(conn)
    live_inventory_copy.ensure_schema(conn)
    live_inventory_header.ensure_schema(conn)
    live_inventory_read.ensure_schema(conn)
    live_inventory_edit.ensure_schema(conn)
    live_inventory_document.ensure_schema(conn)
    live_inventory_type_gate.ensure_schema(conn)
    live_item_create.ensure_schema(conn)
    live_item_lifecycle.ensure_schema(conn)
    live_location_change.ensure_schema(conn)
    live_node_spawn.ensure_schema(conn)
    live_node_return.ensure_schema(conn)
    live_container_place.ensure_schema(conn)
    live_container_remove.ensure_schema(conn)
    live_container_moved.ensure_schema(conn)
    live_container_destroyed.ensure_schema(conn)
    live_stack_split.ensure_schema(conn)
    live_stack_merge.ensure_schema(conn)
    live_item_suspend.ensure_schema(conn)
    live_item_quarantine.ensure_schema(conn)
    live_item_clear.ensure_schema(conn)
    live_item_destroy.ensure_schema(conn)
    live_inventory_home.ensure_schema(conn)
    live_vault_role.ensure_schema(conn)
    live_vault_class.ensure_schema(conn)
    live_inventory_home_ref.ensure_schema(conn)
    live_vault_handoff.ensure_schema(conn)
    live_vault_delivery.ensure_schema(conn)
    live_vault_migration.ensure_schema(conn)
    live_vault_provider.ensure_schema(conn)
    live_vault_failure.ensure_schema(conn)
    live_vault_payload.ensure_schema(conn)
    live_vault_topology.ensure_schema(conn)
    live_persistence_trinity.ensure_schema(conn)
    live_vault_nonloss.ensure_schema(conn)
    live_local_frame.ensure_schema(conn)
    live_node_footprint.ensure_schema(conn)
    live_node_edge.ensure_schema(conn)
    live_chat_binding.ensure_schema(conn)
    live_avatar_collision.ensure_schema(conn)
    live_home_destination.ensure_schema(conn)
    live_movement_cap.ensure_schema(conn)
    live_presence_consensus.ensure_schema(conn)
    live_portal_shape.ensure_schema(conn)
    live_portal_limits.ensure_schema(conn)
    live_portal_asset.ensure_schema(conn)
    live_map_visibility.ensure_schema(conn)
    live_zone_overlay.ensure_schema(conn)
    live_alh_role.ensure_schema(conn)
    live_alh_manifest.ensure_schema(conn)
    live_alh_layers.ensure_schema(conn)
    live_alh_identity.ensure_schema(conn)
    live_alh_signature.ensure_schema(conn)
    live_alh_input_scope.ensure_schema(conn)
    live_alh_fallback.ensure_schema(conn)
    live_alh_budget.ensure_schema(conn)
    live_alh_decision.ensure_schema(conn)
    live_alh_audit.ensure_schema(conn)
    live_alh_revocation.ensure_schema(conn)
    live_alh_privacy.ensure_schema(conn)
    live_alh_portability.ensure_schema(conn)
    live_shard_cost_origin.ensure_schema(conn)
    live_skeleton_forbidden.ensure_schema(conn)
    live_skeleton_intent.ensure_schema(conn)
    live_static_inspection.ensure_schema(conn)
    live_live_benchmark.ensure_schema(conn)
    live_benchmark_cache.ensure_schema(conn)
    live_render_decision.ensure_schema(conn)
    live_local_render_policy.ensure_schema(conn)
    live_room_prediction.ensure_schema(conn)
    live_benchmark_threat.ensure_schema(conn)
    live_benchmark_isolation.ensure_schema(conn)
    live_shard_economy.ensure_schema(conn)
    live_shard_open.ensure_schema(conn)
    live_skeleton_core.ensure_schema(conn)
    live_skeleton_goal.ensure_schema(conn)
    live_skeleton_plugin_boundary.ensure_schema(conn)
    live_skeleton_move_ops.ensure_schema(conn)
    live_skeleton_move_validation.ensure_schema(conn)
    live_skeleton_determinism.ensure_schema(conn)
    live_skeleton_room_authoring.ensure_schema(conn)
    live_skeleton_topology.ensure_schema(conn)
    live_skeleton_portal.ensure_schema(conn)
    live_skeleton_portal_result.ensure_schema(conn)
    live_skeleton_scene.ensure_schema(conn)
    live_skeleton_commands.ensure_schema(conn)
    live_skeleton_acceptance.ensure_schema(conn)
    live_speech_position.ensure_schema(conn)
    live_speech_enforcement.ensure_schema(conn)
    live_speech_ideology.ensure_schema(conn)
    live_speech_sovereignty.ensure_schema(conn)
    live_speech_participation.ensure_schema(conn)
    live_speech_jurisdiction.ensure_schema(conn)
    live_operator_standing.ensure_schema(conn)
    live_badge_operator.ensure_schema(conn)
    live_badge_holder.ensure_schema(conn)
    live_local_decoration.ensure_schema(conn)
    live_presentation_spoof.ensure_schema(conn)
    live_staff_entry.ensure_schema(conn)
    live_operator_enforcement.ensure_schema(conn)
    live_runtime_duty.ensure_schema(conn)
    live_runtime_login.ensure_schema(conn)
    live_runtime_room.ensure_schema(conn)
    live_runtime_visibility.ensure_schema(conn)
    live_runtime_required_plugin.ensure_schema(conn)
    live_runtime_ghost.ensure_schema(conn)
    live_runtime_avatar.ensure_schema(conn)
    live_runtime_message.ensure_schema(conn)
    live_runtime_object.ensure_schema(conn)
    live_runtime_artifact.ensure_schema(conn)
    live_runtime_subscription.ensure_schema(conn)
    live_runtime_commerce.ensure_schema(conn)
    live_runtime_constraint.ensure_schema(conn)
    live_plugin_code_share.ensure_schema(conn)
    live_light_client_packaging.ensure_schema(conn)
    live_plugin_surface.ensure_schema(conn)
    live_plugin_succession.ensure_schema(conn)
    live_plugin_priority.ensure_schema(conn)
    live_movement_request.ensure_schema(conn)
    live_translation.ensure_schema(conn)
    live_client_language.ensure_schema(conn)
    live_plugin_definition.ensure_schema(conn)
    live_plugin_may.ensure_schema(conn)
    live_plugin_item_class.ensure_schema(conn)
    live_plugin_item_addition.ensure_schema(conn)
    live_plugin_promotion.ensure_schema(conn)
    live_plugin_manifest.ensure_schema(conn)
    live_plugin_agent_first.ensure_schema(conn)
    live_plugin_reference.ensure_schema(conn)
    live_plugin_transport.ensure_schema(conn)
    live_plugin_decision.ensure_schema(conn)
    live_plugin_practical.ensure_schema(conn)
    live_plugin_topology_view.ensure_schema(conn)
    live_plugin_bridge.ensure_schema(conn)
    live_plugin_envelope_shape.ensure_schema(conn)
    live_plugin_surface_boundary.ensure_schema(conn)
    live_plugin_permissions.ensure_schema(conn)
    live_plugin_subscribe_result.ensure_schema(conn)
    live_plugin_signal_naming.ensure_schema(conn)
    live_plugin_unsubscribe.ensure_schema(conn)
    live_plugin_inspect.ensure_schema(conn)
    live_plugin_action_execute.ensure_schema(conn)
    live_plugin_event_ack.ensure_schema(conn)
    live_plugin_signal_event.ensure_schema(conn)
    live_plugin_host_disable.ensure_schema(conn)
    live_plugin_host_revocation.ensure_schema(conn)
    live_plugin_host_termination.ensure_schema(conn)
    live_plugin_host_error.ensure_schema(conn)
    live_plugin_host_deferral.ensure_schema(conn)
    live_plugin_host_summary.ensure_schema(conn)
    live_plugin_action_table.ensure_schema(conn)
    live_plugin_action_shape.ensure_schema(conn)
    live_plugin_delegation.ensure_schema(conn)
    live_plugin_client_op.ensure_schema(conn)
    live_plugin_signal_delivery.ensure_schema(conn)
    live_plugin_network_fetch.ensure_schema(conn)
    live_plugin_file_action.ensure_schema(conn)
    live_plugin_artifact_list.ensure_schema(conn)
    live_plugin_sound_publish.ensure_schema(conn)
    live_plugin_datastream.ensure_schema(conn)
    live_plugin_global_message.ensure_schema(conn)
    live_plugin_signal_catalog.ensure_schema(conn)
    live_stream_pull.ensure_schema(conn)
    live_stored_stream_pull.ensure_schema(conn)
    live_stream_wire.ensure_schema(conn)
    live_scaffold_pose.ensure_schema(conn)
    live_scaffold_handoff.ensure_schema(conn)
    live_scaffold_frame.ensure_schema(conn)
    live_scaffold_profile.ensure_schema(conn)
    live_scaffold_portal.ensure_schema(conn)
    live_scaffold_carrier.ensure_schema(conn)
    live_scaffold_swap.ensure_schema(conn)
    live_scaffold_agent.ensure_schema(conn)
    live_scaffold_overlay.ensure_schema(conn)
    live_scaffold_ghost.ensure_schema(conn)
    live_scaffold_provenance.ensure_schema(conn)
    live_scaffold_shell.ensure_schema(conn)
    live_scaffold_figure.ensure_schema(conn)
    live_scaffold_object.ensure_schema(conn)
    live_scaffold_aperture.ensure_schema(conn)
    live_scaffold_bind.ensure_schema(conn)
    live_scaffold_cache.ensure_schema(conn)
    live_scaffold_stage.ensure_schema(conn)
    live_scaffold_conditioning.ensure_schema(conn)
    live_scaffold_label.ensure_schema(conn)
    live_scaffold_layout.ensure_schema(conn)
    live_scaffold_flow.ensure_schema(conn)
    live_scaffold_smelt.ensure_schema(conn)
    live_object_stream.ensure_schema(conn)
    live_stream_rule.ensure_schema(conn)
    live_stream_tick.ensure_schema(conn)
    live_stream_write.ensure_schema(conn)
    live_stream_delivery.ensure_schema(conn)
    live_stream_sight.ensure_schema(conn)
    live_stream_grant.ensure_schema(conn)
    live_stream_reach.ensure_schema(conn)
    live_stream_reader.ensure_schema(conn)
    live_stream_wall.ensure_schema(conn)
    live_stream_view.ensure_schema(conn)
    live_stream_neighbor.ensure_schema(conn)
    live_stream_fanout.ensure_schema(conn)
    live_stream_guess.ensure_schema(conn)
    live_stream_paint.ensure_schema(conn)
    live_stream_stop.ensure_schema(conn)
    live_stream_act.ensure_schema(conn)
    LiveInventory(conn).ensure_schema()
    attached_good.ensure_schema(conn)
    attachments.ensure_schema(conn)
    attachment_binding.ensure_schema(conn)
    attachment_group.ensure_schema(conn)
    licenses.ensure_schema(conn)
    lineage.ensure_schema(conn)
    provenance_root.ensure_schema(conn)
    trade.ensure_schema(conn)
    offer.ensure_schema(conn)
    escrow.ensure_schema(conn)
    lease.ensure_schema(conn)
    ownership.ensure_schema(conn)
    seen_fee.ensure_schema(conn)
    seen_rent.ensure_schema(conn)
    seen_ad.ensure_schema(conn)
    possession.ensure_schema(conn)
    control_grant.ensure_schema(conn)
    custody.ensure_schema(conn)
    owner_recall.ensure_schema(conn)
    item_container.ensure_schema(conn)
    item_event.ensure_schema(conn)
    item_governance.ensure_schema(conn)
    item_location.ensure_schema(conn)
    item_stack.ensure_schema(conn)
    item_wrap.ensure_schema(conn)
    live_wrapped_action.ensure_schema(conn)
    live_parcel_face.ensure_schema(conn)
    live_room_interior.ensure_schema(conn)
    live_stream_fidelity.ensure_schema(conn)
    live_sound_reach.ensure_schema(conn)


class LiveRecords:
    """One node database connection around the live stores."""

    def __init__(self, runtime: Any) -> None:
        self._runtime = runtime

    def _connect(self) -> sqlite3.Connection:
        return self._runtime._connect(self._runtime.paths.runtime_db)

    def _call(self, work):
        conn = self._connect()
        try:
            result = work(conn)
        except Exception:
            conn.rollback()
            raise
        conn.commit()
        return result

    def ensure(self) -> None:
        """Create the live tables on the node database."""

        def work(conn: sqlite3.Connection) -> None:
            ensure_live_records(conn)

        self._call(work)

    def seed_parcel(
        self,
        *,
        parcel_id: str,
        cells: list,
        minimum_plot_size: int,
        max_extent_x: int,
        max_extent_y: int,
        max_extent_z: int,
        holds_sol: bool = False,
        writes_balance: bool = False,
        routes_sol: bool = False,
    ) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            return parcels.seed_parcel(
                conn,
                parcel_id=parcel_id,
                cells=cells,
                minimum_plot_size=minimum_plot_size,
                max_extent_x=max_extent_x,
                max_extent_y=max_extent_y,
                max_extent_z=max_extent_z,
                holds_sol=holds_sol,
                writes_balance=writes_balance,
                routes_sol=routes_sol,
            )

        return self._call(work)

    def grow_parcel(
        self,
        *,
        parcel_id: str,
        added: list,
        blocking_walls: list,
        minimum_plot_size: int,
        max_extent_x: int,
        max_extent_y: int,
        max_extent_z: int,
        holds_sol: bool = False,
        writes_balance: bool = False,
        routes_sol: bool = False,
    ) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            return parcels.grow_parcel(
                conn,
                parcel_id=parcel_id,
                added=added,
                blocking_walls=blocking_walls,
                minimum_plot_size=minimum_plot_size,
                max_extent_x=max_extent_x,
                max_extent_y=max_extent_y,
                max_extent_z=max_extent_z,
                holds_sol=holds_sol,
                writes_balance=writes_balance,
                routes_sol=routes_sol,
            )

        return self._call(work)

    def parcel_membership(
        self,
        *,
        point: list,
        holds_sol: bool = False,
        writes_balance: bool = False,
        routes_sol: bool = False,
    ) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            return parcels.parcel_membership(
                conn,
                point=point,
                holds_sol=holds_sol,
                writes_balance=writes_balance,
                routes_sol=routes_sol,
            )

        return self._call(work)

    def add_definition(
        self,
        *,
        definition_id: str,
        name: str,
        definition_type: str,
        creator_ref: str,
        is_fungible: bool,
        definition_state: str,
        active_count: int,
        max_supply: int | None = None,
        forge_ref: str | None = None,
    ) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            store = LiveInventory(conn)
            store.ensure_schema()
            return store.add_definition(
                definition_id=definition_id,
                name=name,
                definition_type=definition_type,
                creator_ref=creator_ref,
                is_fungible=is_fungible,
                definition_state=definition_state,
                active_count=active_count,
                max_supply=max_supply,
                forge_ref=forge_ref,
            )

        return self._call(work)

    def change_definition_state(
        self,
        *,
        definition_id: str,
        to_state: str,
    ) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            store = LiveInventory(conn)
            store.ensure_schema()
            return store.change_definition_state(
                definition_id=definition_id,
                to_state=to_state,
            )

        return self._call(work)

    def add_instance(
        self,
        *,
        item_id: str,
        definition_id: str,
        owner_subject_id: str,
        possessor_subject_id: str,
        created_by_event_id: str,
        is_fungible: bool,
        quantity: int,
        location_type: str,
        location_ref: str,
    ) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            store = LiveInventory(conn)
            store.ensure_schema()
            return store.add_instance(
                item_id=item_id,
                definition_id=definition_id,
                owner_subject_id=owner_subject_id,
                possessor_subject_id=possessor_subject_id,
                created_by_event_id=created_by_event_id,
                is_fungible=is_fungible,
                quantity=quantity,
                location_type=location_type,
                location_ref=location_ref,
            )

        return self._call(work)

    def change_lifecycle(
        self,
        *,
        item_id: str,
        to_state: str,
        authorized: bool,
        is_fungible_changed: bool,
        ordinary_transfer: bool,
    ) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            store = LiveInventory(conn)
            store.ensure_schema()
            return store.change_lifecycle(
                item_id=item_id,
                to_state=to_state,
                authorized=authorized,
                is_fungible_changed=is_fungible_changed,
                ordinary_transfer=ordinary_transfer,
            )

        return self._call(work)

    def change_location(
        self,
        *,
        item_id: str,
        to_location_type: str,
        location_ref: str,
        actor_is_owner: bool,
    ) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            store = LiveInventory(conn)
            store.ensure_schema()
            return store.change_location(
                item_id=item_id,
                to_location_type=to_location_type,
                location_ref=location_ref,
                actor_is_owner=actor_is_owner,
            )

        return self._call(work)

    def attach(
        self,
        *,
        attachment_id: str,
        parent_asset_ref: str,
        parent_class: str,
        attached_good_id: str,
        attach_point: str,
        attached_at: str,
        local_position: str,
        local_rotation: str,
        local_scale: str,
        attachment_state: str,
    ) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            return attachments.attach(
                conn,
                attachment_id=attachment_id,
                parent_asset_ref=parent_asset_ref,
                parent_class=parent_class,
                attached_good_id=attached_good_id,
                attach_point=attach_point,
                attached_at=attached_at,
                local_position=local_position,
                local_rotation=local_rotation,
                local_scale=local_scale,
                attachment_state=attachment_state,
            )

        return self._call(work)

    def detach(self, *, attachment_id: str, binding_class: str) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            return attachments.detach(
                conn,
                attachment_id=attachment_id,
                binding_class=binding_class,
            )

        return self._call(work)

    def append_provenance_event(
        self,
        *,
        provenance_event_id: str,
        asset_class: str,
        asset_id: str,
        event_type: str,
        actor_subject_id: str,
        occurred_at: str,
        related_record_ref: str,
        computes_split: bool = False,
        rewrites_history: bool = False,
        destroyed: bool = False,
        history_kept: bool = True,
    ) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            return lineage.append_provenance_event(
                conn,
                provenance_event_id=provenance_event_id,
                asset_class=asset_class,
                asset_id=asset_id,
                event_type=event_type,
                actor_subject_id=actor_subject_id,
                occurred_at=occurred_at,
                related_record_ref=related_record_ref,
                computes_split=computes_split,
                rewrites_history=rewrites_history,
                destroyed=destroyed,
                history_kept=history_kept,
            )

        return self._call(work)

    def append_lineage_edge(
        self,
        *,
        lineage_edge_id: str,
        child_asset_id: str,
        parent_asset_id: str,
        edge_type: str,
        created_by_event_id: str,
        edge_state: str,
        computes_split: bool = False,
        rewrites_history: bool = False,
    ) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            return lineage.append_lineage_edge(
                conn,
                lineage_edge_id=lineage_edge_id,
                child_asset_id=child_asset_id,
                parent_asset_id=parent_asset_id,
                edge_type=edge_type,
                created_by_event_id=created_by_event_id,
                edge_state=edge_state,
                computes_split=computes_split,
                rewrites_history=rewrites_history,
            )

        return self._call(work)

    def query_asset(self, asset_id: str) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            return lineage.query_asset(conn, asset_id)

        return self._call(work)

    def store_provenance_root(
        self,
        *,
        asset_class: str,
        asset_id: str,
        root_event_id: str,
        root_type: str,
        destroyed: bool = False,
        root_kept: bool = True,
        computes_split: bool = False,
    ) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            return provenance_root.store_provenance_root(
                conn,
                asset_class=asset_class,
                asset_id=asset_id,
                root_event_id=root_event_id,
                root_type=root_type,
                destroyed=destroyed,
                root_kept=root_kept,
                computes_split=computes_split,
            )

        return self._call(work)

    def store_attached_good(
        self,
        *,
        attached_good_id: str,
        attached_good_type: str,
        issuer_subject_id: str,
        payload_ref: str,
        good_state: str,
        is_item_instance: bool = False,
        visible_only_when_attached: bool = False,
        holds_sol: bool = False,
        writes_balance: bool = False,
    ) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            return attached_good.store_attached_good(
                conn,
                attached_good_id=attached_good_id,
                attached_good_type=attached_good_type,
                issuer_subject_id=issuer_subject_id,
                payload_ref=payload_ref,
                good_state=good_state,
                is_item_instance=is_item_instance,
                visible_only_when_attached=visible_only_when_attached,
                holds_sol=holds_sol,
                writes_balance=writes_balance,
            )

        return self._call(work)

    def store_attachment_binding(
        self,
        *,
        attachment_id: str,
        binding_class: str,
        transfer_behavior: str,
        lock_authority: str,
        terms_accepted: bool,
        custody_active: bool,
        action: str,
        execute_before: bool,
        holds_sol: bool = False,
        writes_balance: bool = False,
    ) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            return attachment_binding.store_attachment_binding(
                conn,
                attachment_id=attachment_id,
                binding_class=binding_class,
                transfer_behavior=transfer_behavior,
                lock_authority=lock_authority,
                terms_accepted=terms_accepted,
                custody_active=custody_active,
                action=action,
                execute_before=execute_before,
                holds_sol=holds_sol,
                writes_balance=writes_balance,
            )

        return self._call(work)

    def store_attachment_group(
        self,
        *,
        attachment_group_id: str,
        group_type: str,
        group_state: str,
        member_ids: list[str],
        detach_scope: str,
        is_license: bool = False,
        is_item: bool = False,
        holds_sol: bool = False,
        writes_balance: bool = False,
    ) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            return attachment_group.store_attachment_group(
                conn,
                attachment_group_id=attachment_group_id,
                group_type=group_type,
                group_state=group_state,
                member_ids=member_ids,
                detach_scope=detach_scope,
                is_license=is_license,
                is_item=is_item,
                holds_sol=holds_sol,
                writes_balance=writes_balance,
            )

        return self._call(work)

    def store_license(
        self,
        *,
        license_id: str,
        attached_good_id: str,
        licensor_subject_id: str,
        licensee_subject_id: str,
        scopes: list[str],
        transfer_behavior: str,
        license_state: str,
        attached: bool,
        is_attachment: bool = False,
        is_control_grant: bool = False,
        is_ownership: bool = False,
        holds_sol: bool = False,
        writes_balance: bool = False,
    ) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            return licenses.store_license(
                conn,
                license_id=license_id,
                attached_good_id=attached_good_id,
                licensor_subject_id=licensor_subject_id,
                licensee_subject_id=licensee_subject_id,
                scopes=scopes,
                transfer_behavior=transfer_behavior,
                license_state=license_state,
                attached=attached,
                is_attachment=is_attachment,
                is_control_grant=is_control_grant,
                is_ownership=is_ownership,
                holds_sol=holds_sol,
                writes_balance=writes_balance,
            )

        return self._call(work)

    def store_main_parcel(
        self,
        *,
        node_id: str,
        parcels: list[dict[str, object]],
        action: str,
        holds_sol: bool = False,
        writes_balance: bool = False,
        routes_sol: bool = False,
    ) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            return main_parcel.store_main_parcel(
                conn,
                node_id=node_id,
                parcels=parcels,
                action=action,
                holds_sol=holds_sol,
                writes_balance=writes_balance,
                routes_sol=routes_sol,
            )

        return self._call(work)

    def store_parcel_permission(
        self,
        *,
        action: str,
        role_keys: object,
        direct_user_grant: bool = False,
        actor_is_owner: bool = False,
        actor_is_group_owner: bool = False,
        actor_is_node_owner: bool = False,
        has_room_edit: bool = False,
        has_group_admin: bool = False,
        holds_sol: bool = False,
        writes_balance: bool = False,
        routes_sol: bool = False,
    ) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            return parcel_permission.store_parcel_permission(
                conn,
                action=action,
                role_keys=role_keys,
                direct_user_grant=direct_user_grant,
                actor_is_owner=actor_is_owner,
                actor_is_group_owner=actor_is_group_owner,
                actor_is_node_owner=actor_is_node_owner,
                has_room_edit=has_room_edit,
                has_group_admin=has_group_admin,
                holds_sol=holds_sol,
                writes_balance=writes_balance,
                routes_sol=routes_sol,
            )

        return self._call(work)

    def store_parcel_access(
        self,
        *,
        user_id: str,
        whitelist: object,
        blacklist: object,
        staff_grant: bool = False,
        group_member: bool = False,
        holds_sol: bool = False,
        writes_balance: bool = False,
        routes_sol: bool = False,
    ) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            return parcel_access.store_parcel_access(
                conn,
                user_id=user_id,
                whitelist=whitelist,
                blacklist=blacklist,
                staff_grant=staff_grant,
                group_member=group_member,
                holds_sol=holds_sol,
                writes_balance=writes_balance,
                routes_sol=routes_sol,
            )

        return self._call(work)

    def store_parcel_audio(
        self,
        *,
        soundproofed: object,
        occupant: object,
        source: str,
        sound_stream_url: object = None,
        holds_sol: bool = False,
        writes_balance: bool = False,
        routes_sol: bool = False,
    ) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            return parcel_audio.store_parcel_audio(
                conn,
                soundproofed=soundproofed,
                occupant=occupant,
                source=source,
                sound_stream_url=sound_stream_url,
                holds_sol=holds_sol,
                writes_balance=writes_balance,
                routes_sol=routes_sol,
            )

        return self._call(work)

    def store_teleport(
        self,
        *,
        cells: object,
        point: object,
        access_checked: bool,
        user_admitted: bool,
        holds_sol: bool = False,
        writes_balance: bool = False,
        routes_sol: bool = False,
    ) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            return teleport.store_teleport(
                conn,
                cells=cells,
                point=point,
                access_checked=access_checked,
                user_admitted=user_admitted,
                holds_sol=holds_sol,
                writes_balance=writes_balance,
                routes_sol=routes_sol,
            )

        return self._call(work)

    def store_teleport_card(
        self,
        *,
        scope: str,
        scope_id: str,
        arrival_text: str | None = None,
        graphic: bytes | None = None,
        media_type: str | None = None,
        role_keys: list[str] | None = None,
        permissions: list[str] | None = None,
        direct_user_grant: bool = False,
        actor_is_owner: bool = False,
        actor_is_group_owner: bool = False,
        actor_is_node_owner: bool = False,
        has_room_edit: bool = False,
        has_group_admin: bool = False,
        holds_sol: bool = False,
        writes_balance: bool = False,
        routes_sol: bool = False,
        moves_landing: bool = False,
    ) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            return teleport_card.store_teleport_card(
                conn,
                scope=scope,
                scope_id=scope_id,
                arrival_text=arrival_text,
                graphic=graphic,
                media_type=media_type,
                role_keys=role_keys,
                permissions=permissions,
                direct_user_grant=direct_user_grant,
                actor_is_owner=actor_is_owner,
                actor_is_group_owner=actor_is_group_owner,
                actor_is_node_owner=actor_is_node_owner,
                has_room_edit=has_room_edit,
                has_group_admin=has_group_admin,
                holds_sol=holds_sol,
                writes_balance=writes_balance,
                routes_sol=routes_sol,
                moves_landing=moves_landing,
            )

        return self._call(work)

    def fetch_teleport_card(
        self,
        *,
        scope: str,
        scope_id: str,
        kind: str,
        phase: str,
        audience: str,
        fetch_text: bool = False,
        fetch_graphic: bool = False,
        approaching: bool = False,
        portal_id: str | None = None,
        holds_sol: bool = False,
        writes_balance: bool = False,
        routes_sol: bool = False,
        moves_landing: bool = False,
    ) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            return teleport_card.fetch_teleport_card(
                conn,
                scope=scope,
                scope_id=scope_id,
                kind=kind,
                phase=phase,
                audience=audience,
                fetch_text=fetch_text,
                fetch_graphic=fetch_graphic,
                approaching=approaching,
                portal_id=portal_id,
                holds_sol=holds_sol,
                writes_balance=writes_balance,
                routes_sol=routes_sol,
                moves_landing=moves_landing,
            )

        return self._call(work)

    def store_reshape(
        self,
        *,
        cells: object,
        teleport_point: object,
        holds_sol: bool = False,
        writes_balance: bool = False,
        routes_sol: bool = False,
    ) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            return reshape.store_reshape(
                conn,
                cells=cells,
                teleport_point=teleport_point,
                holds_sol=holds_sol,
                writes_balance=writes_balance,
                routes_sol=routes_sol,
            )

        return self._call(work)

    def store_public_entry(
        self,
        *,
        target: object,
        parcel_exists: bool,
        room_exists: bool,
        inside: bool,
        public: bool,
        accepts_arrivals: bool,
        handshake_ok: bool,
        title: str = "",
        node_claims_listed: bool = False,
        main_parcel_id: object = None,
        holds_sol: bool = False,
        writes_balance: bool = False,
        routes_sol: bool = False,
    ) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            return public_entry.store_public_entry(
                conn,
                target=target,
                parcel_exists=parcel_exists,
                room_exists=room_exists,
                inside=inside,
                public=public,
                accepts_arrivals=accepts_arrivals,
                handshake_ok=handshake_ok,
                title=title,
                node_claims_listed=node_claims_listed,
                main_parcel_id=main_parcel_id,
                holds_sol=holds_sol,
                writes_balance=writes_balance,
                routes_sol=routes_sol,
            )

        return self._call(work)

    def store_wall_segment(
        self,
        *,
        wall_id: str,
        parcel_id: str,
        cell_face: str,
        phantom: bool = False,
        visible: bool = False,
        sealed: bool = False,
        attachment_points: list[object] | None = None,
        attached_object_id: str | None = None,
        transparency: object = None,
        holds_sol: bool = False,
        writes_balance: bool = False,
        routes_sol: bool = False,
    ) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            return wall_segment.store_wall_segment(
                conn,
                wall_id=wall_id,
                parcel_id=parcel_id,
                cell_face=cell_face,
                phantom=phantom,
                visible=visible,
                sealed=sealed,
                attachment_points=attachment_points,
                attached_object_id=attached_object_id,
                transparency=transparency,
                holds_sol=holds_sol,
                writes_balance=writes_balance,
                routes_sol=routes_sol,
            )

        return self._call(work)

    def store_object_node(
        self,
        *,
        supports_objects: bool,
        vault_ready: bool,
        holds_sol: bool = False,
        writes_balance: bool = False,
        routes_sol: bool = False,
    ) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            return object_node.store_object_node(
                conn,
                supports_objects=supports_objects,
                vault_ready=vault_ready,
                holds_sol=holds_sol,
                writes_balance=writes_balance,
                routes_sol=routes_sol,
            )

        return self._call(work)

    def store_parcel_delete(
        self,
        *,
        object_count: int,
        holds_sol: bool = False,
        writes_balance: bool = False,
        routes_sol: bool = False,
    ) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            return parcel_delete.store_parcel_delete(
                conn,
                object_count=object_count,
                holds_sol=holds_sol,
                writes_balance=writes_balance,
                routes_sol=routes_sol,
            )

        return self._call(work)

    def store_owner_pickup(
        self,
        *,
        actor_owns: bool,
        object_kind: str,
        walls_locked: bool,
        holds_sol: bool = False,
        writes_balance: bool = False,
        routes_sol: bool = False,
    ) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            return owner_pickup.store_owner_pickup(
                conn,
                actor_owns=actor_owns,
                object_kind=object_kind,
                walls_locked=walls_locked,
                holds_sol=holds_sol,
                writes_balance=writes_balance,
                routes_sol=routes_sol,
            )

        return self._call(work)

    def store_foreign_return(
        self,
        *,
        has_return_key: bool,
        actor_is_group_owner: bool = False,
        has_room_edit: bool = False,
        actor_is_node_owner: bool = False,
        has_group_admin: bool = False,
        holds_sol: bool = False,
        writes_balance: bool = False,
        routes_sol: bool = False,
    ) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            return foreign_return.store_foreign_return(
                conn,
                has_return_key=has_return_key,
                actor_is_group_owner=actor_is_group_owner,
                has_room_edit=has_room_edit,
                actor_is_node_owner=actor_is_node_owner,
                has_group_admin=has_group_admin,
                holds_sol=holds_sol,
                writes_balance=writes_balance,
                routes_sol=routes_sol,
            )

        return self._call(work)

    def store_rental_end_objects(
        self,
        *,
        renter_id: str,
        objects: list,
        holds_sol: bool = False,
        writes_balance: bool = False,
        routes_sol: bool = False,
    ) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            return rental_end_objects.store_rental_end_objects(
                conn,
                renter_id=renter_id,
                objects=objects,
                holds_sol=holds_sol,
                writes_balance=writes_balance,
                routes_sol=routes_sol,
            )

        return self._call(work)

    def store_access_change(
        self,
        *,
        ejected_user_ids: list,
        parcel_owner_id: str,
        tenant_id: str,
        rental_active: bool,
        objects: list,
        vault_ready: bool,
        holds_sol: bool = False,
        writes_balance: bool = False,
        routes_sol: bool = False,
    ) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            return access_change.store_access_change(
                conn,
                ejected_user_ids=ejected_user_ids,
                parcel_owner_id=parcel_owner_id,
                tenant_id=tenant_id,
                rental_active=rental_active,
                objects=objects,
                vault_ready=vault_ready,
                holds_sol=holds_sol,
                writes_balance=writes_balance,
                routes_sol=routes_sol,
            )

        return self._call(work)

    def store_parcel_reshape(
        self,
        *,
        rental_active: bool,
        action: str,
        lamports: object = None,
        holds_sol: bool = False,
        writes_balance: bool = False,
        routes_sol: bool = False,
    ) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            return parcel_reshape.store_parcel_reshape(
                conn,
                rental_active=rental_active,
                action=action,
                lamports=lamports,
                holds_sol=holds_sol,
                writes_balance=writes_balance,
                routes_sol=routes_sol,
            )

        return self._call(work)

    def store_room_under_rental(
        self,
        *,
        rental_active: bool,
        rooms_named: list,
        room_id: str,
        action: str,
        actor: str,
        lamports: object = None,
        holds_sol: bool = False,
        writes_balance: bool = False,
        routes_sol: bool = False,
    ) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            return room_under_rental.store_room_under_rental(
                conn,
                rental_active=rental_active,
                rooms_named=rooms_named,
                room_id=room_id,
                action=action,
                actor=actor,
                lamports=lamports,
                holds_sol=holds_sol,
                writes_balance=writes_balance,
                routes_sol=routes_sol,
            )

        return self._call(work)

    def store_walls_for_rent(
        self,
        *,
        walls_locked: bool,
        rooms_named: list,
        action: str,
        field: str | None = None,
        lamports: object = None,
        holds_sol: bool = False,
        writes_balance: bool = False,
        routes_sol: bool = False,
    ) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            return walls_for_rent.store_walls_for_rent(
                conn,
                walls_locked=walls_locked,
                rooms_named=rooms_named,
                action=action,
                field=field,
                lamports=lamports,
                holds_sol=holds_sol,
                writes_balance=writes_balance,
                routes_sol=routes_sol,
            )

        return self._call(work)

    def store_parcel_boundary_edit(
        self,
        *,
        rental_active: bool,
        for_rent: bool,
        rooms_named: list,
        action: str,
        actor: str,
        lamports: object = None,
        holds_sol: bool = False,
        writes_balance: bool = False,
        routes_sol: bool = False,
    ) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            return parcel_boundary_edit.store_parcel_boundary_edit(
                conn,
                rental_active=rental_active,
                for_rent=for_rent,
                rooms_named=rooms_named,
                action=action,
                actor=actor,
                lamports=lamports,
                holds_sol=holds_sol,
                writes_balance=writes_balance,
                routes_sol=routes_sol,
            )

        return self._call(work)

    def store_room_authoring(
        self,
        *,
        rooms: list,
        holds_sol: bool = False,
        writes_balance: bool = False,
        routes_sol: bool = False,
    ) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            return room_authoring.store_room_authoring(
                conn,
                rooms=rooms,
                holds_sol=holds_sol,
                writes_balance=writes_balance,
                routes_sol=routes_sol,
            )

        return self._call(work)

    def store_room_membership(
        self,
        *,
        point: list,
        rooms: list,
        node_min: list,
        node_max: list,
        holds_sol: bool = False,
        writes_balance: bool = False,
        routes_sol: bool = False,
    ) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            return room_membership.store_room_membership(
                conn,
                point=point,
                rooms=rooms,
                node_min=node_min,
                node_max=node_max,
                holds_sol=holds_sol,
                writes_balance=writes_balance,
                routes_sol=routes_sol,
            )

        return self._call(work)

    def store_boundary_crossing(
        self,
        *,
        boundary_mode: str,
        portal_valid: bool = False,
        adjacency_only: bool = False,
        holds_sol: bool = False,
        writes_balance: bool = False,
        routes_sol: bool = False,
    ) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            return boundary_crossing.store_boundary_crossing(
                conn,
                boundary_mode=boundary_mode,
                portal_valid=portal_valid,
                adjacency_only=adjacency_only,
                holds_sol=holds_sol,
                writes_balance=writes_balance,
                routes_sol=routes_sol,
            )

        return self._call(work)

    def store_portal_pair(
        self,
        *,
        portal_id: str,
        source_placed: bool,
        destination_placed: bool,
        source_room_name: str,
        destination_room_name: str,
        shape: str,
        visual_state: str,
        traversal_state: str,
        viewer_has_access: bool,
        source_cooldown: int,
        destination_cooldown: int,
        source_capacity_mode: str,
        destination_capacity_mode: str,
        discoverability: str,
        source_label: str | None = None,
        destination_label: str | None = None,
        symmetry_mode: str = "matched",
        source_capacity_limit: int | None = None,
        destination_capacity_limit: int | None = None,
        traversing: bool = False,
        fee_due: bool = False,
        paid: bool = False,
        destination_available: bool = True,
        fail_state: str | None = None,
        source_node_id: str | None = None,
        destination_node_id: str | None = None,
        same_node_only: bool = False,
        holds_sol: bool = False,
        writes_balance: bool = False,
        routes_sol: bool = False,
    ) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            return portal_pair.store_portal_pair(
                conn,
                portal_id=portal_id,
                source_placed=source_placed,
                destination_placed=destination_placed,
                source_room_name=source_room_name,
                destination_room_name=destination_room_name,
                source_label=source_label,
                destination_label=destination_label,
                shape=shape,
                symmetry_mode=symmetry_mode,
                visual_state=visual_state,
                traversal_state=traversal_state,
                viewer_has_access=viewer_has_access,
                source_cooldown=source_cooldown,
                destination_cooldown=destination_cooldown,
                source_capacity_mode=source_capacity_mode,
                destination_capacity_mode=destination_capacity_mode,
                source_capacity_limit=source_capacity_limit,
                destination_capacity_limit=destination_capacity_limit,
                traversing=traversing,
                fee_due=fee_due,
                paid=paid,
                destination_available=destination_available,
                fail_state=fail_state,
                discoverability=discoverability,
                source_node_id=source_node_id,
                destination_node_id=destination_node_id,
                same_node_only=same_node_only,
                holds_sol=holds_sol,
                writes_balance=writes_balance,
                routes_sol=routes_sol,
            )

        return self._call(work)

    def store_group(
        self,
        *,
        group_id: str,
        group_key: str,
        group_scope: str,
        display_name: str,
        owner_identity_id: str,
        default_room_id: str,
        description: str = "",
        image_url: str = "",
        visibility: str = "",
        status: str = "",
        metadata: object = None,
        node_ids: list[str] | None = None,
        governing: bool = False,
        another_governing: bool = False,
        owner_default: bool = False,
        is_plugin: bool = False,
        social_kind: str | None = None,
        collects_fee: bool = False,
        holds_sol: bool = False,
        writes_balance: bool = False,
        routes_sol: bool = False,
    ) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            return groups.store_group(
                conn,
                group_id=group_id,
                group_key=group_key,
                group_scope=group_scope,
                display_name=display_name,
                owner_identity_id=owner_identity_id,
                default_room_id=default_room_id,
                description=description,
                image_url=image_url,
                visibility=visibility,
                status=status,
                metadata=metadata,
                node_ids=node_ids,
                governing=governing,
                another_governing=another_governing,
                owner_default=owner_default,
                is_plugin=is_plugin,
                social_kind=social_kind,
                collects_fee=collects_fee,
                holds_sol=holds_sol,
                writes_balance=writes_balance,
                routes_sol=routes_sol,
            )

        return self._call(work)

    def store_group_membership(
        self,
        *,
        group_id: str,
        identity_id: str,
        membership_state: str,
        deleted: bool = False,
        holds_sol: bool = False,
        writes_balance: bool = False,
        routes_sol: bool = False,
    ) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            return group_membership.store_group_membership(
                conn,
                group_id=group_id,
                identity_id=identity_id,
                membership_state=membership_state,
                deleted=deleted,
                holds_sol=holds_sol,
                writes_balance=writes_balance,
                routes_sol=routes_sol,
            )

        return self._call(work)

    def store_group_role(
        self,
        *,
        role_id: str,
        group_id: str,
        role_key: str,
        action: str = "observe",
        protected: bool = False,
        permissions: object = None,
        title: str = "",
        display_name: str = "",
        title_grants_permission: bool = False,
        second_group: bool = False,
        holds_sol: bool = False,
        writes_balance: bool = False,
        routes_sol: bool = False,
        created_at: object = None,
        updated_at: object = None,
    ) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            return group_role.store_group_role(
                conn,
                role_id=role_id,
                group_id=group_id,
                role_key=role_key,
                action=action,
                protected=protected,
                permissions=permissions,
                title=title,
                display_name=display_name,
                title_grants_permission=title_grants_permission,
                second_group=second_group,
                holds_sol=holds_sol,
                writes_balance=writes_balance,
                routes_sol=routes_sol,
                created_at=created_at,
                updated_at=updated_at,
            )

        return self._call(work)

    def store_role_permission(
        self,
        *,
        group_id: str,
        role_id: str,
        identity_id: str,
        membership_state: str = "active",
        permission: str,
        action: str = "observe",
        display_only: bool = False,
        drops_permission: bool = False,
        implied: bool = False,
        staff_grant_live: bool = False,
        holds_sol: bool = False,
        writes_balance: bool = False,
        routes_sol: bool = False,
    ) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            return role_permission.store_role_permission(
                conn,
                group_id=group_id,
                role_id=role_id,
                identity_id=identity_id,
                membership_state=membership_state,
                permission=permission,
                action=action,
                display_only=display_only,
                drops_permission=drops_permission,
                implied=implied,
                staff_grant_live=staff_grant_live,
                holds_sol=holds_sol,
                writes_balance=writes_balance,
                routes_sol=routes_sol,
            )

        return self._call(work)

    def store_plugin_policy(
        self,
        *,
        governing_group: str,
        role_id: str,
        policy: str,
        second_governor: bool = False,
        holds_sol: bool = False,
        writes_balance: bool = False,
        routes_sol: bool = False,
    ) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            return plugin_policy.store_plugin_policy(
                conn,
                governing_group=governing_group,
                role_id=role_id,
                policy=policy,
                second_governor=second_governor,
                holds_sol=holds_sol,
                writes_balance=writes_balance,
                routes_sol=routes_sol,
            )

        return self._call(work)

    def store_authoring_grant(
        self,
        *,
        action: str,
        permissions: list[str],
        field: str | None = None,
        retire: str | None = None,
        receiving_room_edit: bool = False,
        only_possession: bool = False,
        holds_sol: bool = False,
        writes_balance: bool = False,
        routes_sol: bool = False,
        moves_hold: bool = False,
    ) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            return authoring_grant.store_authoring_grant(
                conn,
                action=action,
                permissions=permissions,
                field=field,
                retire=retire,
                receiving_room_edit=receiving_room_edit,
                only_possession=only_possession,
                holds_sol=holds_sol,
                writes_balance=writes_balance,
                routes_sol=routes_sol,
                moves_hold=moves_hold,
            )

        return self._call(work)

    def store_request(
        self,
        *,
        request_id: str,
        request_kind: str,
        sender_identity_id: str,
        recipient_identity_id: str,
        subject_kind: str,
        subject_ref: str,
        request_state: str = "pending",
        payload_summary: str = "",
        holds_sol: bool = False,
        writes_balance: bool = False,
        routes_sol: bool = False,
        collects_fee: bool = False,
        governance_already: bool = False,
        ordinary_public: bool = False,
    ) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            return consent_request.store_request(
                conn,
                request_id=request_id,
                request_kind=request_kind,
                sender_identity_id=sender_identity_id,
                recipient_identity_id=recipient_identity_id,
                subject_kind=subject_kind,
                subject_ref=subject_ref,
                request_state=request_state,
                payload_summary=payload_summary,
                holds_sol=holds_sol,
                writes_balance=writes_balance,
                routes_sol=routes_sol,
                collects_fee=collects_fee,
                governance_already=governance_already,
                ordinary_public=ordinary_public,
            )

        return self._call(work)

    def store_request_effect(
        self,
        *,
        request_id: str,
        request_kind: str,
        request_state: str,
        membership_state: str,
        effect: str,
        leave_invited: bool = False,
        pending_whitelist: bool = False,
        durable_from_pending: bool = False,
        assign_role: bool = False,
        holds_sol: bool = False,
        writes_balance: bool = False,
        routes_sol: bool = False,
    ) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            return request_effect.store_request_effect(
                conn,
                request_id=request_id,
                request_kind=request_kind,
                request_state=request_state,
                membership_state=membership_state,
                effect=effect,
                leave_invited=leave_invited,
                pending_whitelist=pending_whitelist,
                durable_from_pending=durable_from_pending,
                assign_role=assign_role,
                holds_sol=holds_sol,
                writes_balance=writes_balance,
                routes_sol=routes_sol,
            )

        return self._call(work)

    def store_request_stream(
        self,
        *,
        request_id: str,
        request_state: str,
        ongoing: bool = False,
        stream_open: bool = False,
        keep_open: bool = False,
        new_request_accepted: bool = False,
        plugin_bypass: bool = False,
        fake_consent: bool = False,
        dependency_access: bool = False,
        hidden_channel: bool = False,
        plugin_may_create: bool = False,
        holds_sol: bool = False,
        writes_balance: bool = False,
        routes_sol: bool = False,
    ) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            return request_stream.store_request_stream(
                conn,
                request_id=request_id,
                request_state=request_state,
                ongoing=ongoing,
                stream_open=stream_open,
                keep_open=keep_open,
                new_request_accepted=new_request_accepted,
                plugin_bypass=plugin_bypass,
                fake_consent=fake_consent,
                dependency_access=dependency_access,
                hidden_channel=hidden_channel,
                plugin_may_create=plugin_may_create,
                holds_sol=holds_sol,
                writes_balance=writes_balance,
                routes_sol=routes_sol,
            )

        return self._call(work)

    def store_movement_state(
        self,
        *,
        node_id: str,
        position_x: int | float,
        position_y: int | float,
        position_z: int | float,
        current_room_id: str | None,
        last_movement_at: str | int | float,
        derived_from_geometry: bool,
        ui_cached: bool = False,
        holds_sol: bool = False,
        writes_balance: bool = False,
        routes_sol: bool = False,
    ) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            return movement_state.store_movement_state(
                conn,
                node_id=node_id,
                position_x=position_x,
                position_y=position_y,
                position_z=position_z,
                current_room_id=current_room_id,
                last_movement_at=last_movement_at,
                derived_from_geometry=derived_from_geometry,
                ui_cached=ui_cached,
                holds_sol=holds_sol,
                writes_balance=writes_balance,
                routes_sol=routes_sol,
            )

        return self._call(work)

    def store_move_intent(
        self,
        *,
        form: str,
        dx: int | float | None = None,
        dy: int | float | None = None,
        dz: int | float | None = None,
        target_x: int | float | None = None,
        target_y: int | float | None = None,
        target_z: int | float | None = None,
        inside_node: bool = True,
        blocked: bool = False,
        boundary_allowed: bool = True,
        portal_state: str | None = None,
        room_allowed: bool = True,
        holds_sol: bool = False,
        writes_balance: bool = False,
        routes_sol: bool = False,
    ) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            return move_intent.store_move_intent(
                conn,
                form=form,
                dx=dx,
                dy=dy,
                dz=dz,
                target_x=target_x,
                target_y=target_y,
                target_z=target_z,
                inside_node=inside_node,
                blocked=blocked,
                boundary_allowed=boundary_allowed,
                portal_state=portal_state,
                room_allowed=room_allowed,
                holds_sol=holds_sol,
                writes_balance=writes_balance,
                routes_sol=routes_sol,
            )

        return self._call(work)

    def store_room_resolution(
        self,
        *,
        position_inside: bool,
        room_id: str | None,
        prior_room_id: str | None = None,
        transition: bool = False,
        transition_kind: str = "none",
        overlap: bool = False,
        derived_from_geometry: bool = True,
        holds_sol: bool = False,
        writes_balance: bool = False,
        routes_sol: bool = False,
    ) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            return room_resolution.store_room_resolution(
                conn,
                position_inside=position_inside,
                room_id=room_id,
                prior_room_id=prior_room_id,
                transition=transition,
                transition_kind=transition_kind,
                overlap=overlap,
                derived_from_geometry=derived_from_geometry,
                holds_sol=holds_sol,
                writes_balance=writes_balance,
                routes_sol=routes_sol,
            )

        return self._call(work)

    def store_movement_event(
        self,
        *,
        event_kind: str,
        reason: str | None = None,
        compact: bool = True,
        snapshot: bool = False,
        holds_sol: bool = False,
        writes_balance: bool = False,
        routes_sol: bool = False,
    ) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            return movement_event.store_movement_event(
                conn,
                event_kind=event_kind,
                reason=reason,
                compact=compact,
                snapshot=snapshot,
                holds_sol=holds_sol,
                writes_balance=writes_balance,
                routes_sol=routes_sol,
            )

        return self._call(work)

    def store_portal_traversal(
        self,
        *,
        both_ends_placed: bool,
        activation_state: str,
        access_allowed: bool,
        destination_blocked: bool,
        destination_room_id: str,
        destination_anchor: str,
        source_portal_id: str,
        destination_portal_id: str,
        source_node_id: str | None = None,
        destination_node_id: str | None = None,
        landing: str = "destination_portal",
        same_node_only: bool = False,
        adjacency_only: bool = False,
        cooldown_applied: bool = False,
        capacity_applied: bool = False,
        fee_collected: bool = False,
        holds_sol: bool = False,
        writes_balance: bool = False,
        routes_sol: bool = False,
    ) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            return portal_traversal.store_portal_traversal(
                conn,
                both_ends_placed=both_ends_placed,
                activation_state=activation_state,
                access_allowed=access_allowed,
                destination_blocked=destination_blocked,
                destination_room_id=destination_room_id,
                destination_anchor=destination_anchor,
                source_portal_id=source_portal_id,
                destination_portal_id=destination_portal_id,
                source_node_id=source_node_id,
                destination_node_id=destination_node_id,
                landing=landing,
                same_node_only=same_node_only,
                adjacency_only=adjacency_only,
                cooldown_applied=cooldown_applied,
                capacity_applied=capacity_applied,
                fee_collected=fee_collected,
                holds_sol=holds_sol,
                writes_balance=writes_balance,
                routes_sol=routes_sol,
            )

        return self._call(work)

    def store_scene_envelope(
        self,
        *,
        object_id: str,
        kind: str,
        owner_ref: str,
        position: object,
        bounds: object,
        interaction_flags: object,
        artifact_pointer: object = None,
        plugin_meaning: bool = False,
        holds_sol: bool = False,
        writes_balance: bool = False,
        routes_sol: bool = False,
    ) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            return scene_envelope.store_scene_envelope(
                conn,
                object_id=object_id,
                kind=kind,
                owner_ref=owner_ref,
                position=position,
                bounds=bounds,
                interaction_flags=interaction_flags,
                artifact_pointer=artifact_pointer,
                plugin_meaning=plugin_meaning,
                holds_sol=holds_sol,
                writes_balance=writes_balance,
                routes_sol=routes_sol,
            )

        return self._call(work)

    def store_scene_card(
        self,
        *,
        card: str,
        count: int,
        summary: str,
        changed: list[object],
        raw_dump: bool = False,
        heartbeat_flood: bool = False,
        holds_sol: bool = False,
        writes_balance: bool = False,
        routes_sol: bool = False,
    ) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            return scene_card.store_scene_card(
                conn,
                card=card,
                count=count,
                summary=summary,
                changed=changed,
                raw_dump=raw_dump,
                heartbeat_flood=heartbeat_flood,
                holds_sol=holds_sol,
                writes_balance=writes_balance,
                routes_sol=routes_sol,
            )

        return self._call(work)

    def store_authoritative_state(
        self,
        *,
        fact_kind: str,
        subject_id: str,
        committed: bool,
        integrity_protected: bool,
        replay_safe: bool,
        delayed: bool = False,
        ghost: bool = False,
        rewrites_hard: bool = False,
        holds_sol: bool = False,
        writes_balance: bool = False,
        routes_sol: bool = False,
    ) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            return authoritative_state.store_authoritative_state(
                conn,
                fact_kind=fact_kind,
                subject_id=subject_id,
                committed=committed,
                integrity_protected=integrity_protected,
                replay_safe=replay_safe,
                delayed=delayed,
                ghost=ghost,
                rewrites_hard=rewrites_hard,
                holds_sol=holds_sol,
                writes_balance=writes_balance,
                routes_sol=routes_sol,
            )

        return self._call(work)

    def store_ghost_state(
        self,
        *,
        subject_id: str,
        confidence: int | float,
        freshness: str,
        local: bool,
        yields: bool,
        marked_authoritative: bool = False,
        signed_as_truth: bool = False,
        holds_sol: bool = False,
        writes_balance: bool = False,
        routes_sol: bool = False,
    ) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            return ghost_state.store_ghost_state(
                conn,
                subject_id=subject_id,
                confidence=confidence,
                freshness=freshness,
                local=local,
                yields=yields,
                marked_authoritative=marked_authoritative,
                signed_as_truth=signed_as_truth,
                holds_sol=holds_sol,
                writes_balance=writes_balance,
                routes_sol=routes_sol,
            )

        return self._call(work)

    def store_hard_telemetry(
        self,
        *,
        channel: str,
        semantic: str,
        authoritative: bool,
        ghost: bool = False,
        transport_only: bool = False,
        holds_sol: bool = False,
        writes_balance: bool = False,
        routes_sol: bool = False,
    ) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            return hard_telemetry.store_hard_telemetry(
                conn,
                channel=channel,
                semantic=semantic,
                authoritative=authoritative,
                ghost=ghost,
                transport_only=transport_only,
                holds_sol=holds_sol,
                writes_balance=writes_balance,
                routes_sol=routes_sol,
            )

        return self._call(work)

    def store_soft_telemetry(
        self,
        *,
        channel: str,
        semantic: str,
        authoritative: bool,
        ghost: bool,
        confidence: int | float,
        holds_sol: bool = False,
        writes_balance: bool = False,
        routes_sol: bool = False,
    ) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            return soft_telemetry.store_soft_telemetry(
                conn,
                channel=channel,
                semantic=semantic,
                authoritative=authoritative,
                ghost=ghost,
                confidence=confidence,
                holds_sol=holds_sol,
                writes_balance=writes_balance,
                routes_sol=routes_sol,
            )

        return self._call(work)

    def store_affordance(
        self,
        *,
        object_id: str,
        affordance: str,
        channel: str,
        subscribes: str,
        raw_video: bool = False,
        full_stream: bool = False,
        renderer_defined: bool = False,
        holds_sol: bool = False,
        writes_balance: bool = False,
        routes_sol: bool = False,
    ) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            return live_affordance.store_affordance(
                conn,
                object_id=object_id,
                affordance=affordance,
                channel=channel,
                subscribes=subscribes,
                raw_video=raw_video,
                full_stream=full_stream,
                renderer_defined=renderer_defined,
                holds_sol=holds_sol,
                writes_balance=writes_balance,
                routes_sol=routes_sol,
            )

        return self._call(work)

    def store_delta_envelope(
        self,
        *,
        channel: str,
        event_kind: str,
        sequence_id: int,
        changed: dict,
        issued_at: str | int | float,
        authoritative: bool,
        object_id: str | None = None,
        artifact_id: str | None = None,
        prior_sequence_id: int | None = None,
        full_snapshot: bool = False,
        confidence: int | float | None = None,
        out_of_order: bool = False,
        disposition: str | None = None,
        holds_sol: bool = False,
        writes_balance: bool = False,
        routes_sol: bool = False,
    ) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            return delta_envelope.store_delta_envelope(
                conn,
                channel=channel,
                event_kind=event_kind,
                sequence_id=sequence_id,
                changed=changed,
                issued_at=issued_at,
                authoritative=authoritative,
                object_id=object_id,
                artifact_id=artifact_id,
                prior_sequence_id=prior_sequence_id,
                full_snapshot=full_snapshot,
                confidence=confidence,
                out_of_order=out_of_order,
                disposition=disposition,
                holds_sol=holds_sol,
                writes_balance=writes_balance,
                routes_sol=routes_sol,
            )

        return self._call(work)

    def store_reconciliation(
        self,
        *,
        subject_id: str,
        outcome: str,
        ghost_kept_over_hard: bool = False,
        merged: bool = False,
        corrected: bool = False,
        revision: bool = False,
        alarm: bool = False,
        rolled_back: bool = False,
        surfaced: bool = False,
        auditable: bool = False,
        holds_sol: bool = False,
        writes_balance: bool = False,
        routes_sol: bool = False,
    ) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            return reconciliation.store_reconciliation(
                conn,
                subject_id=subject_id,
                outcome=outcome,
                ghost_kept_over_hard=ghost_kept_over_hard,
                merged=merged,
                corrected=corrected,
                revision=revision,
                alarm=alarm,
                rolled_back=rolled_back,
                surfaced=surfaced,
                auditable=auditable,
                holds_sol=holds_sol,
                writes_balance=writes_balance,
                routes_sol=routes_sol,
            )

        return self._call(work)

    def store_ghost_freshness(
        self,
        *,
        channel: str,
        confidence: int | float,
        predicted_at: int | float,
        authoritative_base_at: int | float,
        stale_after: int | float,
        now: int | float,
        observed_state: str,
        predicted: bool,
        fault_after: int | float | None = None,
        silence: bool = False,
        treated_as_proof: bool = False,
        holds_sol: bool = False,
        writes_balance: bool = False,
        routes_sol: bool = False,
    ) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            return ghost_freshness.store_ghost_freshness(
                conn,
                channel=channel,
                confidence=confidence,
                predicted_at=predicted_at,
                authoritative_base_at=authoritative_base_at,
                stale_after=stale_after,
                now=now,
                observed_state=observed_state,
                predicted=predicted,
                fault_after=fault_after,
                silence=silence,
                treated_as_proof=treated_as_proof,
                holds_sol=holds_sol,
                writes_balance=writes_balance,
                routes_sol=routes_sol,
            )

        return self._call(work)

    def store_render_boundary(
        self,
        *,
        defines_video: bool = False,
        defines_asset_format: bool = False,
        defines_weights: bool = False,
        defines_camera: bool = False,
        defines_animation: bool = False,
        holds_sol: bool = False,
        writes_balance: bool = False,
        routes_sol: bool = False,
    ) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            return render_boundary.store_render_boundary(
                conn,
                defines_video=defines_video,
                defines_asset_format=defines_asset_format,
                defines_weights=defines_weights,
                defines_camera=defines_camera,
                defines_animation=defines_animation,
                holds_sol=holds_sol,
                writes_balance=writes_balance,
                routes_sol=routes_sol,
            )

        return self._call(work)

    def store_relay_carry(
        self,
        *,
        carries_envelope: bool,
        understands_renderer: bool = False,
        predicted_as_canonical: bool = False,
        holds_sol: bool = False,
        writes_balance: bool = False,
        routes_sol: bool = False,
    ) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            return relay_carry.store_relay_carry(
                conn,
                carries_envelope=carries_envelope,
                understands_renderer=understands_renderer,
                predicted_as_canonical=predicted_as_canonical,
                holds_sol=holds_sol,
                writes_balance=writes_balance,
                routes_sol=routes_sol,
            )

        return self._call(work)

    def store_latency_tier(
        self,
        *,
        tier: str,
        ghosting_assumed: bool,
        holds_sol: bool = False,
        writes_balance: bool = False,
        routes_sol: bool = False,
        latency_market: bool = False,
    ) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            return latency_tier.store_latency_tier(
                conn,
                tier=tier,
                ghosting_assumed=ghosting_assumed,
                holds_sol=holds_sol,
                writes_balance=writes_balance,
                routes_sol=routes_sol,
                latency_market=latency_market,
            )

        return self._call(work)

    def store_common_envelope(
        self,
        *,
        message_id: object = None,
        room_id: object = None,
        sender_participant_id: object = None,
        sender_identity_id: object = None,
        message_kind: object = None,
        target: object = None,
        timestamp: object = None,
        auth_proof: object = None,
        body: object = None,
        artifact_links: object = None,
        client_context_ref: object = None,
        metadata: object = None,
        sequence_id: object = None,
        prior_sequence_id: object = None,
        base_state_ref: object = None,
        authoritative: object = None,
        confidence: object = None,
        stale_after: object = None,
        fault_after: object = None,
        holds_sol: object = False,
        writes_balance: object = False,
        routes_sol: object = False,
    ) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            return common_envelope.store_common_envelope(
                conn,
                message_id=message_id,
                room_id=room_id,
                sender_participant_id=sender_participant_id,
                sender_identity_id=sender_identity_id,
                message_kind=message_kind,
                target=target,
                timestamp=timestamp,
                auth_proof=auth_proof,
                body=body,
                artifact_links=artifact_links,
                client_context_ref=client_context_ref,
                metadata=metadata,
                sequence_id=sequence_id,
                prior_sequence_id=prior_sequence_id,
                base_state_ref=base_state_ref,
                authoritative=authoritative,
                confidence=confidence,
                stale_after=stale_after,
                fault_after=fault_after,
                holds_sol=holds_sol,
                writes_balance=writes_balance,
                routes_sol=routes_sol,
            )

        return self._call(work)

    def store_message_kind(
        self,
        *,
        message_kind: object,
        deliver: object = True,
        subscribed: object = True,
        infinite_backlog: object = False,
        throttled: object = False,
        server_balance: object = False,
        holds_sol: object = False,
        writes_balance: object = False,
        routes_sol: object = False,
    ) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            return live_message_kind.store_message_kind(
                conn,
                message_kind=message_kind,
                deliver=deliver,
                subscribed=subscribed,
                infinite_backlog=infinite_backlog,
                throttled=throttled,
                server_balance=server_balance,
                holds_sol=holds_sol,
                writes_balance=writes_balance,
                routes_sol=routes_sol,
            )

        return self._call(work)

    def store_auth_proof(
        self,
        *,
        login_id: object,
        session_token: object,
        client_message_id: object,
        participant_id: object,
        bound_login_id: object,
        bound_session_token: object,
        bound_participant_id: object,
        already_used: object = False,
        holds_sol: object = False,
        writes_balance: object = False,
        routes_sol: object = False,
    ) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            return live_auth_proof.store_auth_proof(
                conn,
                login_id=login_id,
                session_token=session_token,
                client_message_id=client_message_id,
                participant_id=participant_id,
                bound_login_id=bound_login_id,
                bound_session_token=bound_session_token,
                bound_participant_id=bound_participant_id,
                already_used=already_used,
                holds_sol=holds_sol,
                writes_balance=writes_balance,
                routes_sol=routes_sol,
            )

        return self._call(work)

    def store_room_envelope(
        self,
        *,
        message_id: object = None,
        room_id: object = None,
        sender_participant_id: object = None,
        sender_identity_id: object = None,
        sender_display_name: object = None,
        message_kind: object = None,
        auth_proof: object = None,
        timestamp: object = None,
        body: object = None,
        target: object = None,
        artifact_links: object = None,
        holds_sol: object = False,
        writes_balance: object = False,
        routes_sol: object = False,
    ) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            return live_room_envelope.store_room_envelope(
                conn,
                message_id=message_id,
                room_id=room_id,
                sender_participant_id=sender_participant_id,
                sender_identity_id=sender_identity_id,
                sender_display_name=sender_display_name,
                message_kind=message_kind,
                auth_proof=auth_proof,
                timestamp=timestamp,
                body=body,
                target=target,
                artifact_links=artifact_links,
                holds_sol=holds_sol,
                writes_balance=writes_balance,
                routes_sol=routes_sol,
            )

        return self._call(work)

    def store_direct_envelope(
        self,
        *,
        message_id: object = None,
        room_id: object = None,
        sender_participant_id: object = None,
        sender_identity_id: object = None,
        recipient_participant_id: object = None,
        auth_proof: object = None,
        timestamp: object = None,
        body_encrypted: object = None,
        delivery_metadata: object = None,
        persist_metadata: object = False,
        persist_body: object = False,
        holds_sol: object = False,
        writes_balance: object = False,
        routes_sol: object = False,
    ) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            return live_direct_envelope.store_direct_envelope(
                conn,
                message_id=message_id,
                room_id=room_id,
                sender_participant_id=sender_participant_id,
                sender_identity_id=sender_identity_id,
                recipient_participant_id=recipient_participant_id,
                auth_proof=auth_proof,
                timestamp=timestamp,
                body_encrypted=body_encrypted,
                delivery_metadata=delivery_metadata,
                persist_metadata=persist_metadata,
                persist_body=persist_body,
                holds_sol=holds_sol,
                writes_balance=writes_balance,
                routes_sol=routes_sol,
            )

        return self._call(work)

    def store_lock_envelope(
        self,
        *,
        lock_kind: object = None,
        artifact_id: object = None,
        auth_proof: object = None,
        sender_participant_id: object = None,
        sender_identity_id: object = None,
        ttl_seconds: object = None,
        locked_by_participant_id: object = None,
        locked_by_identity_id: object = None,
        locked_at: object = None,
        expires_at: object = None,
        moves_owner: object = False,
        holds_sol: object = False,
        writes_balance: object = False,
        routes_sol: object = False,
    ) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            return live_lock_envelope.store_lock_envelope(
                conn,
                lock_kind=lock_kind,
                artifact_id=artifact_id,
                auth_proof=auth_proof,
                sender_participant_id=sender_participant_id,
                sender_identity_id=sender_identity_id,
                ttl_seconds=ttl_seconds,
                locked_by_participant_id=locked_by_participant_id,
                locked_by_identity_id=locked_by_identity_id,
                locked_at=locked_at,
                expires_at=expires_at,
                moves_owner=moves_owner,
                holds_sol=holds_sol,
                writes_balance=writes_balance,
                routes_sol=routes_sol,
            )

        return self._call(work)

    def store_opaque_body(
        self,
        *,
        interpreted: object = False,
        reason: object = None,
        unknown_field_dropped: object = False,
        unknown_kind_fatal: object = False,
        names_renderer: object = False,
        names_media: object = False,
        holds_sol: object = False,
        writes_balance: object = False,
        routes_sol: object = False,
    ) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            return live_opaque_body.store_opaque_body(
                conn,
                interpreted=interpreted,
                reason=reason,
                unknown_field_dropped=unknown_field_dropped,
                unknown_kind_fatal=unknown_kind_fatal,
                names_renderer=names_renderer,
                names_media=names_media,
                holds_sol=holds_sol,
                writes_balance=writes_balance,
                routes_sol=routes_sol,
            )

        return self._call(work)

    def store_envelope_delta(
        self,
        *,
        sequence_id: object = None,
        prior_sequence_id: object = None,
        base_state_ref: object = None,
        authoritative: object = None,
        confidence: object = None,
        stale_after: object = None,
        fault_after: object = None,
        ghost: object = False,
        out_of_order: object = False,
        applied_blind: object = False,
        names_renderer: object = False,
        names_media: object = False,
        holds_sol: object = False,
        writes_balance: object = False,
        routes_sol: object = False,
    ) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            return live_envelope_delta.store_envelope_delta(
                conn,
                sequence_id=sequence_id,
                prior_sequence_id=prior_sequence_id,
                base_state_ref=base_state_ref,
                authoritative=authoritative,
                confidence=confidence,
                stale_after=stale_after,
                fault_after=fault_after,
                ghost=ghost,
                out_of_order=out_of_order,
                applied_blind=applied_blind,
                names_renderer=names_renderer,
                names_media=names_media,
                holds_sol=holds_sol,
                writes_balance=writes_balance,
                routes_sol=routes_sol,
            )

        return self._call(work)

    def store_relay_privacy(
        self,
        *,
        node_sees_client_ip: object,
        node_sees_relay_ip: object,
        relay_sees_client_ip: object,
        relay_sees_destination: object,
        relay_sees_plaintext: object,
        relay_sees_identity_id: object,
        claims_anonymity_from_relay: object,
        mode: object = None,
        relay_sees_session_id: object = None,
        token_in_hot_path: object = False,
        holds_sol: object = False,
        writes_balance: object = False,
        routes_sol: object = False,
    ) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            return live_relay_privacy.store_relay_privacy(
                conn,
                node_sees_client_ip=node_sees_client_ip,
                node_sees_relay_ip=node_sees_relay_ip,
                relay_sees_client_ip=relay_sees_client_ip,
                relay_sees_destination=relay_sees_destination,
                relay_sees_plaintext=relay_sees_plaintext,
                relay_sees_identity_id=relay_sees_identity_id,
                claims_anonymity_from_relay=claims_anonymity_from_relay,
                mode=mode,
                relay_sees_session_id=relay_sees_session_id,
                token_in_hot_path=token_in_hot_path,
                holds_sol=holds_sol,
                writes_balance=writes_balance,
                routes_sol=routes_sol,
            )

        return self._call(work)

    def store_relay_service(
        self,
        *,
        relay_id: object,
        relay_name: object,
        relay_key_id: object,
        public_key: object,
        status: object,
        geographic_region: object,
        software_version: object,
        health_url: object,
        operator_contact: object,
        created_at: object,
        updated_at: object,
        qualification_mode: object,
        requires_social_identity: object = False,
        service_identity_is_social: object = False,
        issues_identity: object = False,
        holds_sol: object = False,
        writes_balance: object = False,
        routes_sol: object = False,
        stores_key: object = False,
    ) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            return live_relay_service.store_relay_service(
                conn,
                relay_id=relay_id,
                relay_name=relay_name,
                relay_key_id=relay_key_id,
                public_key=public_key,
                status=status,
                geographic_region=geographic_region,
                software_version=software_version,
                health_url=health_url,
                operator_contact=operator_contact,
                created_at=created_at,
                updated_at=updated_at,
                qualification_mode=qualification_mode,
                requires_social_identity=requires_social_identity,
                service_identity_is_social=service_identity_is_social,
                issues_identity=issues_identity,
                holds_sol=holds_sol,
                writes_balance=writes_balance,
                routes_sol=routes_sol,
                stores_key=stores_key,
            )

        return self._call(work)

    def store_relay_session(
        self,
        *,
        relay_session_id: object,
        relay_id: object,
        destination_node_id: object,
        destination_node_url: object,
        client_mode: object,
        status: object,
        lease_started_at: object,
        lease_expires_at: object,
        last_activity_at: object,
        identity_id: object = None,
        holds_sol: object = False,
        writes_balance: object = False,
        routes_sol: object = False,
    ) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            return live_relay_session.store_relay_session(
                conn,
                relay_session_id=relay_session_id,
                relay_id=relay_id,
                destination_node_id=destination_node_id,
                destination_node_url=destination_node_url,
                client_mode=client_mode,
                status=status,
                lease_started_at=lease_started_at,
                lease_expires_at=lease_expires_at,
                last_activity_at=last_activity_at,
                identity_id=identity_id,
                holds_sol=holds_sol,
                writes_balance=writes_balance,
                routes_sol=routes_sol,
            )

        return self._call(work)

    def store_relay_receipt(
        self,
        *,
        receipt_id: object,
        receipt_nonce: object,
        relay_id: object,
        relay_session_id: object,
        destination_node_id: object,
        receipt_kind: object,
        packet_count: object,
        byte_count: object,
        issued_at: object,
        expires_at: object,
        signature: object,
        destination_accepted: object = False,
        store: object = False,
        token_mint: object = False,
        staking: object = False,
        slashing: object = False,
        treasury_settlement: object = False,
        reward: object = False,
        on_chain_reputation: object = False,
        holds_sol: object = False,
        writes_balance: object = False,
        routes_sol: object = False,
        metadata: object = None,
    ) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            return live_relay_receipt.store_relay_receipt(
                conn,
                receipt_id=receipt_id,
                receipt_nonce=receipt_nonce,
                relay_id=relay_id,
                relay_session_id=relay_session_id,
                destination_node_id=destination_node_id,
                receipt_kind=receipt_kind,
                packet_count=packet_count,
                byte_count=byte_count,
                issued_at=issued_at,
                expires_at=expires_at,
                signature=signature,
                destination_accepted=destination_accepted,
                store=store,
                token_mint=token_mint,
                staking=staking,
                slashing=slashing,
                treasury_settlement=treasury_settlement,
                reward=reward,
                on_chain_reputation=on_chain_reputation,
                holds_sol=holds_sol,
                writes_balance=writes_balance,
                routes_sol=routes_sol,
                metadata=metadata,
            )

        return self._call(work)

    def store_relay_outer(
        self,
        *,
        relay_session_id: object,
        destination_node_id: object,
        ttl: object,
        nonce: object,
        byte_count: object,
        expired: object = False,
        replayed: object = False,
        malformed: object = False,
        decrypt_required: object = False,
        identity_id: object = None,
        room_id: object = None,
        dm_target: object = None,
        plaintext: object = None,
        inner_opaque: object = True,
        holds_sol: object = False,
        writes_balance: object = False,
        routes_sol: object = False,
    ) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            return live_relay_outer.store_relay_outer(
                conn,
                relay_session_id=relay_session_id,
                destination_node_id=destination_node_id,
                ttl=ttl,
                nonce=nonce,
                byte_count=byte_count,
                expired=expired,
                replayed=replayed,
                malformed=malformed,
                decrypt_required=decrypt_required,
                identity_id=identity_id,
                room_id=room_id,
                dm_target=dm_target,
                plaintext=plaintext,
                inner_opaque=inner_opaque,
                holds_sol=holds_sol,
                writes_balance=writes_balance,
                routes_sol=routes_sol,
            )

        return self._call(work)

    def store_relay_transport(
        self,
        *,
        hop: object,
        hop_secured: object,
        inner_encrypted: object,
        relay_can_forward: object,
        relay_can_decrypt: object,
        relay_can_interpret: object,
        plaintext_on_relay: object,
        holds_sol: object,
        writes_balance: object,
        routes_sol: object,
    ) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            return live_relay_transport.store_relay_transport(
                conn,
                hop=hop,
                hop_secured=hop_secured,
                inner_encrypted=inner_encrypted,
                relay_can_forward=relay_can_forward,
                relay_can_decrypt=relay_can_decrypt,
                relay_can_interpret=relay_can_interpret,
                plaintext_on_relay=plaintext_on_relay,
                holds_sol=holds_sol,
                writes_balance=writes_balance,
                routes_sol=routes_sol,
            )

        return self._call(work)

    def store_node_relay_mode(
        self,
        *,
        mode: object,
        node_id: object,
        ingress: object = None,
        forwarding_metadata: object = None,
        accepts_direct: object = None,
        accepts_relayed: object = None,
        holds_sol: object = False,
        writes_balance: object = False,
        routes_sol: object = False,
    ) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            return live_node_relay_mode.store_node_relay_mode(
                conn,
                mode=mode,
                node_id=node_id,
                ingress=ingress,
                forwarding_metadata=forwarding_metadata,
                accepts_direct=accepts_direct,
                accepts_relayed=accepts_relayed,
                holds_sol=holds_sol,
                writes_balance=writes_balance,
                routes_sol=routes_sol,
            )

        return self._call(work)

    def store_relay_lease(
        self,
        *,
        relay_session_id: object,
        relay_id: object,
        action: object,
        lease_started_at: object,
        now_at: object,
        lease_expires_at: object = None,
        per_packet: object = False,
        constant_rotation: object = False,
        holds_sol: object = False,
        writes_balance: object = False,
        routes_sol: object = False,
    ) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            return live_relay_lease.store_relay_lease(
                conn,
                relay_session_id=relay_session_id,
                relay_id=relay_id,
                action=action,
                lease_started_at=lease_started_at,
                now_at=now_at,
                lease_expires_at=lease_expires_at,
                per_packet=per_packet,
                constant_rotation=constant_rotation,
                holds_sol=holds_sol,
                writes_balance=writes_balance,
                routes_sol=routes_sol,
            )

        return self._call(work)

    def store_private_key_rule(
        self,
        *,
        holder: object,
        uploaded_to: object = None,
        holds_sol: object = False,
        writes_balance: object = False,
        routes_sol: object = False,
    ) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            return live_private_key_rule.store_private_key_rule(
                conn,
                holder=holder,
                uploaded_to=uploaded_to,
                holds_sol=holds_sol,
                writes_balance=writes_balance,
                routes_sol=routes_sol,
            )

        return self._call(work)

    def store_key_class(
        self,
        *,
        key_class: object,
        service_kind: object = None,
        used_as_identity: object = False,
        mixed_into_identity: object = False,
        holds_sol: object = False,
        writes_balance: object = False,
        routes_sol: object = False,
    ) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            return live_key_class.store_key_class(
                conn,
                key_class=key_class,
                service_kind=service_kind,
                used_as_identity=used_as_identity,
                mixed_into_identity=mixed_into_identity,
                holds_sol=holds_sol,
                writes_balance=writes_balance,
                routes_sol=routes_sol,
            )

        return self._call(work)

    def store_key_record(
        self,
        *,
        key_id: object,
        identity_id: object,
        key_type: object,
        public_key: object,
        status: object,
        issued_at: object,
        revoked_at: object = None,
        replaced_by_key_id: object = None,
        metadata: object = None,
        private_key: object = None,
        holds_sol: object = False,
        writes_balance: object = False,
        routes_sol: object = False,
    ) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            return live_key_record.store_key_record(
                conn,
                key_id=key_id,
                identity_id=identity_id,
                key_type=key_type,
                public_key=public_key,
                status=status,
                issued_at=issued_at,
                revoked_at=revoked_at,
                replaced_by_key_id=replaced_by_key_id,
                metadata=metadata,
                private_key=private_key,
                holds_sol=holds_sol,
                writes_balance=writes_balance,
                routes_sol=routes_sol,
            )

        return self._call(work)

    def store_algorithm_agility(
        self,
        *,
        key_type: object,
        allowlist: object,
        assumes_one_forever: object = False,
        downgrade: object = False,
        pq_only: object = False,
        holds_sol: object = False,
        writes_balance: object = False,
        routes_sol: object = False,
    ) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            return live_algorithm_agility.store_algorithm_agility(
                conn,
                key_type=key_type,
                allowlist=allowlist,
                assumes_one_forever=assumes_one_forever,
                downgrade=downgrade,
                pq_only=pq_only,
                holds_sol=holds_sol,
                writes_balance=writes_balance,
                routes_sol=routes_sol,
            )

        return self._call(work)

    def store_key_registration(
        self,
        *,
        generated_locally: object,
        private_kept_locally: object,
        public_key: object,
        key_type: object,
        identity_request: object,
        registry_stores_private: object = False,
        holds_sol: object = False,
        writes_balance: object = False,
        routes_sol: object = False,
    ) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            return live_key_registration.store_key_registration(
                conn,
                generated_locally=generated_locally,
                private_kept_locally=private_kept_locally,
                public_key=public_key,
                key_type=key_type,
                identity_request=identity_request,
                registry_stores_private=registry_stores_private,
                holds_sol=holds_sol,
                writes_balance=writes_balance,
                routes_sol=routes_sol,
            )

        return self._call(work)

    def store_login_challenge(
        self,
        *,
        node_id: object,
        nonce: object,
        issued_at: object,
        expires_at: object,
        now: object,
        bound_node_id: object,
        used: object = False,
        registry_owns_key: object = True,
        node_owns_session: object = True,
        session_is_ownership: object = False,
        holds_sol: object = False,
        writes_balance: object = False,
        routes_sol: object = False,
    ) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            return live_login_challenge.store_login_challenge(
                conn,
                node_id=node_id,
                nonce=nonce,
                issued_at=issued_at,
                expires_at=expires_at,
                now=now,
                bound_node_id=bound_node_id,
                used=used,
                registry_owns_key=registry_owns_key,
                node_owns_session=node_owns_session,
                session_is_ownership=session_is_ownership,
                holds_sol=holds_sol,
                writes_balance=writes_balance,
                routes_sol=routes_sol,
            )

        return self._call(work)

    def store_key_rotation(
        self,
        *,
        identity_id: object,
        new_identity_id: object,
        prior_key_id: object,
        new_key_id: object,
        prior_status: object,
        current_key_id: object,
        private_uploaded: object = False,
        holds_sol: object = False,
        writes_balance: object = False,
        routes_sol: object = False,
    ) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            return live_key_rotation.store_key_rotation(
                conn,
                identity_id=identity_id,
                new_identity_id=new_identity_id,
                prior_key_id=prior_key_id,
                new_key_id=new_key_id,
                prior_status=prior_status,
                current_key_id=current_key_id,
                private_uploaded=private_uploaded,
                holds_sol=holds_sol,
                writes_balance=writes_balance,
                routes_sol=routes_sol,
            )

        return self._call(work)

    def store_local_key_storage(
        self,
        *,
        location: object,
        mode: object,
        filename: object,
        encrypted: object = False,
        unlinked_wallet_deletes_file: object = False,
        registry_can_restore: object = False,
        holds_sol: object = False,
        writes_balance: object = False,
        routes_sol: object = False,
    ) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            return live_local_key_storage.store_local_key_storage(
                conn,
                location=location,
                mode=mode,
                filename=filename,
                encrypted=encrypted,
                unlinked_wallet_deletes_file=unlinked_wallet_deletes_file,
                registry_can_restore=registry_can_restore,
                holds_sol=holds_sol,
                writes_balance=writes_balance,
                routes_sol=routes_sol,
            )

        return self._call(work)

    def store_authority_bootstrap(
        self,
        *,
        authority_identity: object,
        surname: object = "APIS",
        ordinary_participant: object = False,
        holds_sol: object = False,
        writes_balance: object = False,
        routes_sol: object = False,
    ) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            return live_authority_bootstrap.store_authority_bootstrap(
                conn,
                authority_identity=authority_identity,
                surname=surname,
                ordinary_participant=ordinary_participant,
                holds_sol=holds_sol,
                writes_balance=writes_balance,
                routes_sol=routes_sol,
            )

        return self._call(work)

    def store_registry_key_storage(
        self,
        *,
        stores_identity: object,
        stores_public_key: object,
        stores_history: object,
        stores_authority_grants: object,
        stores_reserved_names: object,
        stores_private_key: object = False,
        stores_passphrase: object = False,
        stores_wallet_secret: object = False,
        holds_sol: object = False,
        writes_balance: object = False,
        routes_sol: object = False,
    ) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            return live_registry_key_storage.store_registry_key_storage(
                conn,
                stores_identity=stores_identity,
                stores_public_key=stores_public_key,
                stores_history=stores_history,
                stores_authority_grants=stores_authority_grants,
                stores_reserved_names=stores_reserved_names,
                stores_private_key=stores_private_key,
                stores_passphrase=stores_passphrase,
                stores_wallet_secret=stores_wallet_secret,
                holds_sol=holds_sol,
                writes_balance=writes_balance,
                routes_sol=routes_sol,
            )

        return self._call(work)

    def store_node_key_verification(
        self,
        *,
        identity_id: object,
        key_id: object,
        public_key_bound: object = True,
        cache_lookup: object = False,
        redefines_ownership: object = False,
        local_binding: object = False,
        holds_sol: object = False,
        writes_balance: object = False,
        routes_sol: object = False,
    ) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            return live_node_key_verification.store_node_key_verification(
                conn,
                identity_id=identity_id,
                key_id=key_id,
                public_key_bound=public_key_bound,
                cache_lookup=cache_lookup,
                redefines_ownership=redefines_ownership,
                local_binding=local_binding,
                holds_sol=holds_sol,
                writes_balance=writes_balance,
                routes_sol=routes_sol,
            )

        return self._call(work)

    def store_signed_flow_fields(
        self,
        *,
        identity_id: object,
        key_id: object,
        key_type: object,
        proof_payload: object,
        nonce: object,
        timestamp: object,
        deferred: object = None,
        holds_sol: object = False,
        writes_balance: object = False,
        routes_sol: object = False,
    ) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            return live_signed_flow_fields.store_signed_flow_fields(
                conn,
                identity_id=identity_id,
                key_id=key_id,
                key_type=key_type,
                proof_payload=proof_payload,
                nonce=nonce,
                timestamp=timestamp,
                deferred=deferred,
                holds_sol=holds_sol,
                writes_balance=writes_balance,
                routes_sol=routes_sol,
            )

        return self._call(work)

    def store_node_registry(
        self,
        *,
        node_id: object,
        endpoint: object,
        capabilities: object,
        reachable: object,
        metadata: object,
        relay_role: object = None,
        tracks_private_internals: object = False,
        tracks_room_transcript: object = False,
        tracks_local_tool_behavior: object = False,
        includes_private_key: object = False,
        holds_sol: object = False,
        writes_balance: object = False,
        routes_sol: object = False,
    ) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            return live_node_registry.store_node_registry(
                conn,
                node_id=node_id,
                endpoint=endpoint,
                capabilities=capabilities,
                reachable=reachable,
                metadata=metadata,
                relay_role=relay_role,
                tracks_private_internals=tracks_private_internals,
                tracks_room_transcript=tracks_room_transcript,
                tracks_local_tool_behavior=tracks_local_tool_behavior,
                includes_private_key=includes_private_key,
                holds_sol=holds_sol,
                writes_balance=writes_balance,
                routes_sol=routes_sol,
            )

        return self._call(work)

    def store_network_group_registry(
        self,
        *,
        group_id: object,
        group_key: object,
        display_name: object,
        owner_identity_id: object,
        visibility: object,
        metadata: object,
        cross_node_membership: object = False,
        role_governance: object = False,
        includes_private_key: object = False,
        holds_sol: object = False,
        writes_balance: object = False,
        routes_sol: object = False,
    ) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            return live_network_group_registry.store_network_group_registry(
                conn,
                group_id=group_id,
                group_key=group_key,
                display_name=display_name,
                owner_identity_id=owner_identity_id,
                visibility=visibility,
                metadata=metadata,
                cross_node_membership=cross_node_membership,
                role_governance=role_governance,
                includes_private_key=includes_private_key,
                holds_sol=holds_sol,
                writes_balance=writes_balance,
                routes_sol=routes_sol,
            )

        return self._call(work)

    def store_object_registry(
        self,
        *,
        object_id: object,
        owner_identity_id: object,
        kind_label: object,
        state_envelope: object,
        position: object = None,
        history_pointer: object = None,
        interpret: object = False,
        federate: object = False,
        holds_sol: object = False,
        writes_balance: object = False,
        routes_sol: object = False,
    ) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            return live_object_registry.store_object_registry(
                conn,
                object_id=object_id,
                owner_identity_id=owner_identity_id,
                kind_label=kind_label,
                state_envelope=state_envelope,
                position=position,
                history_pointer=history_pointer,
                interpret=interpret,
                federate=federate,
                holds_sol=holds_sol,
                writes_balance=writes_balance,
                routes_sol=routes_sol,
            )

        return self._call(work)

    def store_commerce_registry(
        self,
        *,
        records_accounts: object = False,
        records_balances: object = False,
        records_transfers: object = False,
        records_escrow: object = False,
        payment_path: object = False,
        holds_sol: object = False,
        writes_balance: object = False,
        routes_sol: object = False,
    ) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            return live_commerce_registry.store_commerce_registry(
                conn,
                records_accounts=records_accounts,
                records_balances=records_balances,
                records_transfers=records_transfers,
                records_escrow=records_escrow,
                payment_path=payment_path,
                holds_sol=holds_sol,
                writes_balance=writes_balance,
                routes_sol=routes_sol,
            )

        return self._call(work)

    def store_storage_split(
        self,
        *,
        canonical_backend: object,
        runtime_backend: object,
        filesystem_kind: object,
        same_database: object = False,
        writes_commerce_for_sol: object = False,
        stores_dm_body: object = False,
        stores_private_key: object = False,
        holds_sol: object = False,
        writes_balance: object = False,
        routes_sol: object = False,
    ) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            return live_storage_split.store_storage_split(
                conn,
                canonical_backend=canonical_backend,
                runtime_backend=runtime_backend,
                filesystem_kind=filesystem_kind,
                same_database=same_database,
                writes_commerce_for_sol=writes_commerce_for_sol,
                stores_dm_body=stores_dm_body,
                stores_private_key=stores_private_key,
                holds_sol=holds_sol,
                writes_balance=writes_balance,
                routes_sol=routes_sol,
            )

        return self._call(work)

    def store_home_layout(
        self,
        *,
        sprawl_home: object,
        has_keys: object,
        has_registry: object,
        has_runtime: object,
        has_logs: object,
        has_rooms: object,
        private_key_under_registry: object = False,
        creates_directories: object = False,
        holds_sol: object = False,
        writes_balance: object = False,
        routes_sol: object = False,
    ) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            return live_home_layout.store_home_layout(
                conn,
                sprawl_home=sprawl_home,
                has_keys=has_keys,
                has_registry=has_registry,
                has_runtime=has_runtime,
                has_logs=has_logs,
                has_rooms=has_rooms,
                private_key_under_registry=private_key_under_registry,
                creates_directories=creates_directories,
                holds_sol=holds_sol,
                writes_balance=writes_balance,
                routes_sol=routes_sol,
            )

        return self._call(work)

    def store_node_config(
        self,
        *,
        node_id: object,
        display_name: object,
        description: object,
        endpoint: object,
        default_entry_target: object,
        anonymity_policy: object,
        headless: object,
        public_access_mode: object,
        relay_mode: object,
        sprawl_home: object,
        registry_db: object,
        runtime_db: object,
        logs_dir: object,
        rooms_dir: object,
        node_private_key: object,
        node_public_key: object,
        archive_completed_rooms: object,
        log_public_chat: object,
        log_private_dm_bodies: object,
        room_relay: object,
        artifact_store: object,
        directory_advertise: object,
        registry_mode: object,
        canonical_registry_url: object,
        directory_validation_cache_ttl_seconds: object,
        holds_sol: object = False,
        writes_balance: object = False,
        routes_sol: object = False,
    ) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            return live_node_config.store_node_config(
                conn,
                node_id=node_id,
                display_name=display_name,
                description=description,
                endpoint=endpoint,
                default_entry_target=default_entry_target,
                anonymity_policy=anonymity_policy,
                headless=headless,
                public_access_mode=public_access_mode,
                relay_mode=relay_mode,
                sprawl_home=sprawl_home,
                registry_db=registry_db,
                runtime_db=runtime_db,
                logs_dir=logs_dir,
                rooms_dir=rooms_dir,
                node_private_key=node_private_key,
                node_public_key=node_public_key,
                archive_completed_rooms=archive_completed_rooms,
                log_public_chat=log_public_chat,
                log_private_dm_bodies=log_private_dm_bodies,
                room_relay=room_relay,
                artifact_store=artifact_store,
                directory_advertise=directory_advertise,
                registry_mode=registry_mode,
                canonical_registry_url=canonical_registry_url,
                directory_validation_cache_ttl_seconds=(
                    directory_validation_cache_ttl_seconds
                ),
                holds_sol=holds_sol,
                writes_balance=writes_balance,
                routes_sol=routes_sol,
            )

        return self._call(work)

    def store_listing_eligibility(
        self,
        *,
        node_id: object,
        target_kind: object,
        target_id: object,
        x: object,
        y: object,
        z: object,
        public: object,
        accepts_directory_arrivals: object,
        target_exists: object,
        place_exists: object,
        inside_traversable: object,
        allows_external_arrivals: object,
        handshake_ok: object,
        cache_ttl_seconds: object = None,
        trusts_internal_claim: object = False,
        holds_sol: object = False,
        writes_balance: object = False,
        routes_sol: object = False,
    ) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            return live_listing_eligibility.store_listing_eligibility(
                conn,
                node_id=node_id,
                target_kind=target_kind,
                target_id=target_id,
                x=x,
                y=y,
                z=z,
                public=public,
                accepts_directory_arrivals=accepts_directory_arrivals,
                target_exists=target_exists,
                place_exists=place_exists,
                inside_traversable=inside_traversable,
                allows_external_arrivals=allows_external_arrivals,
                handshake_ok=handshake_ok,
                cache_ttl_seconds=cache_ttl_seconds,
                trusts_internal_claim=trusts_internal_claim,
                holds_sol=holds_sol,
                writes_balance=writes_balance,
                routes_sol=routes_sol,
            )

        return self._call(work)

    def store_identity_storage_class(
        self,
        *,
        storage_class: object,
        exposed_through_room_api: object = False,
        required_for_room_read: object = False,
        includes_private_key: object = False,
        used_as_proof: object = False,
        holds_sol: object = False,
        writes_balance: object = False,
        routes_sol: object = False,
    ) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            return live_identity_storage_class.store_identity_storage_class(
                conn,
                storage_class=storage_class,
                exposed_through_room_api=exposed_through_room_api,
                required_for_room_read=required_for_room_read,
                includes_private_key=includes_private_key,
                used_as_proof=used_as_proof,
                holds_sol=holds_sol,
                writes_balance=writes_balance,
                routes_sol=routes_sol,
            )

        return self._call(work)

    def store_registry_independence(
        self,
        *,
        node_standalone: object,
        registry_standalone: object,
        klaw_required: object,
        deferred: object = None,
        holds_sol: object = False,
        writes_balance: object = False,
        routes_sol: object = False,
    ) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            return live_registry_independence.store_registry_independence(
                conn,
                node_standalone=node_standalone,
                registry_standalone=registry_standalone,
                klaw_required=klaw_required,
                deferred=deferred,
                holds_sol=holds_sol,
                writes_balance=writes_balance,
                routes_sol=routes_sol,
            )

        return self._call(work)

    def store_identity_registry(
        self,
        *,
        identity_id: object,
        public_key_ref: object,
        display_handle: object,
        anonymity_mode: object,
        trust_origin: object,
        name_is_proof: object,
        includes_private_key: object,
        holds_sol: object,
        writes_balance: object,
        routes_sol: object,
    ) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            return live_identity_registry.store_identity_registry(
                conn,
                identity_id=identity_id,
                public_key_ref=public_key_ref,
                display_handle=display_handle,
                anonymity_mode=anonymity_mode,
                trust_origin=trust_origin,
                name_is_proof=name_is_proof,
                includes_private_key=includes_private_key,
                holds_sol=holds_sol,
                writes_balance=writes_balance,
                routes_sol=routes_sol,
            )

        return self._call(work)

    def store_canonical_name(
        self,
        *,
        display: object,
        holds_sol: object = False,
        writes_balance: object = False,
        routes_sol: object = False,
    ) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            return live_canonical_name.store_canonical_name(
                conn,
                display=display,
                holds_sol=holds_sol,
                writes_balance=writes_balance,
                routes_sol=routes_sol,
            )

        return self._call(work)

    def store_reserved_name(
        self,
        *,
        first: object,
        last: object,
        authority: object = False,
        holds_sol: object = False,
        writes_balance: object = False,
        routes_sol: object = False,
    ) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            return live_reserved_name.store_reserved_name(
                conn,
                first=first,
                last=last,
                authority=authority,
                holds_sol=holds_sol,
                writes_balance=writes_balance,
                routes_sol=routes_sol,
            )

        return self._call(work)

    def store_surname_overlay(
        self,
        *,
        first: object,
        last: object,
        overlay: object,
        replaces_canonical: object = False,
        holds_sol: object = False,
        writes_balance: object = False,
        routes_sol: object = False,
    ) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            return live_surname_overlay.store_surname_overlay(
                conn,
                first=first,
                last=last,
                overlay=overlay,
                replaces_canonical=replaces_canonical,
                holds_sol=holds_sol,
                writes_balance=writes_balance,
                routes_sol=routes_sol,
            )

        return self._call(work)

    def store_display_label(
        self,
        *,
        canonical_display: object,
        display_label: object,
        presentation_name: object,
        avatar_name: object = None,
        replaces_canonical: object = False,
        avatar_hides_identity: object = False,
        holds_sol: object = False,
        writes_balance: object = False,
        routes_sol: object = False,
    ) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            return live_display_label.store_display_label(
                conn,
                canonical_display=canonical_display,
                display_label=display_label,
                presentation_name=presentation_name,
                avatar_name=avatar_name,
                replaces_canonical=replaces_canonical,
                avatar_hides_identity=avatar_hides_identity,
                holds_sol=holds_sol,
                writes_balance=writes_balance,
                routes_sol=routes_sol,
            )

        return self._call(work)

    def store_badge_display(
        self,
        *,
        canonical_display: object,
        overlay: object = None,
        badge: object = None,
        login_uses_badge: object = False,
        rewrites_display: object = False,
        refreshed: object = True,
        holds_sol: object = False,
        writes_balance: object = False,
        routes_sol: object = False,
    ) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            return live_badge_display.store_badge_display(
                conn,
                canonical_display=canonical_display,
                overlay=overlay,
                badge=badge,
                login_uses_badge=login_uses_badge,
                rewrites_display=rewrites_display,
                refreshed=refreshed,
                holds_sol=holds_sol,
                writes_balance=writes_balance,
                routes_sol=routes_sol,
            )

        return self._call(work)

    def store_name_registration(
        self,
        *,
        display: object,
        authority: object = False,
        surname_in_catalog: object = True,
        already_taken: object = False,
        is_rename: object = False,
        filter_enforced: object = False,
        client_filter_authoritative: object = False,
        holds_sol: object = False,
        writes_balance: object = False,
        routes_sol: object = False,
    ) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            return live_name_registration.store_name_registration(
                conn,
                display=display,
                authority=authority,
                surname_in_catalog=surname_in_catalog,
                already_taken=already_taken,
                is_rename=is_rename,
                filter_enforced=filter_enforced,
                client_filter_authoritative=client_filter_authoritative,
                holds_sol=holds_sol,
                writes_balance=writes_balance,
                routes_sol=routes_sol,
            )

        return self._call(work)

    def store_canonical_identity_record(
        self,
        *,
        identity_id: object,
        identity_kind: object,
        canonical_name_display: object,
        canonical_name_key: object,
        status: object,
        current_key_id: object,
        anonymity_mode: object,
        trust_origin: object,
        canonical_surname_overlay: object = None,
        public_display_name: object = None,
        authoritative_display_name: object = None,
        display_badge_glyph: object = None,
        includes_private_key: object = False,
        name_is_proof: object = False,
        holds_sol: object = False,
        writes_balance: object = False,
        routes_sol: object = False,
    ) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            return live_canonical_identity_record.store_canonical_identity_record(
                conn,
                identity_id=identity_id,
                identity_kind=identity_kind,
                canonical_name_display=canonical_name_display,
                canonical_name_key=canonical_name_key,
                status=status,
                current_key_id=current_key_id,
                anonymity_mode=anonymity_mode,
                trust_origin=trust_origin,
                canonical_surname_overlay=canonical_surname_overlay,
                public_display_name=public_display_name,
                authoritative_display_name=authoritative_display_name,
                display_badge_glyph=display_badge_glyph,
                includes_private_key=includes_private_key,
                name_is_proof=name_is_proof,
                holds_sol=holds_sol,
                writes_balance=writes_balance,
                routes_sol=routes_sol,
            )

        return self._call(work)

    def store_surname_catalog_entry(
        self,
        *,
        surname_id: object,
        surname_display: object,
        surname_key: object,
        availability_mode: object,
        issued_to_identity_id: object = None,
        claims_new_registration: object = False,
        holds_sol: object = False,
        writes_balance: object = False,
        routes_sol: object = False,
    ) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            return live_surname_catalog_entry.store_surname_catalog_entry(
                conn,
                surname_id=surname_id,
                surname_display=surname_display,
                surname_key=surname_key,
                availability_mode=availability_mode,
                issued_to_identity_id=issued_to_identity_id,
                claims_new_registration=claims_new_registration,
                holds_sol=holds_sol,
                writes_balance=writes_balance,
                routes_sol=routes_sol,
            )

        return self._call(work)

    def store_registry_boundary(
        self,
        *,
        issues_session_token: object = False,
        tracks_room_membership: object = False,
        routes_messages: object = False,
        runs_plugins: object = False,
        tracks_world_location: object = False,
        private_key_local: object = True,
        names_are_proof: object = False,
        requires_klaw: object = False,
        holds_sol: object = False,
        writes_balance: object = False,
        routes_sol: object = False,
    ) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            return live_registry_boundary.store_registry_boundary(
                conn,
                issues_session_token=issues_session_token,
                tracks_room_membership=tracks_room_membership,
                routes_messages=routes_messages,
                runs_plugins=runs_plugins,
                tracks_world_location=tracks_world_location,
                private_key_local=private_key_local,
                names_are_proof=names_are_proof,
                requires_klaw=requires_klaw,
                holds_sol=holds_sol,
                writes_balance=writes_balance,
                routes_sol=routes_sol,
            )

        return self._call(work)

    def store_retention_minimization(
        self,
        *,
        retains_private_key: object = False,
        retains_plaintext_relay: object = False,
        retains_semantic_relay_content: object = False,
        retains_history_forever: object = False,
        logs_identity_where_session_suffices: object = False,
        merges_tracking_profile: object = False,
        holds_sol: object = False,
        writes_balance: object = False,
        routes_sol: object = False,
    ) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            return live_retention_minimization.store_retention_minimization(
                conn,
                retains_private_key=retains_private_key,
                retains_plaintext_relay=retains_plaintext_relay,
                retains_semantic_relay_content=retains_semantic_relay_content,
                retains_history_forever=retains_history_forever,
                logs_identity_where_session_suffices=logs_identity_where_session_suffices,
                merges_tracking_profile=merges_tracking_profile,
                holds_sol=holds_sol,
                writes_balance=writes_balance,
                routes_sol=routes_sol,
            )

        return self._call(work)

    def store_ip_retention(
        self,
        *,
        mode: object,
        node_sees_client_ip: object,
        node_sees_relay_ip: object,
        relay_sees_client_ip: object,
        claims_anonymity_from_relay: object,
        long_lived_history: object = False,
        permanent_dossier: object = False,
        blind_hides_identity: object = None,
        holds_sol: object = False,
        writes_balance: object = False,
        routes_sol: object = False,
    ) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            return live_ip_retention.store_ip_retention(
                conn,
                mode=mode,
                node_sees_client_ip=node_sees_client_ip,
                node_sees_relay_ip=node_sees_relay_ip,
                relay_sees_client_ip=relay_sees_client_ip,
                claims_anonymity_from_relay=claims_anonymity_from_relay,
                long_lived_history=long_lived_history,
                permanent_dossier=permanent_dossier,
                blind_hides_identity=blind_hides_identity,
                holds_sol=holds_sol,
                writes_balance=writes_balance,
                routes_sol=routes_sol,
            )

        return self._call(work)

    def store_retention_log(
        self,
        *,
        purpose: object,
        plaintext_dm: object = False,
        blind_identity_correlation: object = False,
        raw_ciphertext_dump: object = False,
        stable_ip_identity_pair: object = False,
        debug_explicit: object = False,
        debug_time_bounded: object = False,
        abuse_narrow: object = False,
        abuse_time_bounded: object = False,
        indefinite: object = False,
        holds_sol: object = False,
        writes_balance: object = False,
        routes_sol: object = False,
    ) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            return live_retention_log.store_retention_log(
                conn,
                purpose=purpose,
                plaintext_dm=plaintext_dm,
                blind_identity_correlation=blind_identity_correlation,
                raw_ciphertext_dump=raw_ciphertext_dump,
                stable_ip_identity_pair=stable_ip_identity_pair,
                debug_explicit=debug_explicit,
                debug_time_bounded=debug_time_bounded,
                abuse_narrow=abuse_narrow,
                abuse_time_bounded=abuse_time_bounded,
                indefinite=indefinite,
                holds_sol=holds_sol,
                writes_balance=writes_balance,
                routes_sol=routes_sol,
            )

        return self._call(work)

    def store_client_role(
        self,
        *,
        role: object,
        shape: object,
        assumes_one_renderer: object = False,
        assumes_one_media: object = False,
        assumes_one_world: object = False,
        assumes_one_economy: object = False,
        assumes_one_object: object = False,
        dm_kernel: object = False,
        holds_sol: object = False,
        writes_balance: object = False,
        routes_sol: object = False,
        includes_private_key: object = False,
    ) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            return live_client_role.store_client_role(
                conn,
                role=role,
                shape=shape,
                assumes_one_renderer=assumes_one_renderer,
                assumes_one_media=assumes_one_media,
                assumes_one_world=assumes_one_world,
                assumes_one_economy=assumes_one_economy,
                assumes_one_object=assumes_one_object,
                dm_kernel=dm_kernel,
                holds_sol=holds_sol,
                writes_balance=writes_balance,
                routes_sol=routes_sol,
                includes_private_key=includes_private_key,
            )

        return self._call(work)

    def store_presence_gate(
        self,
        *,
        presence_confirmed: object,
        visibility_confirmed: object,
        join_state: object,
        event_kind: object,
        confirmation_state: object,
        participant_room: object,
        event_room: object,
        broader_visibility: object = False,
        moderation_authority: object = False,
        anonymous_observation: object = False,
        holds_sol: object = False,
        writes_balance: object = False,
        routes_sol: object = False,
    ) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            return live_presence_gate.store_presence_gate(
                conn,
                presence_confirmed=presence_confirmed,
                visibility_confirmed=visibility_confirmed,
                join_state=join_state,
                event_kind=event_kind,
                confirmation_state=confirmation_state,
                participant_room=participant_room,
                event_room=event_room,
                broader_visibility=broader_visibility,
                moderation_authority=moderation_authority,
                anonymous_observation=anonymous_observation,
                holds_sol=holds_sol,
                writes_balance=writes_balance,
                routes_sol=routes_sol,
            )

        return self._call(work)

    def store_feature_manifest(
        self,
        *,
        permitted_channels: object,
        subscribed_channels: object,
        auto_install: object = False,
        subscribe_all: object = False,
        unauthorized_surface: object = False,
        explicit: object = True,
        additive: object = True,
        revocable: object = True,
        minimal: object = True,
        holds_sol: object = False,
        writes_balance: object = False,
        routes_sol: object = False,
    ) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            return live_feature_manifest.store_feature_manifest(
                conn,
                permitted_channels=permitted_channels,
                subscribed_channels=subscribed_channels,
                auto_install=auto_install,
                subscribe_all=subscribe_all,
                unauthorized_surface=unauthorized_surface,
                explicit=explicit,
                additive=additive,
                revocable=revocable,
                minimal=minimal,
                holds_sol=holds_sol,
                writes_balance=writes_balance,
                routes_sol=routes_sol,
            )

        return self._call(work)

    def store_client_context(
        self,
        *,
        client_context_ref: object,
        local_fields: object,
        leaks_klaw_session: object = False,
        treats_local_as_canonical: object = False,
        klaw_is_protocol: object = False,
        holds_sol: object = False,
        writes_balance: object = False,
        routes_sol: object = False,
        includes_private_key: object = False,
    ) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            return live_client_context.store_client_context(
                conn,
                client_context_ref=client_context_ref,
                local_fields=local_fields,
                leaks_klaw_session=leaks_klaw_session,
                treats_local_as_canonical=treats_local_as_canonical,
                klaw_is_protocol=klaw_is_protocol,
                holds_sol=holds_sol,
                writes_balance=writes_balance,
                routes_sol=routes_sol,
                includes_private_key=includes_private_key,
            )

        return self._call(work)

    def store_streaming_boundary(
        self,
        *,
        local_stream: object,
        cross_node_relay: object = False,
        embedded_in_protocol: object = False,
        node_owns_cadence: object = False,
        multiplex_required: object = False,
        pipes: object = 1,
        auth_contexts: object = 1,
        holds_sol: object = False,
        writes_balance: object = False,
        routes_sol: object = False,
    ) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            return live_streaming_boundary.store_streaming_boundary(
                conn,
                local_stream=local_stream,
                cross_node_relay=cross_node_relay,
                embedded_in_protocol=embedded_in_protocol,
                node_owns_cadence=node_owns_cadence,
                multiplex_required=multiplex_required,
                pipes=pipes,
                auth_contexts=auth_contexts,
                holds_sol=holds_sol,
                writes_balance=writes_balance,
                routes_sol=routes_sol,
            )

        return self._call(work)

    def store_relay_access(
        self,
        *,
        mode: object,
        direct_warned: object = False,
        protocol_billing: object = False,
        plugin_relay_required: object = False,
        universal_pipe: object = False,
        redesigns_client: object = False,
        holds_sol: object = False,
        writes_balance: object = False,
        routes_sol: object = False,
    ) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            return live_relay_access.store_relay_access(
                conn,
                mode=mode,
                direct_warned=direct_warned,
                protocol_billing=protocol_billing,
                plugin_relay_required=plugin_relay_required,
                universal_pipe=universal_pipe,
                redesigns_client=redesigns_client,
                holds_sol=holds_sol,
                writes_balance=writes_balance,
                routes_sol=routes_sol,
            )

        return self._call(work)

    def store_presence_heartbeat(
        self,
        *,
        liveness_owner: object,
        participant_controls: object,
        universal_heartbeat: object = False,
        raw_timing: object = False,
        holds_sol: object = False,
        writes_balance: object = False,
        routes_sol: object = False,
    ) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            return live_presence_heartbeat.store_presence_heartbeat(
                conn,
                liveness_owner=liveness_owner,
                participant_controls=participant_controls,
                universal_heartbeat=universal_heartbeat,
                raw_timing=raw_timing,
                holds_sol=holds_sol,
                writes_balance=writes_balance,
                routes_sol=routes_sol,
            )

        return self._call(work)

    def store_light_client_role(
        self,
        *,
        runs_without_klaw: object,
        headless: object,
        coupled_to_platform: object = False,
        renders_world: object = False,
        interprets_objects: object = False,
        enforces_economy: object = False,
        simulates_physics: object = False,
        registry_authority: object = False,
        invents_world_command: object = False,
        klaw_replaces_client: object = False,
        holds_sol: object = False,
        writes_balance: object = False,
        routes_sol: object = False,
    ) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            return live_light_client_role.store_light_client_role(
                conn,
                runs_without_klaw=runs_without_klaw,
                headless=headless,
                coupled_to_platform=coupled_to_platform,
                renders_world=renders_world,
                interprets_objects=interprets_objects,
                enforces_economy=enforces_economy,
                simulates_physics=simulates_physics,
                registry_authority=registry_authority,
                invents_world_command=invents_world_command,
                klaw_replaces_client=klaw_replaces_client,
                holds_sol=holds_sol,
                writes_balance=writes_balance,
                routes_sol=routes_sol,
            )

        return self._call(work)

    def store_subscription_gate(
        self,
        *,
        permitted: object,
        subscribed: object,
        hidden_only: object = False,
        balance_feed: object = False,
        kernel_dm: object = False,
        holds_sol: object = False,
        writes_balance: object = False,
        routes_sol: object = False,
    ) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            return live_subscription_gate.store_subscription_gate(
                conn,
                permitted=permitted,
                subscribed=subscribed,
                hidden_only=hidden_only,
                balance_feed=balance_feed,
                kernel_dm=kernel_dm,
                holds_sol=holds_sol,
                writes_balance=writes_balance,
                routes_sol=routes_sol,
            )

        return self._call(work)

    def store_plugin_install(
        self,
        *,
        required: object,
        signature_ok: object,
        operator_enables: object,
        policy: object,
        auto_install: object = False,
        silent_execute: object = False,
        alters_protocol: object = False,
        headless_auto: object = False,
        trust_match: object = False,
        sandboxed: object = False,
        policy_permits_auto: object = False,
        holds_sol: object = False,
        writes_balance: object = False,
        routes_sol: object = False,
    ) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            return live_plugin_install.store_plugin_install(
                conn,
                required=required,
                signature_ok=signature_ok,
                operator_enables=operator_enables,
                policy=policy,
                auto_install=auto_install,
                silent_execute=silent_execute,
                alters_protocol=alters_protocol,
                headless_auto=headless_auto,
                trust_match=trust_match,
                sandboxed=sandboxed,
                policy_permits_auto=policy_permits_auto,
                holds_sol=holds_sol,
                writes_balance=writes_balance,
                routes_sol=routes_sol,
            )

        return self._call(work)

    def store_client_storage(
        self,
        *,
        home: object,
        record_class: object,
        protocol_authority: object = False,
        registry_internals: object = False,
        room_authority: object = False,
        includes_private_key: object = False,
        unbounded: object = False,
        holds_sol: object = False,
        writes_balance: object = False,
        routes_sol: object = False,
    ) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            return live_client_storage.store_client_storage(
                conn,
                home=home,
                record_class=record_class,
                protocol_authority=protocol_authority,
                registry_internals=registry_internals,
                room_authority=room_authority,
                includes_private_key=includes_private_key,
                unbounded=unbounded,
                holds_sol=holds_sol,
                writes_balance=writes_balance,
                routes_sol=routes_sol,
            )

        return self._call(work)

    def store_inbox_collect(
        self,
        *,
        limit: object,
        pending: object,
        room_id: object = None,
        event_kinds: object = None,
        node_owns_backlog: object = False,
        force_full_read: object = False,
        high_volume_invalid: object = False,
        holds_sol: object = False,
        writes_balance: object = False,
        routes_sol: object = False,
        includes_private_key: object = False,
    ) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            return live_inbox_collect.store_inbox_collect(
                conn,
                limit=limit,
                pending=pending,
                room_id=room_id,
                event_kinds=event_kinds,
                node_owns_backlog=node_owns_backlog,
                force_full_read=force_full_read,
                high_volume_invalid=high_volume_invalid,
                holds_sol=holds_sol,
                writes_balance=writes_balance,
                routes_sol=routes_sol,
                includes_private_key=includes_private_key,
            )

        return self._call(work)

    def store_private_transport(
        self,
        *,
        traffic: object,
        kernel_dm: object = False,
        hold_mail: object = False,
        frozen_surface: object = False,
        picked_format: object = False,
        plaintext_wrap: object = False,
        mark_consumed: object = False,
        plugin_starts_process: object = False,
        core_dm_tool: object = False,
        default_dm_sub: object = False,
        holds_sol: object = False,
        writes_balance: object = False,
        routes_sol: object = False,
    ) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            return live_private_transport.store_private_transport(
                conn,
                traffic=traffic,
                kernel_dm=kernel_dm,
                hold_mail=hold_mail,
                frozen_surface=frozen_surface,
                picked_format=picked_format,
                plaintext_wrap=plaintext_wrap,
                mark_consumed=mark_consumed,
                plugin_starts_process=plugin_starts_process,
                core_dm_tool=core_dm_tool,
                default_dm_sub=default_dm_sub,
                holds_sol=holds_sol,
                writes_balance=writes_balance,
                routes_sol=routes_sol,
            )

        return self._call(work)

    def store_plugin_boundary(
        self,
        *,
        plugin_id: object,
        uses_engine_surface: object,
        edits_core_schema: object = False,
        edits_persistence: object = False,
        hidden_enforcement: object = False,
        changes_envelope: object = False,
        adds_core_table: object = False,
        custom_route: object = False,
        hardcoded_client: object = False,
        forces_private_transport: object = False,
        kernel_proposal: object = False,
        holds_sol: object = False,
        writes_balance: object = False,
        routes_sol: object = False,
    ) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            return live_plugin_boundary.store_plugin_boundary(
                conn,
                plugin_id=plugin_id,
                uses_engine_surface=uses_engine_surface,
                edits_core_schema=edits_core_schema,
                edits_persistence=edits_persistence,
                hidden_enforcement=hidden_enforcement,
                changes_envelope=changes_envelope,
                adds_core_table=adds_core_table,
                custom_route=custom_route,
                hardcoded_client=hardcoded_client,
                forces_private_transport=forces_private_transport,
                kernel_proposal=kernel_proposal,
                holds_sol=holds_sol,
                writes_balance=writes_balance,
                routes_sol=routes_sol,
            )

        return self._call(work)

    def store_plugin_sandbox_rule(
        self,
        *,
        plugin_id: object,
        execution_mode: object,
        sandbox_ready: object,
        modifies_core: object = False,
        reads_sibling: object = False,
        writes_outside: object = False,
        side_channel: object = False,
        runs_unsandboxed: object = False,
        holds_sol: object = False,
        writes_balance: object = False,
        routes_sol: object = False,
    ) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            return live_plugin_sandbox_rule.store_plugin_sandbox_rule(
                conn,
                plugin_id=plugin_id,
                execution_mode=execution_mode,
                sandbox_ready=sandbox_ready,
                modifies_core=modifies_core,
                reads_sibling=reads_sibling,
                writes_outside=writes_outside,
                side_channel=side_channel,
                runs_unsandboxed=runs_unsandboxed,
                holds_sol=holds_sol,
                writes_balance=writes_balance,
                routes_sol=routes_sol,
            )

        return self._call(work)

    def store_plugin_trust(
        self,
        *,
        plugin_id: object,
        trust_tier: object,
        execution_class: object,
        signed: object = False,
        marked_untrusted: object = False,
        cross_node_governance: object = False,
        holds_sol: object = False,
        writes_balance: object = False,
        routes_sol: object = False,
    ) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            return live_plugin_trust.store_plugin_trust(
                conn,
                plugin_id=plugin_id,
                trust_tier=trust_tier,
                execution_class=execution_class,
                signed=signed,
                marked_untrusted=marked_untrusted,
                cross_node_governance=cross_node_governance,
                holds_sol=holds_sol,
                writes_balance=writes_balance,
                routes_sol=routes_sol,
            )

        return self._call(work)

    def store_plugin_signal_subscribe(
        self,
        *,
        signal: object,
        scope: object,
        direct_handle: object = False,
        raw_stream: object = False,
        unrestricted: object = False,
        broad: object = False,
        unauthorized: object = False,
        holds_sol: object = False,
        writes_balance: object = False,
        routes_sol: object = False,
    ) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            return live_plugin_signal_subscribe.store_plugin_signal_subscribe(
                conn,
                signal=signal,
                scope=scope,
                direct_handle=direct_handle,
                raw_stream=raw_stream,
                unrestricted=unrestricted,
                broad=broad,
                unauthorized=unauthorized,
                holds_sol=holds_sol,
                writes_balance=writes_balance,
                routes_sol=routes_sol,
            )

        return self._call(work)

    def store_plugin_signal_privacy(
        self,
        *,
        signal: object,
        privacy: object,
        permission: object,
        has_permission: object,
        dumps_private: object = False,
        relaxes_baseline: object = False,
        holds_sol: object = False,
        writes_balance: object = False,
        routes_sol: object = False,
    ) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            return live_plugin_signal_privacy.store_plugin_signal_privacy(
                conn,
                signal=signal,
                privacy=privacy,
                permission=permission,
                has_permission=has_permission,
                dumps_private=dumps_private,
                relaxes_baseline=relaxes_baseline,
                holds_sol=holds_sol,
                writes_balance=writes_balance,
                routes_sol=routes_sol,
            )

        return self._call(work)

    def store_plugin_host_context(
        self,
        *,
        plugin_id: object,
        plugin_version: object,
        execution_mode: object,
        trust_tier: object,
        sandbox_backend: object,
        sandbox_status: object,
        data_dir: object,
        state_db_path: object,
        leaks_session: object = False,
        holds_sol: object = False,
        writes_balance: object = False,
        routes_sol: object = False,
    ) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            return live_plugin_host_context.store_plugin_host_context(
                conn,
                plugin_id=plugin_id,
                plugin_version=plugin_version,
                execution_mode=execution_mode,
                trust_tier=trust_tier,
                sandbox_backend=sandbox_backend,
                sandbox_status=sandbox_status,
                data_dir=data_dir,
                state_db_path=state_db_path,
                leaks_session=leaks_session,
                holds_sol=holds_sol,
                writes_balance=writes_balance,
                routes_sol=routes_sol,
            )

        return self._call(work)

    def store_plugin_host_action(
        self,
        *,
        action_id: object,
        target_room_id: object,
        assumes_final: object = False,
        hidden_call: object = False,
        bypasses_permission: object = False,
        holds_sol: object = False,
        writes_balance: object = False,
        routes_sol: object = False,
    ) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            return live_plugin_host_action.store_plugin_host_action(
                conn,
                action_id=action_id,
                target_room_id=target_room_id,
                assumes_final=assumes_final,
                hidden_call=hidden_call,
                bypasses_permission=bypasses_permission,
                holds_sol=holds_sol,
                writes_balance=writes_balance,
                routes_sol=routes_sol,
            )

        return self._call(work)

    def store_plugin_local_storage(
        self,
        *,
        plugin_id: object,
        data_dir: object,
        owns_schema: object = True,
        core_table: object = False,
        sibling_read: object = False,
        canonical_history: object = False,
        upgrade_specified: object = False,
        holds_sol: object = False,
        writes_balance: object = False,
        routes_sol: object = False,
    ) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            return live_plugin_local_storage.store_plugin_local_storage(
                conn,
                plugin_id=plugin_id,
                data_dir=data_dir,
                owns_schema=owns_schema,
                core_table=core_table,
                sibling_read=sibling_read,
                canonical_history=canonical_history,
                upgrade_specified=upgrade_specified,
                holds_sol=holds_sol,
                writes_balance=writes_balance,
                routes_sol=routes_sol,
            )

        return self._call(work)

    def store_plugin_lifecycle(
        self,
        *,
        event_kind: object,
        keeps_acting: object = False,
        resubscribes_without_permission: object = False,
        runs_unsandboxed: object = False,
        holds_sol: object = False,
        writes_balance: object = False,
        routes_sol: object = False,
    ) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            return live_plugin_lifecycle.store_plugin_lifecycle(
                conn,
                event_kind=event_kind,
                keeps_acting=keeps_acting,
                resubscribes_without_permission=resubscribes_without_permission,
                runs_unsandboxed=runs_unsandboxed,
                holds_sol=holds_sol,
                writes_balance=writes_balance,
                routes_sol=routes_sol,
            )

        return self._call(work)

    def store_plugin_envelope(
        self,
        *,
        envelope_type: object,
        correlation: object,
        opaque_body: object = True,
        predicts_ghost: object = False,
        dumps_body: object = False,
        holds_sol: object = False,
        writes_balance: object = False,
        routes_sol: object = False,
    ) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            return live_plugin_envelope.store_plugin_envelope(
                conn,
                envelope_type=envelope_type,
                correlation=correlation,
                opaque_body=opaque_body,
                predicts_ghost=predicts_ghost,
                dumps_body=dumps_body,
                holds_sol=holds_sol,
                writes_balance=writes_balance,
                routes_sol=routes_sol,
            )

        return self._call(work)

    def store_plugin_intercom(
        self,
        *,
        plugin_id: object,
        peer_plugin_id: object,
        surface: object,
        reads_sqlite: object = False,
        reads_config: object = False,
        imports_private: object = False,
        private_fs: object = False,
        holds_sol: object = False,
        writes_balance: object = False,
        routes_sol: object = False,
    ) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            return live_plugin_intercom.store_plugin_intercom(
                conn,
                plugin_id=plugin_id,
                peer_plugin_id=peer_plugin_id,
                surface=surface,
                reads_sqlite=reads_sqlite,
                reads_config=reads_config,
                imports_private=imports_private,
                private_fs=private_fs,
                holds_sol=holds_sol,
                writes_balance=writes_balance,
                routes_sol=routes_sol,
            )

        return self._call(work)

    def store_capability_badge(
        self,
        *,
        glyph: object,
        leased: object,
        installed: object,
        wearer_pays: object = False,
        grants_capability: object = False,
        is_item: object = False,
        is_balance: object = False,
        coupon: object = False,
        ad_bid: object = False,
        ends_lease_on_uninstall: object = False,
        holds_sol: object = False,
        writes_balance: object = False,
        routes_sol: object = False,
        calls_solana: object = False,
    ) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            return live_capability_badge.store_capability_badge(
                conn,
                glyph=glyph,
                leased=leased,
                installed=installed,
                wearer_pays=wearer_pays,
                grants_capability=grants_capability,
                is_item=is_item,
                is_balance=is_balance,
                coupon=coupon,
                ad_bid=ad_bid,
                ends_lease_on_uninstall=ends_lease_on_uninstall,
                holds_sol=holds_sol,
                writes_balance=writes_balance,
                routes_sol=routes_sol,
                calls_solana=calls_solana,
            )

        return self._call(work)

    def store_bouncer_decision(
        self,
        *,
        identity_id: object,
        room_id: object,
        on_denylist: object,
        on_allowlist: object,
        over_capacity: object,
        default_mode: object,
        sandbox_ready: object = True,
        permission_ready: object = True,
        raw_traffic: object = False,
        outside_storage: object = False,
        assumes_final: object = False,
        cross_node: object = False,
        holds_sol: object = False,
        writes_balance: object = False,
        routes_sol: object = False,
    ) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            return live_bouncer_decision.store_bouncer_decision(
                conn,
                identity_id=identity_id,
                room_id=room_id,
                on_denylist=on_denylist,
                on_allowlist=on_allowlist,
                over_capacity=over_capacity,
                default_mode=default_mode,
                sandbox_ready=sandbox_ready,
                permission_ready=permission_ready,
                raw_traffic=raw_traffic,
                outside_storage=outside_storage,
                assumes_final=assumes_final,
                cross_node=cross_node,
                holds_sol=holds_sol,
                writes_balance=writes_balance,
                routes_sol=routes_sol,
            )

        return self._call(work)

    def store_bouncer_contract(
        self,
        *,
        plugin_id: object,
        plugin_type: object,
        execution_mode: object,
        display_name: object,
        description: object,
        session: object,
        minimum_permission: object = "room.join_request_inspect",
        action_id: object = "room.allow_join",
        moderation_console: object = False,
        full_governance: object = False,
        group_federation: object = False,
        banlist_ui: object = False,
        reputation: object = False,
        needs_inspect: object = False,
        needs_unsubscribe: object = False,
        delivers_confirmation: object = False,
        assumes_final: object = False,
        installs: object = False,
        subscribes: object = False,
        decides: object = False,
        joins: object = False,
        holds_sol: object = False,
        writes_balance: object = False,
        routes_sol: object = False,
    ) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            return live_bouncer_contract.store_bouncer_contract(
                conn,
                plugin_id=plugin_id,
                plugin_type=plugin_type,
                execution_mode=execution_mode,
                display_name=display_name,
                description=description,
                session=session,
                minimum_permission=minimum_permission,
                action_id=action_id,
                moderation_console=moderation_console,
                full_governance=full_governance,
                group_federation=group_federation,
                banlist_ui=banlist_ui,
                reputation=reputation,
                needs_inspect=needs_inspect,
                needs_unsubscribe=needs_unsubscribe,
                delivers_confirmation=delivers_confirmation,
                assumes_final=assumes_final,
                installs=installs,
                subscribes=subscribes,
                decides=decides,
                joins=joins,
                holds_sol=holds_sol,
                writes_balance=writes_balance,
                routes_sol=routes_sol,
            )

        return self._call(work)

    def store_bouncer_storage(
        self,
        *,
        table: object,
        plugin_id: object,
        data_dir: object,
        file_name: object = "state.sqlite",
        columns: object = None,
        default_mode: object = None,
        capacity_limit: object = live_bouncer_storage.OMITTED,
        decision: object = None,
        reason: object = None,
        host_audit: object = False,
        core_table: object = False,
        opens: object = False,
        creates: object = False,
        outside_storage: object = False,
        confirms_join: object = False,
        joins: object = False,
        holds_sol: object = False,
        writes_balance: object = False,
        routes_sol: object = False,
    ) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            return live_bouncer_storage.store_bouncer_storage(
                conn,
                table=table,
                plugin_id=plugin_id,
                data_dir=data_dir,
                file_name=file_name,
                columns=columns,
                default_mode=default_mode,
                capacity_limit=capacity_limit,
                decision=decision,
                reason=reason,
                host_audit=host_audit,
                core_table=core_table,
                opens=opens,
                creates=creates,
                outside_storage=outside_storage,
                confirms_join=confirms_join,
                joins=joins,
                holds_sol=holds_sol,
                writes_balance=writes_balance,
                routes_sol=routes_sol,
            )

        return self._call(work)

    def store_bouncer_flow(
        self,
        *,
        steps: object,
        action_id: object,
        confirmation: object = False,
        delivered: object = False,
        executes: object = False,
        joins: object = False,
        holds_sol: object = False,
        writes_balance: object = False,
        routes_sol: object = False,
    ) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            return live_bouncer_flow.store_bouncer_flow(
                conn,
                steps=steps,
                action_id=action_id,
                confirmation=confirmation,
                delivered=delivered,
                executes=executes,
                joins=joins,
                holds_sol=holds_sol,
                writes_balance=writes_balance,
                routes_sol=routes_sol,
            )

        return self._call(work)

    def store_bouncer_lifecycle(
        self,
        *,
        event_kind: object,
        keeps_acting: object = False,
        resubscribes: object = False,
        permission_ready: object = False,
        flushes: object = False,
        closes_sqlite: object = False,
        exits_in_window: object = False,
        reduces: object = False,
        finishes_current: object = False,
        expensive: object = False,
        runs_unsandboxed: object = False,
        joins: object = False,
        holds_sol: object = False,
        writes_balance: object = False,
        routes_sol: object = False,
    ) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            return live_bouncer_lifecycle.store_bouncer_lifecycle(
                conn,
                event_kind=event_kind,
                keeps_acting=keeps_acting,
                resubscribes=resubscribes,
                permission_ready=permission_ready,
                flushes=flushes,
                closes_sqlite=closes_sqlite,
                exits_in_window=exits_in_window,
                reduces=reduces,
                finishes_current=finishes_current,
                expensive=expensive,
                runs_unsandboxed=runs_unsandboxed,
                joins=joins,
                holds_sol=holds_sol,
                writes_balance=writes_balance,
                routes_sol=routes_sol,
            )

        return self._call(work)

    def store_bouncer_acceptance(
        self,
        *,
        hidden_call: object = False,
        undocumented_signal: object = False,
        core_database: object = False,
        unsandboxed: object = False,
        side_channel: object = False,
        implemented: object = False,
        builds: object = False,
        joins: object = False,
        holds_sol: object = False,
        writes_balance: object = False,
        routes_sol: object = False,
    ) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            return live_bouncer_acceptance.store_bouncer_acceptance(
                conn,
                hidden_call=hidden_call,
                undocumented_signal=undocumented_signal,
                core_database=core_database,
                unsandboxed=unsandboxed,
                side_channel=side_channel,
                implemented=implemented,
                builds=builds,
                joins=joins,
                holds_sol=holds_sol,
                writes_balance=writes_balance,
                routes_sol=routes_sol,
            )

        return self._call(work)

    def store_inventory_type(
        self,
        *,
        plugin_id: object,
        definition_id: object,
        label: object,
        core_template: object = False,
        core_handler: object = False,
        built: object = False,
        handles: object = False,
        template_in_list: object = False,
        reject_unknown: object = False,
        joins: object = False,
        holds_sol: object = False,
        writes_balance: object = False,
        routes_sol: object = False,
    ) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            return live_inventory_type.store_inventory_type(
                conn,
                plugin_id=plugin_id,
                definition_id=definition_id,
                label=label,
                core_template=core_template,
                core_handler=core_handler,
                built=built,
                handles=handles,
                template_in_list=template_in_list,
                reject_unknown=reject_unknown,
                joins=joins,
                holds_sol=holds_sol,
                writes_balance=writes_balance,
                routes_sol=routes_sol,
            )

        return self._call(work)

    def store_inventory_stamp(
        self,
        *,
        plugin_id: object,
        definition_id: object,
        folder: object,
        entry_id: object,
        second_entry_id: object,
        content_hash: object,
        second_hash: object,
        plugin_on: object,
        caller_body: object = False,
        joins: object = False,
        holds_sol: object = False,
        writes_balance: object = False,
        routes_sol: object = False,
    ) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            return live_inventory_stamp.store_inventory_stamp(
                conn,
                plugin_id=plugin_id,
                definition_id=definition_id,
                folder=folder,
                entry_id=entry_id,
                second_entry_id=second_entry_id,
                content_hash=content_hash,
                second_hash=second_hash,
                plugin_on=plugin_on,
                caller_body=caller_body,
                joins=joins,
                holds_sol=holds_sol,
                writes_balance=writes_balance,
                routes_sol=routes_sol,
            )

        return self._call(work)

    def store_inventory_copy(
        self,
        *,
        action: object,
        entry_id: object,
        folder: object,
        destination_folder: object,
        result_entry_id: object,
        content_hash: object,
        result_hash: object,
        permissions: object,
        joins: object = False,
        holds_sol: object = False,
        writes_balance: object = False,
        routes_sol: object = False,
    ) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            return live_inventory_copy.store_inventory_copy(
                conn,
                action=action,
                entry_id=entry_id,
                folder=folder,
                destination_folder=destination_folder,
                result_entry_id=result_entry_id,
                content_hash=content_hash,
                result_hash=result_hash,
                permissions=permissions,
                joins=joins,
                holds_sol=holds_sol,
                writes_balance=writes_balance,
                routes_sol=routes_sol,
            )

        return self._call(work)

    def store_inventory_header(
        self,
        *,
        entry_id: object,
        folder: object,
        name: object,
        permissions: object,
        definition_id: object,
        plugin_id: object,
        content_hash: object,
        skeleton_folder: object,
        skeleton_count: object,
        personal_folder: object,
        includes_body: object = False,
        personal_in_skeleton: object = False,
        joins: object = False,
        holds_sol: object = False,
        writes_balance: object = False,
        routes_sol: object = False,
    ) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            return live_inventory_header.store_inventory_header(
                conn,
                entry_id=entry_id,
                folder=folder,
                name=name,
                permissions=permissions,
                definition_id=definition_id,
                plugin_id=plugin_id,
                content_hash=content_hash,
                skeleton_folder=skeleton_folder,
                skeleton_count=skeleton_count,
                personal_folder=personal_folder,
                includes_body=includes_body,
                personal_in_skeleton=personal_in_skeleton,
                joins=joins,
                holds_sol=holds_sol,
                writes_balance=writes_balance,
                routes_sol=routes_sol,
            )

        return self._call(work)

    def store_inventory_read(
        self,
        *,
        plugin_id: object,
        label: object,
        folder: object,
        step: object,
        opened: object,
        includes_template: object = False,
        includes_body: object = False,
        carries_bytes: object = False,
        joins: object = False,
        holds_sol: object = False,
        writes_balance: object = False,
        routes_sol: object = False,
    ) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            return live_inventory_read.store_inventory_read(
                conn,
                plugin_id=plugin_id,
                label=label,
                folder=folder,
                step=step,
                opened=opened,
                includes_template=includes_template,
                includes_body=includes_body,
                carries_bytes=carries_bytes,
                joins=joins,
                holds_sol=holds_sol,
                writes_balance=writes_balance,
                routes_sol=routes_sol,
            )

        return self._call(work)

    def store_inventory_edit(
        self,
        *,
        plugin_id: object,
        entry_id: object,
        other_entry_id: object,
        prior_hash: object,
        next_hash: object,
        other_hash: object,
        pointer_moved: object,
        new_body: object,
        plugin_on: object,
        joins: object = False,
        holds_sol: object = False,
        writes_balance: object = False,
        routes_sol: object = False,
    ) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            return live_inventory_edit.store_inventory_edit(
                conn,
                plugin_id=plugin_id,
                entry_id=entry_id,
                other_entry_id=other_entry_id,
                prior_hash=prior_hash,
                next_hash=next_hash,
                other_hash=other_hash,
                pointer_moved=pointer_moved,
                new_body=new_body,
                plugin_on=plugin_on,
                joins=joins,
                holds_sol=holds_sol,
                writes_balance=writes_balance,
                routes_sol=routes_sol,
            )

        return self._call(work)

    def store_inventory_document(
        self,
        *,
        plugin_id: object,
        definition_id: object,
        package_path: object,
        template_text: object,
        editor: object,
        installed: object,
        enabled: object,
        creates_package: object = False,
        joins: object = False,
        holds_sol: object = False,
        writes_balance: object = False,
        routes_sol: object = False,
    ) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            return live_inventory_document.store_inventory_document(
                conn,
                plugin_id=plugin_id,
                definition_id=definition_id,
                package_path=package_path,
                template_text=template_text,
                editor=editor,
                installed=installed,
                enabled=enabled,
                creates_package=creates_package,
                joins=joins,
                holds_sol=holds_sol,
                writes_balance=writes_balance,
                routes_sol=routes_sol,
            )

        return self._call(work)

    def store_inventory_type_gate(
        self,
        *,
        plugin_id: object,
        definition_id: object,
        owner_plugin_id: object,
        installed: object,
        enabled: object,
        entries_stay: object,
        bytes_readable: object,
        copy_stays: object,
        move_stays: object,
        create: object,
        edit: object,
        joins: object = False,
        holds_sol: object = False,
        writes_balance: object = False,
        routes_sol: object = False,
    ) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            return live_inventory_type_gate.store_inventory_type_gate(
                conn,
                plugin_id=plugin_id,
                definition_id=definition_id,
                owner_plugin_id=owner_plugin_id,
                installed=installed,
                enabled=enabled,
                entries_stay=entries_stay,
                bytes_readable=bytes_readable,
                copy_stays=copy_stays,
                move_stays=move_stays,
                create=create,
                edit=edit,
                joins=joins,
                holds_sol=holds_sol,
                writes_balance=writes_balance,
                routes_sol=routes_sol,
            )

        return self._call(work)

    def store_item_create(
        self,
        *,
        item_id: object,
        definition_id: object,
        owner_subject_id: object,
        possessor_subject_id: object,
        created_by_event_id: object,
        is_fungible: object,
        quantity: object,
        definition_exists: object,
        definition_may_mint: object,
        definition_type: object,
        location_type: object,
        location_ref: object,
    ) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            return live_item_create.store_item_create(
                conn,
                item_id=item_id,
                definition_id=definition_id,
                owner_subject_id=owner_subject_id,
                possessor_subject_id=possessor_subject_id,
                created_by_event_id=created_by_event_id,
                is_fungible=is_fungible,
                quantity=quantity,
                definition_exists=definition_exists,
                definition_may_mint=definition_may_mint,
                definition_type=definition_type,
                location_type=location_type,
                location_ref=location_ref,
            )

        return self._call(work)

    def store_item_lifecycle(
        self,
        *,
        item_id: object,
        from_state: object,
        to_state: object,
        authorized: object,
        is_fungible_changed: object,
        ordinary_transfer: object,
    ) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            return live_item_lifecycle.store_item_lifecycle(
                conn,
                item_id=item_id,
                from_state=from_state,
                to_state=to_state,
                authorized=authorized,
                is_fungible_changed=is_fungible_changed,
                ordinary_transfer=ordinary_transfer,
            )

        return self._call(work)

    def store_location_change(
        self,
        *,
        item_id: object,
        owner_subject_id: object,
        to_location_type: object,
        location_ref: object,
        owner_changed: object,
        lifecycle: object,
        actor_is_owner: object,
    ) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            return live_location_change.store_location_change(
                conn,
                item_id=item_id,
                owner_subject_id=owner_subject_id,
                to_location_type=to_location_type,
                location_ref=location_ref,
                owner_changed=owner_changed,
                lifecycle=lifecycle,
                actor_is_owner=actor_is_owner,
            )

        return self._call(work)

    def store_inventory_home(
        self,
        *,
        subject_id: object,
        home_id: object,
        world_default: object = False,
        collapses_roles: object = False,
        holds_sol: object = False,
        writes_balance: object = False,
        routes_sol: object = False,
    ) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            return live_inventory_home.store_inventory_home(
                conn,
                subject_id=subject_id,
                home_id=home_id,
                world_default=world_default,
                collapses_roles=collapses_roles,
                holds_sol=holds_sol,
                writes_balance=writes_balance,
                routes_sol=routes_sol,
            )

        return self._call(work)

    def store_vault_role(
        self,
        *,
        vault_id: object,
        role: object,
        becomes_owner: object = False,
        canonical_home: object = False,
        holds_sol: object = False,
        writes_balance: object = False,
        routes_sol: object = False,
    ) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            return live_vault_role.store_vault_role(
                conn,
                vault_id=vault_id,
                role=role,
                becomes_owner=becomes_owner,
                canonical_home=canonical_home,
                holds_sol=holds_sol,
                writes_balance=writes_balance,
                routes_sol=routes_sol,
            )

        return self._call(work)

    def store_vault_class(
        self,
        *,
        vault_id: object,
        vault_class: object,
        forever_after_sale: object = False,
        becomes_owner: object = False,
        holds_sol: object = False,
        writes_balance: object = False,
        routes_sol: object = False,
    ) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            return live_vault_class.store_vault_class(
                conn,
                vault_id=vault_id,
                vault_class=vault_class,
                forever_after_sale=forever_after_sale,
                becomes_owner=becomes_owner,
                holds_sol=holds_sol,
                writes_balance=writes_balance,
                routes_sol=routes_sol,
            )

        return self._call(work)

    def store_inventory_home_ref(
        self,
        *,
        subject_id: object,
        ref: object,
        shape: object = "abstract",
        stores_payload_bytes: object = False,
        rewrites_identity: object = False,
        holds_sol: object = False,
        writes_balance: object = False,
        routes_sol: object = False,
    ) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            return live_inventory_home_ref.store_inventory_home_ref(
                conn,
                subject_id=subject_id,
                ref=ref,
                shape=shape,
                stores_payload_bytes=stores_payload_bytes,
                rewrites_identity=rewrites_identity,
                holds_sol=holds_sol,
                writes_balance=writes_balance,
                routes_sol=routes_sol,
            )

        return self._call(work)

    def store_vault_handoff(
        self,
        *,
        owner_id: object,
        vault_id: object,
        world_id: object,
        delegated: object = "possession",
        session_ended: object = False,
        local_state_kept: object = False,
        ownership_moves: object = False,
        home_moves: object = False,
        holds_sol: object = False,
        writes_balance: object = False,
        routes_sol: object = False,
    ) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            return live_vault_handoff.store_vault_handoff(
                conn,
                owner_id=owner_id,
                vault_id=vault_id,
                world_id=world_id,
                delegated=delegated,
                session_ended=session_ended,
                local_state_kept=local_state_kept,
                ownership_moves=ownership_moves,
                home_moves=home_moves,
                holds_sol=holds_sol,
                writes_balance=writes_balance,
                routes_sol=routes_sol,
            )

        return self._call(work)

    def store_vault_delivery(
        self,
        *,
        item_id: object,
        mode: object,
        buyer_vault: object = False,
        temporary_custody: object = False,
        bytes_migrate: object = False,
        entitlement: object = False,
        merchant_forever: object = False,
        settles_sol: object = False,
        holds_sol: object = False,
        writes_balance: object = False,
        routes_sol: object = False,
    ) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            return live_vault_delivery.store_vault_delivery(
                conn,
                item_id=item_id,
                mode=mode,
                buyer_vault=buyer_vault,
                temporary_custody=temporary_custody,
                bytes_migrate=bytes_migrate,
                entitlement=entitlement,
                merchant_forever=merchant_forever,
                settles_sol=settles_sol,
                holds_sol=holds_sol,
                writes_balance=writes_balance,
                routes_sol=routes_sol,
            )

        return self._call(work)

    def store_vault_migration(
        self,
        *,
        subject_id: object,
        records_exportable: object = True,
        payload_refs_exportable: object = True,
        rewrites_history: object = False,
        blocked: object = False,
        reason: object = "",
        hostage: object = False,
        seamless_required: object = False,
        holds_sol: object = False,
        writes_balance: object = False,
        routes_sol: object = False,
    ) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            return live_vault_migration.store_vault_migration(
                conn,
                subject_id=subject_id,
                records_exportable=records_exportable,
                payload_refs_exportable=payload_refs_exportable,
                rewrites_history=rewrites_history,
                blocked=blocked,
                reason=reason,
                hostage=hostage,
                seamless_required=seamless_required,
                holds_sol=holds_sol,
                writes_balance=writes_balance,
                routes_sol=routes_sol,
            )

        return self._call(work)

    def store_vault_provider(
        self,
        *,
        provider_id: object,
        hosts_payload: object = True,
        explicit_custody: object = False,
        becomes_owner: object = False,
        transfers_without_authority: object = False,
        erases_history: object = False,
        remints: object = False,
        holds_sol: object = False,
        writes_balance: object = False,
        routes_sol: object = False,
    ) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            return live_vault_provider.store_vault_provider(
                conn,
                provider_id=provider_id,
                hosts_payload=hosts_payload,
                explicit_custody=explicit_custody,
                becomes_owner=becomes_owner,
                transfers_without_authority=transfers_without_authority,
                erases_history=erases_history,
                remints=remints,
                holds_sol=holds_sol,
                writes_balance=writes_balance,
                routes_sol=routes_sol,
            )

        return self._call(work)

    def store_vault_failure(
        self,
        *,
        home_id: object,
        failure: object,
        recovery: object = "export",
        destroys_canonical: object = False,
        steals_ownership: object = False,
        holds_sol: object = False,
        writes_balance: object = False,
        routes_sol: object = False,
    ) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            return live_vault_failure.store_vault_failure(
                conn,
                home_id=home_id,
                failure=failure,
                recovery=recovery,
                destroys_canonical=destroys_canonical,
                steals_ownership=steals_ownership,
                holds_sol=holds_sol,
                writes_balance=writes_balance,
                routes_sol=routes_sol,
            )

        return self._call(work)

    def store_vault_payload(
        self,
        *,
        record: object,
        durable: object = True,
        hot_forever: object = False,
        perfect_drm: object = False,
        lineage_routes_sol: object = False,
        holds_sol: object = False,
        writes_balance: object = False,
        routes_sol: object = False,
    ) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            return live_vault_payload.store_vault_payload(
                conn,
                record=record,
                durable=durable,
                hot_forever=hot_forever,
                perfect_drm=perfect_drm,
                lineage_routes_sol=lineage_routes_sol,
                holds_sol=holds_sol,
                writes_balance=writes_balance,
                routes_sol=routes_sol,
            )

        return self._call(work)

    def store_vault_topology(
        self,
        *,
        deployment_id: object,
        same_process: object = False,
        roles_distinct: object = True,
        world_redefines_authority: object = False,
        holds_sol: object = False,
        writes_balance: object = False,
        routes_sol: object = False,
    ) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            return live_vault_topology.store_vault_topology(
                conn,
                deployment_id=deployment_id,
                same_process=same_process,
                roles_distinct=roles_distinct,
                world_redefines_authority=world_redefines_authority,
                holds_sol=holds_sol,
                writes_balance=writes_balance,
                routes_sol=routes_sol,
            )

        return self._call(work)

    def store_persistence_trinity(
        self,
        *,
        subject_id: object,
        layer: object,
        stores_payload_bytes: object = False,
        becomes_owner: object = False,
        canonical_ownership: object = False,
        hosts_payload: object = False,
        holds_sol: object = False,
        writes_balance: object = False,
        routes_sol: object = False,
    ) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            return live_persistence_trinity.store_persistence_trinity(
                conn,
                subject_id=subject_id,
                layer=layer,
                stores_payload_bytes=stores_payload_bytes,
                becomes_owner=becomes_owner,
                canonical_ownership=canonical_ownership,
                hosts_payload=hosts_payload,
                holds_sol=holds_sol,
                writes_balance=writes_balance,
                routes_sol=routes_sol,
            )

        return self._call(work)

    def store_vault_nonloss(
        self,
        *,
        subject_id: object,
        exportable: object = True,
        self_host: object = False,
        user_chooses: object = True,
        world_only: object = False,
        trap_migration: object = False,
        apis_mandatory: object = False,
        holds_sol: object = False,
        writes_balance: object = False,
        routes_sol: object = False,
    ) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            return live_vault_nonloss.store_vault_nonloss(
                conn,
                subject_id=subject_id,
                exportable=exportable,
                self_host=self_host,
                user_chooses=user_chooses,
                world_only=world_only,
                trap_migration=trap_migration,
                apis_mandatory=apis_mandatory,
                holds_sol=holds_sol,
                writes_balance=writes_balance,
                routes_sol=routes_sol,
            )

        return self._call(work)

    def store_local_frame(
        self,
        *,
        subject_id: object,
        subject: object,
        frame: object = "local",
        unit: object = "meter",
        global_for_local: object = False,
        renderer_owned: object = False,
        holds_sol: object = False,
        writes_balance: object = False,
        routes_sol: object = False,
    ) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            return live_local_frame.store_local_frame(
                conn,
                subject_id=subject_id,
                subject=subject,
                frame=frame,
                unit=unit,
                global_for_local=global_for_local,
                renderer_owned=renderer_owned,
                holds_sol=holds_sol,
                writes_balance=writes_balance,
                routes_sol=routes_sol,
            )

        return self._call(work)

    def store_node_footprint(
        self,
        *,
        node_id: object,
        grid_id: object,
        horizontal_m: object,
        owned_vertical_m: object,
        air_m: object,
        mapped: object = False,
        map_required: object = False,
        holds_sol: object = False,
        writes_balance: object = False,
        routes_sol: object = False,
    ) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            return live_node_footprint.store_node_footprint(
                conn,
                node_id=node_id,
                grid_id=grid_id,
                horizontal_m=horizontal_m,
                owned_vertical_m=owned_vertical_m,
                air_m=air_m,
                mapped=mapped,
                map_required=map_required,
                holds_sol=holds_sol,
                writes_balance=writes_balance,
                routes_sol=routes_sol,
            )

        return self._call(work)

    def store_node_edge(
        self,
        *,
        user_id: object,
        event: object,
        blocked: object = False,
        eject: object = False,
        go_home: object = False,
        holds_sol: object = False,
        writes_balance: object = False,
        routes_sol: object = False,
    ) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            return live_node_edge.store_node_edge(
                conn,
                user_id=user_id,
                event=event,
                blocked=blocked,
                eject=eject,
                go_home=go_home,
                holds_sol=holds_sol,
                writes_balance=writes_balance,
                routes_sol=routes_sol,
            )

        return self._call(work)

    def store_chat_binding(
        self,
        *,
        participant_id: object,
        room_id: object,
        mode: object,
        target: object,
        presence_confirmed: object = False,
        pending_join: object = False,
        session_only: object = False,
        moderator: object = False,
        in_node_presence: object = False,
        location_shared: object = False,
        dm_as_room: object = False,
        holds_sol: object = False,
        writes_balance: object = False,
        routes_sol: object = False,
    ) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            return live_chat_binding.store_chat_binding(
                conn,
                participant_id=participant_id,
                room_id=room_id,
                mode=mode,
                target=target,
                presence_confirmed=presence_confirmed,
                pending_join=pending_join,
                session_only=session_only,
                moderator=moderator,
                in_node_presence=in_node_presence,
                location_shared=location_shared,
                dm_as_room=dm_as_room,
                holds_sol=holds_sol,
                writes_balance=writes_balance,
                routes_sol=routes_sol,
            )

        return self._call(work)

    def store_avatar_collision(
        self,
        *,
        room_id: object,
        mode: object,
        object_collision: object = False,
        holds_sol: object = False,
        writes_balance: object = False,
        routes_sol: object = False,
    ) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            return live_avatar_collision.store_avatar_collision(
                conn,
                room_id=room_id,
                mode=mode,
                object_collision=object_collision,
                holds_sol=holds_sol,
                writes_balance=writes_balance,
                routes_sol=routes_sol,
            )

        return self._call(work)

    def store_home_destination(
        self,
        *,
        user_id: object,
        destination_id: object,
        trigger: object,
        allowed: object = False,
        go_home: object = False,
        admin_only: object = False,
        holds_sol: object = False,
        writes_balance: object = False,
        routes_sol: object = False,
    ) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            return live_home_destination.store_home_destination(
                conn,
                user_id=user_id,
                destination_id=destination_id,
                trigger=trigger,
                allowed=allowed,
                go_home=go_home,
                admin_only=admin_only,
                holds_sol=holds_sol,
                writes_balance=writes_balance,
                routes_sol=routes_sol,
            )

        return self._call(work)

    def store_movement_cap(
        self,
        *,
        actor_id: object,
        subject: object,
        cap_mps: object,
        override: object = False,
        explicit_rule: object = False,
        holds_sol: object = False,
        writes_balance: object = False,
        routes_sol: object = False,
    ) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            return live_movement_cap.store_movement_cap(
                conn,
                actor_id=actor_id,
                subject=subject,
                cap_mps=cap_mps,
                override=override,
                explicit_rule=explicit_rule,
                holds_sol=holds_sol,
                writes_balance=writes_balance,
                routes_sol=routes_sol,
            )

        return self._call(work)

    def store_presence_consensus(
        self,
        *,
        node_id: object,
        presence_nonce: object,
        participant_ids: object,
        compared_nonce: object,
        room_ids: object = None,
        mismatch: object = False,
        grace: object = False,
        holds_sol: object = False,
        writes_balance: object = False,
        routes_sol: object = False,
    ) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            return live_presence_consensus.store_presence_consensus(
                conn,
                node_id=node_id,
                presence_nonce=presence_nonce,
                participant_ids=participant_ids,
                compared_nonce=compared_nonce,
                room_ids=room_ids,
                mismatch=mismatch,
                grace=grace,
                holds_sol=holds_sol,
                writes_balance=writes_balance,
                routes_sol=routes_sol,
            )

        return self._call(work)

    def store_portal_shape(
        self,
        *,
        portal_id: object,
        shape: object,
        symmetry: object = "matched",
        visual: object = "closed",
        traversal: object = "deactivated",
        placed_source: object = False,
        placed_dest: object = False,
        label_mode: object = "destination_room",
        open_means_traverse: object = False,
        holds_sol: object = False,
        writes_balance: object = False,
        routes_sol: object = False,
    ) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            return live_portal_shape.store_portal_shape(
                conn,
                portal_id=portal_id,
                shape=shape,
                symmetry=symmetry,
                visual=visual,
                traversal=traversal,
                placed_source=placed_source,
                placed_dest=placed_dest,
                label_mode=label_mode,
                open_means_traverse=open_means_traverse,
                holds_sol=holds_sol,
                writes_balance=writes_balance,
                routes_sol=routes_sol,
            )

        return self._call(work)

    def store_portal_limits(
        self,
        *,
        portal_id: object,
        cooldown_a: object,
        cooldown_b: object,
        capacity_a: object,
        capacity_b: object,
        effective_cooldown: object,
        effective_capacity: object,
        fee_on_sight: object = False,
        holds_sol: object = False,
        writes_balance: object = False,
        routes_sol: object = False,
    ) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            return live_portal_limits.store_portal_limits(
                conn,
                portal_id=portal_id,
                cooldown_a=cooldown_a,
                cooldown_b=cooldown_b,
                capacity_a=capacity_a,
                capacity_b=capacity_b,
                effective_cooldown=effective_cooldown,
                effective_capacity=effective_capacity,
                fee_on_sight=fee_on_sight,
                holds_sol=holds_sol,
                writes_balance=writes_balance,
                routes_sol=routes_sol,
            )

        return self._call(work)

    def store_portal_asset(
        self,
        *,
        portal_id: object,
        part_count: object,
        placing: object = False,
        room_edit: object = False,
        trade_before_signature: object = False,
        rent_balance: object = False,
        possession_places: object = False,
        attachment_changes_footprint: object = False,
        holds_sol: object = False,
        writes_balance: object = False,
        routes_sol: object = False,
    ) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            return live_portal_asset.store_portal_asset(
                conn,
                portal_id=portal_id,
                part_count=part_count,
                placing=placing,
                room_edit=room_edit,
                trade_before_signature=trade_before_signature,
                rent_balance=rent_balance,
                possession_places=possession_places,
                attachment_changes_footprint=attachment_changes_footprint,
                holds_sol=holds_sol,
                writes_balance=writes_balance,
                routes_sol=routes_sol,
            )

        return self._call(work)

    def store_map_visibility(
        self,
        *,
        node_id: object,
        scope: object,
        group_id: object = None,
        owner_id: object = None,
        core_renders: object = False,
        fog_of_war: object = False,
        holds_sol: object = False,
        writes_balance: object = False,
        routes_sol: object = False,
    ) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            return live_map_visibility.store_map_visibility(
                conn,
                node_id=node_id,
                scope=scope,
                group_id=group_id,
                owner_id=owner_id,
                core_renders=core_renders,
                fog_of_war=fog_of_war,
                holds_sol=holds_sol,
                writes_balance=writes_balance,
                routes_sol=routes_sol,
            )

        return self._call(work)

    def store_zone_overlay(
        self,
        *,
        zone_id: object,
        plugin_overlay: object = False,
        core_law: object = False,
        core_depends: object = False,
        holds_sol: object = False,
        writes_balance: object = False,
        routes_sol: object = False,
    ) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            return live_zone_overlay.store_zone_overlay(
                conn,
                zone_id=zone_id,
                plugin_overlay=plugin_overlay,
                core_law=core_law,
                core_depends=core_depends,
                holds_sol=holds_sol,
                writes_balance=writes_balance,
                routes_sol=routes_sol,
            )

        return self._call(work)

    def store_alh_role(
        self,
        *,
        subject_id: object,
        world_engine: object = False,
        marketplace: object = False,
        hardware_locked: object = False,
        outside_contract: object = False,
        holds_sol: object = False,
        writes_balance: object = False,
        routes_sol: object = False,
    ) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            return live_alh_role.store_alh_role(
                conn,
                subject_id=subject_id,
                world_engine=world_engine,
                marketplace=marketplace,
                hardware_locked=hardware_locked,
                outside_contract=outside_contract,
                holds_sol=holds_sol,
                writes_balance=writes_balance,
                routes_sol=routes_sol,
            )

        return self._call(work)

    def store_alh_manifest(
        self,
        *,
        bundle_id: object,
        bundle_version: object,
        creator_key_id: object,
        artifact_class: object,
        affordance_class: object,
        input_subscription: object,
        budget_request: object,
        fallback_mode: object,
        portable_logic_hash: object,
        backend_artifact_hash: object,
        created_at: object,
        signature_present: object = True,
        anonymous_blob: object = False,
        holds_sol: object = False,
        writes_balance: object = False,
        routes_sol: object = False,
    ) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            return live_alh_manifest.store_alh_manifest(
                conn,
                bundle_id=bundle_id,
                bundle_version=bundle_version,
                creator_key_id=creator_key_id,
                artifact_class=artifact_class,
                affordance_class=affordance_class,
                input_subscription=input_subscription,
                budget_request=budget_request,
                fallback_mode=fallback_mode,
                portable_logic_hash=portable_logic_hash,
                backend_artifact_hash=backend_artifact_hash,
                created_at=created_at,
                signature_present=signature_present,
                anonymous_blob=anonymous_blob,
                holds_sol=holds_sol,
                writes_balance=writes_balance,
                routes_sol=routes_sol,
            )

        return self._call(work)

    def store_alh_layers(
        self,
        *,
        bundle_id: object,
        has_manifest: object = True,
        has_portable_logic: object = True,
        has_backend: object = True,
        reject_one_backend: object = False,
        reject_family: object = False,
        holds_sol: object = False,
        writes_balance: object = False,
        routes_sol: object = False,
    ) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            return live_alh_layers.store_alh_layers(
                conn,
                bundle_id=bundle_id,
                has_manifest=has_manifest,
                has_portable_logic=has_portable_logic,
                has_backend=has_backend,
                reject_one_backend=reject_one_backend,
                reject_family=reject_family,
                holds_sol=holds_sol,
                writes_balance=writes_balance,
                routes_sol=routes_sol,
            )

        return self._call(work)

    def store_alh_identity(
        self,
        *,
        manifest_hash: object,
        portable_hash: object,
        backend_hash: object,
        creator_key_id: object,
        bundle_version: object,
        presented: object,
        executed: object,
        rejected: object,
        revoked: object,
        scope: object,
        holds_sol: object = False,
        writes_balance: object = False,
        routes_sol: object = False,
    ) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            return live_alh_identity.store_alh_identity(
                conn,
                manifest_hash=manifest_hash,
                portable_hash=portable_hash,
                backend_hash=backend_hash,
                creator_key_id=creator_key_id,
                bundle_version=bundle_version,
                presented=presented,
                executed=executed,
                rejected=rejected,
                revoked=revoked,
                scope=scope,
                holds_sol=holds_sol,
                writes_balance=writes_balance,
                routes_sol=routes_sol,
            )

        return self._call(work)

    def store_alh_signature(
        self,
        *,
        bundle_id: object,
        signed: object = True,
        manifest_signature: object = True,
        hashes_match: object = True,
        creator_key_active: object = True,
        universally_trusted: object = False,
        holds_sol: object = False,
        writes_balance: object = False,
        routes_sol: object = False,
    ) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            return live_alh_signature.store_alh_signature(
                conn,
                bundle_id=bundle_id,
                signed=signed,
                manifest_signature=manifest_signature,
                hashes_match=hashes_match,
                creator_key_active=creator_key_active,
                universally_trusted=universally_trusted,
                holds_sol=holds_sol,
                writes_balance=writes_balance,
                routes_sol=routes_sol,
            )

        return self._call(work)

    def store_alh_input_scope(
        self,
        *,
        bundle_id: object,
        signal: object,
        granted: object = True,
        room_graph: object = False,
        participant_enum: object = False,
        raw_identity: object = False,
        object_query: object = False,
        room_history: object = False,
        governor_decides: object = True,
        holds_sol: object = False,
        writes_balance: object = False,
        routes_sol: object = False,
    ) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            return live_alh_input_scope.store_alh_input_scope(
                conn,
                bundle_id=bundle_id,
                signal=signal,
                granted=granted,
                room_graph=room_graph,
                participant_enum=participant_enum,
                raw_identity=raw_identity,
                object_query=object_query,
                room_history=room_history,
                governor_decides=governor_decides,
                holds_sol=holds_sol,
                writes_balance=writes_balance,
                routes_sol=routes_sol,
            )

        return self._call(work)

    def store_alh_fallback(
        self,
        *,
        bundle_id: object,
        fallback_mode: object,
        reason: object,
        declared: object = True,
        improvised: object = False,
        holds_sol: object = False,
        writes_balance: object = False,
        routes_sol: object = False,
    ) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            return live_alh_fallback.store_alh_fallback(
                conn,
                bundle_id=bundle_id,
                fallback_mode=fallback_mode,
                reason=reason,
                declared=declared,
                improvised=improvised,
                holds_sol=holds_sol,
                writes_balance=writes_balance,
                routes_sol=routes_sol,
            )

        return self._call(work)

    def store_alh_budget(
        self,
        *,
        bundle_id: object,
        backend: object,
        tick_rate: object,
        time_slice: object,
        memory_budget: object,
        concurrency: object,
        requested: object = True,
        granted_by_governor: object = True,
        claims_hardware: object = False,
        premium_required: object = False,
        holds_sol: object = False,
        writes_balance: object = False,
        routes_sol: object = False,
    ) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            return live_alh_budget.store_alh_budget(
                conn,
                bundle_id=bundle_id,
                backend=backend,
                tick_rate=tick_rate,
                time_slice=time_slice,
                memory_budget=memory_budget,
                concurrency=concurrency,
                requested=requested,
                granted_by_governor=granted_by_governor,
                claims_hardware=claims_hardware,
                premium_required=premium_required,
                holds_sol=holds_sol,
                writes_balance=writes_balance,
                routes_sol=routes_sol,
            )

        return self._call(work)

    def store_alh_decision(
        self,
        *,
        bundle_id: object,
        state: object,
        observable: object = True,
        holds_sol: object = False,
        writes_balance: object = False,
        routes_sol: object = False,
    ) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            return live_alh_decision.store_alh_decision(
                conn,
                bundle_id=bundle_id,
                state=state,
                observable=observable,
                holds_sol=holds_sol,
                writes_balance=writes_balance,
                routes_sol=routes_sol,
            )

        return self._call(work)

    def store_alh_audit(
        self,
        *,
        manifest_hash: object,
        portable_hash: object,
        backend_hash: object,
        creator_key_id: object,
        input_surface: object,
        budget: object,
        fallback_path: object,
        decision_state: object,
        executed_at: object,
        replayed: object = False,
        global_repro: object = False,
        backend_matches: object = True,
        holds_sol: object = False,
        writes_balance: object = False,
        routes_sol: object = False,
    ) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            return live_alh_audit.store_alh_audit(
                conn,
                manifest_hash=manifest_hash,
                portable_hash=portable_hash,
                backend_hash=backend_hash,
                creator_key_id=creator_key_id,
                input_surface=input_surface,
                budget=budget,
                fallback_path=fallback_path,
                decision_state=decision_state,
                executed_at=executed_at,
                replayed=replayed,
                global_repro=global_repro,
                backend_matches=backend_matches,
                holds_sol=holds_sol,
                writes_balance=writes_balance,
                routes_sol=routes_sol,
            )

        return self._call(work)

    def store_alh_revocation(
        self,
        *,
        subject_id: object,
        scope: object,
        timing: object,
        public_network: object = True,
        continues_forever: object = False,
        kills_family: object = False,
        holds_sol: object = False,
        writes_balance: object = False,
        routes_sol: object = False,
    ) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            return live_alh_revocation.store_alh_revocation(
                conn,
                subject_id=subject_id,
                scope=scope,
                timing=timing,
                public_network=public_network,
                continues_forever=continues_forever,
                kills_family=kills_family,
                holds_sol=holds_sol,
                writes_balance=writes_balance,
                routes_sol=routes_sol,
            )

        return self._call(work)

    def store_alh_privacy(
        self,
        *,
        bundle_id: object,
        scoped_input: object = True,
        signals_auditable: object = True,
        identity_signal: object = False,
        identity_approved: object = False,
        signed: object = True,
        identity_recorded: object = True,
        fallback_present: object = True,
        bypass_node: object = False,
        bypass_relay: object = False,
        bypass_retention: object = False,
        bypass_client: object = False,
        holds_sol: object = False,
        writes_balance: object = False,
        routes_sol: object = False,
    ) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            return live_alh_privacy.store_alh_privacy(
                conn,
                bundle_id=bundle_id,
                scoped_input=scoped_input,
                signals_auditable=signals_auditable,
                identity_signal=identity_signal,
                identity_approved=identity_approved,
                signed=signed,
                identity_recorded=identity_recorded,
                fallback_present=fallback_present,
                bypass_node=bypass_node,
                bypass_relay=bypass_relay,
                bypass_retention=bypass_retention,
                bypass_client=bypass_client,
                holds_sol=holds_sol,
                writes_balance=writes_balance,
                routes_sol=routes_sol,
            )

        return self._call(work)

    def store_alh_portability(
        self,
        *,
        bundle_id: object,
        backend: object,
        many_backends: object = True,
        host_chooses: object = True,
        reject_backend_keep_fallback: object = True,
        cuda_is_protocol: object = False,
        premium_required: object = False,
        holds_sol: object = False,
        writes_balance: object = False,
        routes_sol: object = False,
    ) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            return live_alh_portability.store_alh_portability(
                conn,
                bundle_id=bundle_id,
                backend=backend,
                many_backends=many_backends,
                host_chooses=host_chooses,
                reject_backend_keep_fallback=reject_backend_keep_fallback,
                cuda_is_protocol=cuda_is_protocol,
                premium_required=premium_required,
                holds_sol=holds_sol,
                writes_balance=writes_balance,
                routes_sol=routes_sol,
            )

        return self._call(work)

    def store_shard_cost_origin(
        self,
        *,
        shard_id: object,
        measured_by_client: object = True,
        creator_declared: object = False,
        network_budget: object = False,
        authoritative_cost: object = False,
        holds_sol: object = False,
        writes_balance: object = False,
        routes_sol: object = False,
    ) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            return live_shard_cost_origin.store_shard_cost_origin(
                conn,
                shard_id=shard_id,
                measured_by_client=measured_by_client,
                creator_declared=creator_declared,
                network_budget=network_budget,
                authoritative_cost=authoritative_cost,
                holds_sol=holds_sol,
                writes_balance=writes_balance,
                routes_sol=routes_sol,
            )

        return self._call(work)

    def store_skeleton_forbidden(
        self,
        *,
        shard_id: object,
        field: object,
        present: object = True,
        ignored: object = True,
        used_for_budget: object = False,
        holds_sol: object = False,
        writes_balance: object = False,
        routes_sol: object = False,
    ) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            return live_skeleton_forbidden.store_skeleton_forbidden(
                conn,
                shard_id=shard_id,
                field=field,
                present=present,
                ignored=ignored,
                used_for_budget=used_for_budget,
                holds_sol=holds_sol,
                writes_balance=writes_balance,
                routes_sol=routes_sol,
            )

        return self._call(work)

    def store_skeleton_intent(
        self,
        *,
        shard_id: object,
        intended_quality_tier: object = "",
        creator_notes: object = "",
        parsed_for_budget: object = False,
        allocates_resources: object = False,
        holds_sol: object = False,
        writes_balance: object = False,
        routes_sol: object = False,
    ) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            return live_skeleton_intent.store_skeleton_intent(
                conn,
                shard_id=shard_id,
                intended_quality_tier=intended_quality_tier,
                creator_notes=creator_notes,
                parsed_for_budget=parsed_for_budget,
                allocates_resources=allocates_resources,
                holds_sol=holds_sol,
                writes_balance=writes_balance,
                routes_sol=routes_sol,
            )

        return self._call(work)

    def store_static_inspection(
        self,
        *,
        shard_hash: object,
        parameter_count: object,
        file_bytes: object,
        quantization: object,
        architecture_fingerprint: object,
        from_weights: object = True,
        from_skeleton: object = False,
        holds_sol: object = False,
        writes_balance: object = False,
        routes_sol: object = False,
    ) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            return live_static_inspection.store_static_inspection(
                conn,
                shard_hash=shard_hash,
                parameter_count=parameter_count,
                file_bytes=file_bytes,
                quantization=quantization,
                architecture_fingerprint=architecture_fingerprint,
                from_weights=from_weights,
                from_skeleton=from_skeleton,
                holds_sol=holds_sol,
                writes_balance=writes_balance,
                routes_sol=routes_sol,
            )

        return self._call(work)

    def store_live_benchmark(
        self,
        *,
        shard_hash: object,
        hardware_fingerprint: object,
        sample_count: object,
        median_ms: object,
        p95_ms: object,
        peak_vram_mb: object,
        shared: object = False,
        holds_sol: object = False,
        writes_balance: object = False,
        routes_sol: object = False,
    ) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            return live_live_benchmark.store_live_benchmark(
                conn,
                shard_hash=shard_hash,
                hardware_fingerprint=hardware_fingerprint,
                sample_count=sample_count,
                median_ms=median_ms,
                p95_ms=p95_ms,
                peak_vram_mb=peak_vram_mb,
                shared=shared,
                holds_sol=holds_sol,
                writes_balance=writes_balance,
                routes_sol=routes_sol,
            )

        return self._call(work)

    def store_benchmark_cache(
        self,
        *,
        shard_hash: object,
        hardware_fingerprint: object,
        private: object = True,
        shared: object = False,
        hash_changed: object = False,
        hardware_changed: object = False,
        rebenchmark: object = False,
        holds_sol: object = False,
        writes_balance: object = False,
        routes_sol: object = False,
    ) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            return live_benchmark_cache.store_benchmark_cache(
                conn,
                shard_hash=shard_hash,
                hardware_fingerprint=hardware_fingerprint,
                private=private,
                shared=shared,
                hash_changed=hash_changed,
                hardware_changed=hardware_changed,
                rebenchmark=rebenchmark,
                holds_sol=holds_sol,
                writes_balance=writes_balance,
                routes_sol=routes_sol,
            )

        return self._call(work)

    def store_render_decision(
        self,
        *,
        shard_id: object,
        fits_policy: object,
        user_override: object = False,
        live: object = False,
        ghost: object = False,
        ghost_available: object = True,
        holds_sol: object = False,
        writes_balance: object = False,
        routes_sol: object = False,
    ) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            return live_render_decision.store_render_decision(
                conn,
                shard_id=shard_id,
                fits_policy=fits_policy,
                user_override=user_override,
                live=live,
                ghost=ghost,
                ghost_available=ghost_available,
                holds_sol=holds_sol,
                writes_balance=writes_balance,
                routes_sol=routes_sol,
            )

        return self._call(work)

    def store_local_render_policy(
        self,
        *,
        client_id: object,
        max_shard_inference_ms: object,
        max_shard_vram_mb: object,
        max_concurrent_shards: object,
        max_total_vram_mb: object,
        quantization_allowlist: object,
        trusted_creators: object,
        user_editable: object = True,
        protocol_numbers: object = False,
        ghost_always: object = True,
        holds_sol: object = False,
        writes_balance: object = False,
        routes_sol: object = False,
    ) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            return live_local_render_policy.store_local_render_policy(
                conn,
                client_id=client_id,
                max_shard_inference_ms=max_shard_inference_ms,
                max_shard_vram_mb=max_shard_vram_mb,
                max_concurrent_shards=max_concurrent_shards,
                max_total_vram_mb=max_total_vram_mb,
                quantization_allowlist=quantization_allowlist,
                trusted_creators=trusted_creators,
                user_editable=user_editable,
                protocol_numbers=protocol_numbers,
                ghost_always=ghost_always,
                holds_sol=holds_sol,
                writes_balance=writes_balance,
                routes_sol=routes_sol,
            )

        return self._call(work)

    def store_room_prediction(
        self,
        *,
        room_id: object,
        unseen_count: object,
        static_first: object = True,
        benchmark_all_first: object = False,
        ghost_until_measured: object = True,
        holds_sol: object = False,
        writes_balance: object = False,
        routes_sol: object = False,
    ) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            return live_room_prediction.store_room_prediction(
                conn,
                room_id=room_id,
                unseen_count=unseen_count,
                static_first=static_first,
                benchmark_all_first=benchmark_all_first,
                ghost_until_measured=ghost_until_measured,
                holds_sol=holds_sol,
                writes_balance=writes_balance,
                routes_sol=routes_sol,
            )

        return self._call(work)

    def store_benchmark_threat(
        self,
        *,
        shard_hash: object,
        attack: object,
        ghost: object = True,
        blacklist: object = False,
        remeasure: object = False,
        within_policy: object = True,
        holds_sol: object = False,
        writes_balance: object = False,
        routes_sol: object = False,
    ) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            return live_benchmark_threat.store_benchmark_threat(
                conn,
                shard_hash=shard_hash,
                attack=attack,
                ghost=ghost,
                blacklist=blacklist,
                remeasure=remeasure,
                within_policy=within_policy,
                holds_sol=holds_sol,
                writes_balance=writes_balance,
                routes_sol=routes_sol,
            )

        return self._call(work)

    def store_benchmark_isolation(
        self,
        *,
        shard_hash: object,
        renders_shards: object,
        sandboxed: object = True,
        untrusted: object = True,
        shares_results: object = False,
        signed_share: object = False,
        measurement_required: object = True,
        holds_sol: object = False,
        writes_balance: object = False,
        routes_sol: object = False,
    ) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            return live_benchmark_isolation.store_benchmark_isolation(
                conn,
                shard_hash=shard_hash,
                renders_shards=renders_shards,
                sandboxed=sandboxed,
                untrusted=untrusted,
                shares_results=shares_results,
                signed_share=signed_share,
                measurement_required=measurement_required,
                holds_sol=holds_sol,
                writes_balance=writes_balance,
                routes_sol=routes_sol,
            )

        return self._call(work)

    def store_shard_economy(
        self,
        *,
        shard_id: object,
        enforced: object = False,
        pays_efficiency: object = False,
        locks_out: object = False,
        same_game_state: object = True,
        holds_sol: object = False,
        writes_balance: object = False,
        routes_sol: object = False,
    ) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            return live_shard_economy.store_shard_economy(
                conn,
                shard_id=shard_id,
                enforced=enforced,
                pays_efficiency=pays_efficiency,
                locks_out=locks_out,
                same_game_state=same_game_state,
                holds_sol=holds_sol,
                writes_balance=writes_balance,
                routes_sol=routes_sol,
            )

        return self._call(work)

    def store_shard_open(
        self,
        *,
        question: object,
        enabled: object = False,
        used_for_budget: object = False,
        in_scope: object = False,
        schema_locked: object = False,
        holds_sol: object = False,
        writes_balance: object = False,
        routes_sol: object = False,
    ) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            return live_shard_open.store_shard_open(
                conn,
                question=question,
                enabled=enabled,
                used_for_budget=used_for_budget,
                in_scope=in_scope,
                schema_locked=schema_locked,
                holds_sol=holds_sol,
                writes_balance=writes_balance,
                routes_sol=routes_sol,
            )

        return self._call(work)

    def store_skeleton_core(
        self,
        *,
        truth: object,
        deterministic: object = True,
        agent_legible: object = True,
        bounded: object = True,
        permission_safe: object = True,
        low_noise: object = True,
    ) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            return live_skeleton_core.store_skeleton_core(
                conn,
                truth=truth,
                deterministic=deterministic,
                agent_legible=agent_legible,
                bounded=bounded,
                permission_safe=permission_safe,
                low_noise=low_noise,
            )

        return self._call(work)

    def store_skeleton_goal(
        self,
        *,
        concern: object,
    ) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            return live_skeleton_goal.store_skeleton_goal(
                conn,
                concern=concern,
            )

        return self._call(work)

    def store_skeleton_plugin_boundary(
        self,
        *,
        feature: object,
    ) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            return live_skeleton_plugin_boundary.store_skeleton_plugin_boundary(
                conn,
                feature=feature,
            )

        return self._call(work)

    def store_skeleton_move_ops(
        self,
        *,
        operation: object,
        form: object = None,
    ) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            return live_skeleton_move_ops.store_skeleton_move_ops(
                conn,
                operation=operation,
                form=form,
            )

        return self._call(work)

    def store_skeleton_move_validation(
        self,
        *,
        outcome: object,
        reason: object = None,
    ) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            return live_skeleton_move_validation.store_skeleton_move_validation(
                conn,
                outcome=outcome,
                reason=reason,
            )

        return self._call(work)

    def store_skeleton_determinism(
        self,
        *,
        current_room: object,
        prior_room: object,
        transition: object,
        kind: object,
    ) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            return live_skeleton_determinism.store_skeleton_determinism(
                conn,
                current_room=current_room,
                prior_room=prior_room,
                transition=transition,
                kind=kind,
            )

        return self._call(work)

    def store_skeleton_room_authoring(
        self,
        *,
        operation: object,
        room_id: object,
        node_id: object,
        title: object,
        authority: object,
        geometry: object,
        access_envelope: object,
        created_at: object,
        updated_at: object,
        legal: object,
        overlap: object = False,
    ) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            return live_skeleton_room_authoring.store_skeleton_room_authoring(
                conn,
                operation=operation,
                room_id=room_id,
                node_id=node_id,
                title=title,
                authority=authority,
                geometry=geometry,
                access_envelope=access_envelope,
                created_at=created_at,
                updated_at=updated_at,
                legal=legal,
                overlap=overlap,
            )

        return self._call(work)

    def store_skeleton_topology(
        self,
        *,
        permitted: object,
        overlap: object,
        blocking_boundary: object,
        on_grid: object,
        adjacency_claimed_traversable: object,
        resolution_determinate: object,
        client_only: object,
    ) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            return live_skeleton_topology.store_skeleton_topology(
                conn,
                permitted=permitted,
                overlap=overlap,
                blocking_boundary=blocking_boundary,
                on_grid=on_grid,
                adjacency_claimed_traversable=adjacency_claimed_traversable,
                resolution_determinate=resolution_determinate,
                client_only=client_only,
            )

        return self._call(work)

    def store_skeleton_portal(
        self,
        *,
        portal_id: object,
        portal_pair_id: object,
        source_room_id: object,
        destination_ref: object,
        source_anchor: object,
        destination_anchor: object,
        shape_type: object,
        shape_payload: object,
        activation_state: object,
        access_mode: object,
        status: object,
        boundary_passable: object,
        both_ends_placed: object,
        destination_open: object,
        crossing: object,
    ) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            return live_skeleton_portal.store_skeleton_portal(
                conn,
                portal_id=portal_id,
                portal_pair_id=portal_pair_id,
                source_room_id=source_room_id,
                destination_ref=destination_ref,
                source_anchor=source_anchor,
                destination_anchor=destination_anchor,
                shape_type=shape_type,
                shape_payload=shape_payload,
                activation_state=activation_state,
                access_mode=access_mode,
                status=status,
                boundary_passable=boundary_passable,
                both_ends_placed=both_ends_placed,
                destination_open=destination_open,
                crossing=crossing,
            )

        return self._call(work)

    def store_skeleton_portal_result(
        self,
        *,
        operation: object,
        destination_room: object = None,
        destination_anchor: object = None,
        source_portal: object = None,
        destination_portal: object = None,
        rule_applied: object = None,
        both_ends_placed: object = False,
        fee: object = None,
    ) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            return live_skeleton_portal_result.store_skeleton_portal_result(
                conn,
                operation=operation,
                destination_room=destination_room,
                destination_anchor=destination_anchor,
                source_portal=source_portal,
                destination_portal=destination_portal,
                rule_applied=rule_applied,
                both_ends_placed=both_ends_placed,
                fee=fee,
            )

        return self._call(work)

    def store_skeleton_scene(
        self,
        *,
        has_room: object,
        has_participants: object,
        has_portals: object,
        has_objects: object,
        has_occupancy: object,
        form: object,
    ) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            return live_skeleton_scene.store_skeleton_scene(
                conn,
                has_room=has_room,
                has_participants=has_participants,
                has_portals=has_portals,
                has_objects=has_objects,
                has_occupancy=has_occupancy,
                form=form,
            )

        return self._call(work)

    def store_skeleton_commands(
        self,
        *,
        action: object,
        mcp_required: object = False,
    ) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            return live_skeleton_commands.store_skeleton_commands(
                conn,
                action=action,
                mcp_required=mcp_required,
            )

        return self._call(work)

    def store_skeleton_acceptance(
        self,
        *,
        case: object,
        reason: object = None,
        compact: object = True,
        distinct: object = True,
    ) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            return live_skeleton_acceptance.store_skeleton_acceptance(
                conn,
                case=case,
                reason=reason,
                compact=compact,
                distinct=distinct,
            )

        return self._call(work)

    def store_speech_position(
        self,
        *,
        utterance: object,
        category: object,
    ) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            return live_speech_position.store_speech_position(
                conn,
                utterance=utterance,
                category=category,
            )

        return self._call(work)

    def store_speech_enforcement(
        self,
        *,
        conduct: object,
    ) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            return live_speech_enforcement.store_speech_enforcement(
                conn,
                conduct=conduct,
            )

        return self._call(work)

    def store_speech_ideology(
        self,
        *,
        trigger: object,
        legal_ground: object,
    ) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            return live_speech_ideology.store_speech_ideology(
                conn,
                trigger=trigger,
                legal_ground=legal_ground,
            )

        return self._call(work)

    def store_speech_sovereignty(
        self,
        *,
        local_policy: object,
        claims_universal_safe_space: object,
        foreign_network: object,
    ) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            return live_speech_sovereignty.store_speech_sovereignty(
                conn,
                local_policy=local_policy,
                claims_universal_safe_space=claims_universal_safe_space,
                foreign_network=foreign_network,
            )

        return self._call(work)

    def store_speech_participation(
        self,
        *,
        action: object,
        target: object,
        ground: object,
        private_world_remains: object,
    ) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            return live_speech_participation.store_speech_participation(
                conn,
                action=action,
                target=target,
                ground=ground,
                private_world_remains=private_world_remains,
            )

        return self._call(work)

    def store_speech_jurisdiction(
        self,
        *,
        replaces_police: object,
        foreign_norm_binding: object,
        treated_as_legal_advice: object,
        own_grid_allowed: object,
    ) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            return live_speech_jurisdiction.store_speech_jurisdiction(
                conn,
                replaces_police=replaces_police,
                foreign_norm_binding=foreign_norm_binding,
                treated_as_legal_advice=treated_as_legal_advice,
                own_grid_allowed=own_grid_allowed,
            )

        return self._call(work)

    def store_operator_standing(
        self,
        *,
        scope: object,
        subject_to_terms: object,
    ) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            return live_operator_standing.store_operator_standing(
                conn,
                scope=scope,
                subject_to_terms=subject_to_terms,
            )

        return self._call(work)

    def store_badge_operator(
        self,
        *,
        action: object,
    ) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            return live_badge_operator.store_badge_operator(
                conn,
                action=action,
            )

        return self._call(work)

    def store_badge_holder(
        self,
        *,
        action: object,
        holds_badge: object,
    ) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            return live_badge_holder.store_badge_holder(
                conn,
                action=action,
                holds_badge=holds_badge,
            )

        return self._call(work)

    def store_local_decoration(
        self,
        *,
        kind: object,
        presented_as_canonical: object,
        distinguishable: object,
        profile_scope: object,
    ) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            return live_local_decoration.store_local_decoration(
                conn,
                kind=kind,
                presented_as_canonical=presented_as_canonical,
                distinguishable=distinguishable,
                profile_scope=profile_scope,
            )

        return self._call(work)

    def store_presentation_spoof(
        self,
        *,
        shows_ungranted: object,
        shows_apis_on_nonofficial: object,
        local_as_canonical_honor: object,
    ) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            return live_presentation_spoof.store_presentation_spoof(
                conn,
                shows_ungranted=shows_ungranted,
                shows_apis_on_nonofficial=shows_apis_on_nonofficial,
                local_as_canonical_honor=local_as_canonical_honor,
            )

        return self._call(work)

    def store_staff_entry(
        self,
        *,
        credential_only: object,
        live_grant: object,
        action: object,
        foreign_network: object,
    ) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            return live_staff_entry.store_staff_entry(
                conn,
                credential_only=credential_only,
                live_grant=live_grant,
                action=action,
                foreign_network=foreign_network,
            )

        return self._call(work)

    def store_operator_enforcement(
        self,
        *,
        outcome: object,
        trust_manipulation: object,
        future_term: object,
    ) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            return live_operator_enforcement.store_operator_enforcement(
                conn,
                outcome=outcome,
                trust_manipulation=trust_manipulation,
                future_term=future_term,
            )

        return self._call(work)

    def store_runtime_duty(
        self,
        *,
        duty: object,
    ) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            return live_runtime_duty.store_runtime_duty(
                conn,
                duty=duty,
            )

        return self._call(work)

    def store_runtime_login(
        self,
        *,
        step: object,
        identity_resolved: object,
        replay_protected: object,
        manifest_filtered: object,
        delivers_room_events: object,
    ) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            return live_runtime_login.store_runtime_login(
                conn,
                step=step,
                identity_resolved=identity_resolved,
                replay_protected=replay_protected,
                manifest_filtered=manifest_filtered,
                delivers_room_events=delivers_room_events,
            )

        return self._call(work)

    def store_runtime_room(
        self,
        *,
        action: object,
        status: object,
    ) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            return live_runtime_room.store_runtime_room(
                conn,
                action=action,
                status=status,
            )

        return self._call(work)

    def store_runtime_visibility(
        self,
        *,
        viewer: object,
        scope: object,
        visible: object,
        advertised: object,
    ) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            return live_runtime_visibility.store_runtime_visibility(
                conn,
                viewer=viewer,
                scope=scope,
                visible=visible,
                advertised=advertised,
            )

        return self._call(work)

    def store_runtime_required_plugin(
        self,
        *,
        enforcement: object,
        installed: object,
        trusted: object,
    ) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            return live_runtime_required_plugin.store_runtime_required_plugin(
                conn,
                enforcement=enforcement,
                installed=installed,
                trusted=trusted,
            )

        return self._call(work)

    def store_runtime_ghost(
        self,
        *,
        same_identity: object,
        same_room: object,
        active_memberships: object,
        shared_heartbeat_required: object,
    ) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            return live_runtime_ghost.store_runtime_ghost(
                conn,
                same_identity=same_identity,
                same_room=same_room,
                active_memberships=active_memberships,
                shared_heartbeat_required=shared_heartbeat_required,
            )

        return self._call(work)

    def store_runtime_avatar(
        self,
        *,
        claim: object,
    ) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            return live_runtime_avatar.store_runtime_avatar(
                conn,
                claim=claim,
            )

        return self._call(work)

    def store_runtime_message(
        self,
        *,
        kind: object,
        stores_readable_body: object,
        auth_valid: object,
    ) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            return live_runtime_message.store_runtime_message(
                conn,
                kind=kind,
                stores_readable_body=stores_readable_body,
                auth_valid=auth_valid,
            )

        return self._call(work)

    def store_runtime_object(
        self,
        *,
        subject: object,
        interprets_state: object,
        applies_physics: object,
        renders: object,
    ) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            return live_runtime_object.store_runtime_object(
                conn,
                subject=subject,
                interprets_state=interprets_state,
                applies_physics=applies_physics,
                renders=renders,
            )

        return self._call(work)

    def store_runtime_artifact(
        self,
        *,
        action: object,
        lock_held: object,
        presence_implies_write: object,
    ) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            return live_runtime_artifact.store_runtime_artifact(
                conn,
                action=action,
                lock_held=lock_held,
                presence_implies_write=presence_implies_write,
            )

        return self._call(work)

    def store_runtime_subscription(
        self,
        *,
        channel: object,
        subscribed: object,
        pushed: object,
        relayed: object,
        mirrored: object,
    ) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            return live_runtime_subscription.store_runtime_subscription(
                conn,
                channel=channel,
                subscribed=subscribed,
                pushed=pushed,
                relayed=relayed,
                mirrored=mirrored,
            )

        return self._call(work)

    def store_runtime_commerce(
        self,
        *,
        method: object,
    ) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            return live_runtime_commerce.store_runtime_commerce(
                conn,
                method=method,
            )

        return self._call(work)

    def store_runtime_constraint(
        self,
        *,
        claim: object,
    ) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            return live_runtime_constraint.store_runtime_constraint(
                conn,
                claim=claim,
            )

        return self._call(work)

    def store_plugin_code_share(
        self,
        *,
        plugin_id: object,
        owner_id: object,
        room_id: object,
        artifact_id: object,
        placer_role: object,
        placer_id: object,
        collaborator_id: object,
        inspector: object,
        permission: object,
        source_bundle: object,
        owned: object,
        ordinary_artifact: object,
        single_writer: object,
        many_collaborators: object,
        other_writer: object,
        author_id: object = None,
        presence_implies_permission: object = False,
        made_public: object = False,
        unowned: object = False,
        copies_private_store: object = False,
        places: object = False,
        locks: object = False,
        joins: object = False,
        installs: object = False,
        holds_sol: object = False,
        writes_balance: object = False,
        routes_sol: object = False,
    ) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            return live_plugin_code_share.store_plugin_code_share(
                conn,
                plugin_id=plugin_id,
                owner_id=owner_id,
                room_id=room_id,
                artifact_id=artifact_id,
                placer_role=placer_role,
                placer_id=placer_id,
                collaborator_id=collaborator_id,
                inspector=inspector,
                permission=permission,
                source_bundle=source_bundle,
                owned=owned,
                ordinary_artifact=ordinary_artifact,
                single_writer=single_writer,
                many_collaborators=many_collaborators,
                other_writer=other_writer,
                author_id=author_id,
                presence_implies_permission=presence_implies_permission,
                made_public=made_public,
                unowned=unowned,
                copies_private_store=copies_private_store,
                places=places,
                locks=locks,
                joins=joins,
                installs=installs,
                holds_sol=holds_sol,
                writes_balance=writes_balance,
                routes_sol=routes_sol,
            )

        return self._call(work)

    def store_light_client_packaging(
        self,
        *,
        plugin_id: object,
        surface: object,
        runtime: object = None,
        artifact: object = None,
        pipe: object = None,
        network_access: object = None,
        host_action: object = None,
        dependency_id: object = None,
        catalog: object = None,
        names_interpreter: object = False,
        inside_bubblewrap: object = False,
        bwrap_missing: object = False,
        namespace_failed: object = False,
        falls_back_unsandboxed: object = False,
        reaches_by_socket: object = False,
        mounts_only_data_dir: object = False,
        for_presence_and_order: object = False,
        copies_grants: object = False,
        copies_files: object = False,
        copies_credentials: object = False,
        accepted_as_execute: object = False,
        publishes_schema: object = False,
        grants_action: object = False,
        freezes_wider_rules: object = False,
        starts_process: object = False,
        joins: object = False,
        installs: object = False,
        holds_sol: object = False,
        writes_balance: object = False,
        routes_sol: object = False,
    ) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            return live_light_client_packaging.store_light_client_packaging(
                conn,
                plugin_id=plugin_id,
                surface=surface,
                runtime=runtime,
                artifact=artifact,
                pipe=pipe,
                network_access=network_access,
                host_action=host_action,
                dependency_id=dependency_id,
                catalog=catalog,
                names_interpreter=names_interpreter,
                inside_bubblewrap=inside_bubblewrap,
                bwrap_missing=bwrap_missing,
                namespace_failed=namespace_failed,
                falls_back_unsandboxed=falls_back_unsandboxed,
                reaches_by_socket=reaches_by_socket,
                mounts_only_data_dir=mounts_only_data_dir,
                for_presence_and_order=for_presence_and_order,
                copies_grants=copies_grants,
                copies_files=copies_files,
                copies_credentials=copies_credentials,
                accepted_as_execute=accepted_as_execute,
                publishes_schema=publishes_schema,
                grants_action=grants_action,
                freezes_wider_rules=freezes_wider_rules,
                starts_process=starts_process,
                joins=joins,
                installs=installs,
                holds_sol=holds_sol,
                writes_balance=writes_balance,
                routes_sol=routes_sol,
            )

        return self._call(work)

    def store_plugin_surface(
        self,
        *,
        name: object,
        improves_with_technology: object,
        public_may_replace: object,
        plugin_touches: object,
        stays_in_base: object,
        joins: object = False,
        installs: object = False,
        holds_sol: object = False,
        writes_balance: object = False,
        routes_sol: object = False,
    ) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            return live_plugin_surface.store_plugin_surface(
                conn,
                name=name,
                improves_with_technology=improves_with_technology,
                public_may_replace=public_may_replace,
                plugin_touches=plugin_touches,
                stays_in_base=stays_in_base,
                joins=joins,
                installs=installs,
                holds_sol=holds_sol,
                writes_balance=writes_balance,
                routes_sol=routes_sol,
            )

        return self._call(work)

    def store_plugin_succession(
        self,
        *,
        surface: object,
        plugin_id: object,
        change: object,
        improves_with_technology: object,
        by_public: object,
        next_plugin_id: object = None,
        version: object = None,
        next_version: object = None,
        copies_private_store: object = False,
        touches_backend: object = False,
        becomes_base: object = False,
        installs: object = False,
        joins: object = False,
        holds_sol: object = False,
        writes_balance: object = False,
        routes_sol: object = False,
    ) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            return live_plugin_succession.store_plugin_succession(
                conn,
                surface=surface,
                plugin_id=plugin_id,
                change=change,
                improves_with_technology=improves_with_technology,
                by_public=by_public,
                next_plugin_id=next_plugin_id,
                version=version,
                next_version=next_version,
                copies_private_store=copies_private_store,
                touches_backend=touches_backend,
                becomes_base=becomes_base,
                installs=installs,
                joins=joins,
                holds_sol=holds_sol,
                writes_balance=writes_balance,
                routes_sol=routes_sol,
            )

        return self._call(work)

    def store_plugin_priority(
        self,
        *,
        node_id: object,
        user_id: object,
        connected: object,
        node_plugin_priority: object,
        over_all_connected: object,
        interferes_with_privacy: object,
        interferes_with_ownership: object,
        priority_over_self: object,
        priority_over_others: object,
        node_controls_movement: object,
        movement_is_a_request: object,
        dictates_movement: object,
        joins: object = False,
        installs: object = False,
        holds_sol: object = False,
        writes_balance: object = False,
        routes_sol: object = False,
    ) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            return live_plugin_priority.store_plugin_priority(
                conn,
                node_id=node_id,
                user_id=user_id,
                connected=connected,
                node_plugin_priority=node_plugin_priority,
                over_all_connected=over_all_connected,
                interferes_with_privacy=interferes_with_privacy,
                interferes_with_ownership=interferes_with_ownership,
                priority_over_self=priority_over_self,
                priority_over_others=priority_over_others,
                node_controls_movement=node_controls_movement,
                movement_is_a_request=movement_is_a_request,
                dictates_movement=dictates_movement,
                joins=joins,
                installs=installs,
                holds_sol=holds_sol,
                writes_balance=writes_balance,
                routes_sol=routes_sol,
            )

        return self._call(work)

    def store_movement_request(
        self,
        *,
        node_id: object,
        user_id: object,
        form: object,
        controlled_by: object,
        dx: object = None,
        dy: object = None,
        dz: object = None,
        target_x: object = None,
        target_y: object = None,
        target_z: object = None,
        dictates: object = False,
        writes_position: object = False,
        accepts: object = False,
        commits: object = False,
        guess: object = False,
        granted_write: object = False,
        joins: object = False,
        holds_sol: object = False,
        writes_balance: object = False,
        routes_sol: object = False,
    ) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            return live_movement_request.store_movement_request(
                conn,
                node_id=node_id,
                user_id=user_id,
                form=form,
                controlled_by=controlled_by,
                dx=dx,
                dy=dy,
                dz=dz,
                target_x=target_x,
                target_y=target_y,
                target_z=target_z,
                dictates=dictates,
                writes_position=writes_position,
                accepts=accepts,
                commits=commits,
                guess=guess,
                granted_write=granted_write,
                joins=joins,
                holds_sol=holds_sol,
                writes_balance=writes_balance,
                routes_sol=routes_sol,
            )

        return self._call(work)

    def store_translation(
        self,
        *,
        node_id: object,
        user_id: object,
        handler: object,
        scope: object,
        small_ai_model: object,
        improves_with_technology: object,
        public_may_replace: object,
        stays_in_base: object,
        rewrites_speech: object,
        opens_unreadable: object,
        takes_ownership: object,
        runs_model: object,
        translates: object,
        between_base_models: object,
        dictates_movement: object,
        joins: object = False,
        installs: object = False,
        holds_sol: object = False,
        writes_balance: object = False,
        routes_sol: object = False,
    ) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            return live_translation.store_translation(
                conn,
                node_id=node_id,
                user_id=user_id,
                handler=handler,
                scope=scope,
                small_ai_model=small_ai_model,
                improves_with_technology=improves_with_technology,
                public_may_replace=public_may_replace,
                stays_in_base=stays_in_base,
                rewrites_speech=rewrites_speech,
                opens_unreadable=opens_unreadable,
                takes_ownership=takes_ownership,
                runs_model=runs_model,
                translates=translates,
                between_base_models=between_base_models,
                dictates_movement=dictates_movement,
                joins=joins,
                installs=installs,
                holds_sol=holds_sol,
                writes_balance=writes_balance,
                routes_sol=routes_sol,
            )

        return self._call(work)

    def store_client_language(
        self,
        *,
        node_id: object,
        user_id: object,
        surface: object,
        universal: object,
        way: object = None,
        handler: object = None,
        language: object = None,
        ai_model_plugin: object = False,
        protocol_picks_language: object = False,
        node_dictates_client: object = False,
        sets_client_language: object = False,
        rewrites_original: object = False,
        opens_unreadable: object = False,
        takes_ownership: object = False,
        removes_control: object = False,
        stays_in_base: object = False,
        improves_with_technology: object = True,
        runs_model: object = False,
        translates: object = False,
        changes_ui: object = False,
        between_base_models: object = False,
        dictates_movement: object = False,
        joins: object = False,
        installs: object = False,
        holds_sol: object = False,
        writes_balance: object = False,
        routes_sol: object = False,
    ) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            return live_client_language.store_client_language(
                conn,
                node_id=node_id,
                user_id=user_id,
                surface=surface,
                universal=universal,
                way=way,
                handler=handler,
                language=language,
                ai_model_plugin=ai_model_plugin,
                protocol_picks_language=protocol_picks_language,
                node_dictates_client=node_dictates_client,
                sets_client_language=sets_client_language,
                rewrites_original=rewrites_original,
                opens_unreadable=opens_unreadable,
                takes_ownership=takes_ownership,
                removes_control=removes_control,
                stays_in_base=stays_in_base,
                improves_with_technology=improves_with_technology,
                runs_model=runs_model,
                translates=translates,
                changes_ui=changes_ui,
                between_base_models=between_base_models,
                dictates_movement=dictates_movement,
                joins=joins,
                installs=installs,
                holds_sol=holds_sol,
                writes_balance=writes_balance,
                routes_sol=routes_sol,
            )

        return self._call(work)

    def store_plugin_definition(
        self,
        *,
        plugin_id: object,
        self_contained: object,
        sandboxed: object,
        replaceable: object,
        uses_engine_surface: object,
        extends_world: object,
        mutates_kernel: object = False,
        proposes_primitive: object = False,
        joins: object = False,
        installs: object = False,
        holds_sol: object = False,
        writes_balance: object = False,
        routes_sol: object = False,
    ) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            return live_plugin_definition.store_plugin_definition(
                conn,
                plugin_id=plugin_id,
                self_contained=self_contained,
                sandboxed=sandboxed,
                replaceable=replaceable,
                uses_engine_surface=uses_engine_surface,
                extends_world=extends_world,
                mutates_kernel=mutates_kernel,
                proposes_primitive=proposes_primitive,
                joins=joins,
                installs=installs,
                holds_sol=holds_sol,
                writes_balance=writes_balance,
                routes_sol=routes_sol,
            )

        return self._call(work)

    def store_plugin_may(
        self,
        *,
        plugin_id: object,
        act: object,
        replaces_class: object = False,
        destroys_instances: object = False,
        gets_balance: object = False,
        pays: object = False,
        performs: object = False,
        joins: object = False,
        installs: object = False,
        holds_sol: object = False,
        writes_balance: object = False,
        routes_sol: object = False,
    ) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            return live_plugin_may.store_plugin_may(
                conn,
                plugin_id=plugin_id,
                act=act,
                replaces_class=replaces_class,
                destroys_instances=destroys_instances,
                gets_balance=gets_balance,
                pays=pays,
                performs=performs,
                joins=joins,
                installs=installs,
                holds_sol=holds_sol,
                writes_balance=writes_balance,
                routes_sol=routes_sol,
            )

        return self._call(work)

    def store_plugin_class(
        self,
        *,
        plugin_id: object,
        plugin_enabled: object,
        definition_id: object,
        name: object,
        definition_type: object,
        is_fungible: object,
        affordances: object = None,
        attachment_slots: object = None,
        definition_state: object = "active",
        max_supply: object = None,
    ) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            return live_plugin_item_class.store_plugin_class(
                conn,
                plugin_id=plugin_id,
                plugin_enabled=plugin_enabled,
                definition_id=definition_id,
                name=name,
                definition_type=definition_type,
                is_fungible=is_fungible,
                affordances=affordances,
                attachment_slots=attachment_slots,
                definition_state=definition_state,
                max_supply=max_supply,
            )

        return self._call(work)

    def store_plugin_definition_add(
        self,
        *,
        plugin_id: object,
        plugin_enabled: object,
        target: object,
        definition_exists: object,
        item_exists: object,
        definition_id: object = None,
        item_id: object = None,
        affordances: object = None,
        attachment_slots: object = None,
        metadata_keys: object = None,
        existing_affordances: object = None,
        existing_slots: object = None,
        existing_metadata_keys: object = None,
    ) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            return live_plugin_item_addition.store_plugin_definition_add(
                conn,
                plugin_id=plugin_id,
                plugin_enabled=plugin_enabled,
                target=target,
                definition_exists=definition_exists,
                item_exists=item_exists,
                definition_id=definition_id,
                item_id=item_id,
                affordances=affordances,
                attachment_slots=attachment_slots,
                metadata_keys=metadata_keys,
                existing_affordances=existing_affordances,
                existing_slots=existing_slots,
                existing_metadata_keys=existing_metadata_keys,
            )

        return self._call(work)

    def store_plugin_promotion(
        self,
        *,
        plugin_id: object,
        need: object,
        primitive: object,
        described: object,
        generally_useful: object,
        generic_surface: object,
        plugins_may_use: object,
        disguise: object = False,
        hardcoded: object = False,
        promotes: object = False,
        joins: object = False,
        installs: object = False,
        holds_sol: object = False,
        writes_balance: object = False,
        routes_sol: object = False,
    ) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            return live_plugin_promotion.store_plugin_promotion(
                conn,
                plugin_id=plugin_id,
                need=need,
                primitive=primitive,
                described=described,
                generally_useful=generally_useful,
                generic_surface=generic_surface,
                plugins_may_use=plugins_may_use,
                disguise=disguise,
                hardcoded=hardcoded,
                promotes=promotes,
                joins=joins,
                installs=installs,
                holds_sol=holds_sol,
                writes_balance=writes_balance,
                routes_sol=routes_sol,
            )

        return self._call(work)

    def store_plugin_manifest(
        self,
        *,
        plugin_id: object,
        plugin_type: object,
        display_name: object,
        creator_display_name: object,
        version: object,
        required: object,
        permissions_declared: object,
        features_declared: object,
        metadata_declared: object,
        dependency_kind: object = "none",
        dependency_id: object = None,
        surface: object = None,
        dependency_declared: object = False,
        host_resolves: object = False,
        presence: object = False,
        ordering: object = False,
        privileged: object = False,
        reads_private: object = False,
        imports_private: object = False,
        side_channel: object = False,
        trust_exemption: object = False,
        same_pipes: object = False,
        exposes_actions: object = False,
        control_schema: object = False,
        action_ids: object = False,
        parameter_schema: object = False,
        availability_defaults: object = False,
        ui_hints: object = False,
        resolves: object = False,
        grants: object = False,
        joins: object = False,
        installs: object = False,
        holds_sol: object = False,
        writes_balance: object = False,
        routes_sol: object = False,
    ) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            return live_plugin_manifest.store_plugin_manifest(
                conn,
                plugin_id=plugin_id,
                plugin_type=plugin_type,
                display_name=display_name,
                creator_display_name=creator_display_name,
                version=version,
                required=required,
                permissions_declared=permissions_declared,
                features_declared=features_declared,
                metadata_declared=metadata_declared,
                dependency_kind=dependency_kind,
                dependency_id=dependency_id,
                surface=surface,
                dependency_declared=dependency_declared,
                host_resolves=host_resolves,
                presence=presence,
                ordering=ordering,
                privileged=privileged,
                reads_private=reads_private,
                imports_private=imports_private,
                side_channel=side_channel,
                trust_exemption=trust_exemption,
                same_pipes=same_pipes,
                exposes_actions=exposes_actions,
                control_schema=control_schema,
                action_ids=action_ids,
                parameter_schema=parameter_schema,
                availability_defaults=availability_defaults,
                ui_hints=ui_hints,
                resolves=resolves,
                grants=grants,
                joins=joins,
                installs=installs,
                holds_sol=holds_sol,
                writes_balance=writes_balance,
                routes_sol=routes_sol,
            )

        return self._call(work)

    def store_plugin_agent_first(
        self,
        *,
        plugin_id: object,
        machine_readable: object,
        schemas_inspectable: object,
        permissions_explicit: object,
        parameter_types_explicit: object,
        visibility_explicit: object,
        availability_explicit: object,
        human_ui: object,
        scrapes_html: object = False,
        hidden_verb: object = False,
        ui_first: object = False,
        grants: object = False,
        joins: object = False,
        installs: object = False,
        holds_sol: object = False,
        writes_balance: object = False,
        routes_sol: object = False,
    ) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            return live_plugin_agent_first.store_plugin_agent_first(
                conn,
                plugin_id=plugin_id,
                machine_readable=machine_readable,
                schemas_inspectable=schemas_inspectable,
                permissions_explicit=permissions_explicit,
                parameter_types_explicit=parameter_types_explicit,
                visibility_explicit=visibility_explicit,
                availability_explicit=availability_explicit,
                human_ui=human_ui,
                scrapes_html=scrapes_html,
                hidden_verb=hidden_verb,
                ui_first=ui_first,
                grants=grants,
                joins=joins,
                installs=installs,
                holds_sol=holds_sol,
                writes_balance=writes_balance,
                routes_sol=routes_sol,
            )

        return self._call(work)

    def store_plugin_reference(
        self,
        *,
        plugin_id: object,
        controls: object,
        action_path: object,
        works_without_browser: object,
        convenience_view: object = False,
        only_place: object = False,
        renders: object = False,
        joins: object = False,
        installs: object = False,
        holds_sol: object = False,
        writes_balance: object = False,
        routes_sol: object = False,
    ) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            return live_plugin_reference.store_plugin_reference(
                conn,
                plugin_id=plugin_id,
                controls=controls,
                action_path=action_path,
                works_without_browser=works_without_browser,
                convenience_view=convenience_view,
                only_place=only_place,
                renders=renders,
                joins=joins,
                installs=installs,
                holds_sol=holds_sol,
                writes_balance=writes_balance,
                routes_sol=routes_sol,
            )

        return self._call(work)

    def store_plugin_transport(
        self,
        *,
        plugin_id: object,
        path: object,
        ordinary: object,
        default_path: object,
        plugin_specific: object = False,
        selects_relay: object = False,
        dedicated_relay: object = False,
        later_layer: object = False,
        opens: object = False,
        joins: object = False,
        installs: object = False,
        holds_sol: object = False,
        writes_balance: object = False,
        routes_sol: object = False,
    ) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            return live_plugin_transport.store_plugin_transport(
                conn,
                plugin_id=plugin_id,
                path=path,
                ordinary=ordinary,
                default_path=default_path,
                plugin_specific=plugin_specific,
                selects_relay=selects_relay,
                dedicated_relay=dedicated_relay,
                later_layer=later_layer,
                opens=opens,
                joins=joins,
                installs=installs,
                holds_sol=holds_sol,
                writes_balance=writes_balance,
                routes_sol=routes_sol,
            )

        return self._call(work)

    def store_plugin_decision(
        self,
        *,
        plugin_id: object,
        uses_existing: object,
        plugin_owned_store: object,
        inspectable_actions: object,
        needs_kernel_persistence: object,
        needs_kernel_enforcement: object,
        normal_plugin: object,
        surface: object = None,
        primitive: object = None,
        builds: object = False,
        promotes: object = False,
        joins: object = False,
        installs: object = False,
        holds_sol: object = False,
        writes_balance: object = False,
        routes_sol: object = False,
    ) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            return live_plugin_decision.store_plugin_decision(
                conn,
                plugin_id=plugin_id,
                uses_existing=uses_existing,
                plugin_owned_store=plugin_owned_store,
                inspectable_actions=inspectable_actions,
                needs_kernel_persistence=needs_kernel_persistence,
                needs_kernel_enforcement=needs_kernel_enforcement,
                normal_plugin=normal_plugin,
                surface=surface,
                primitive=primitive,
                builds=builds,
                promotes=promotes,
                joins=joins,
                installs=installs,
                holds_sol=holds_sol,
                writes_balance=writes_balance,
                routes_sol=routes_sol,
            )

        return self._call(work)

    def store_plugin_practical(
        self,
        *,
        plugin_id: object,
        scope: object,
        store: object,
        action_path: object,
        manifest: object,
        early_v3: object,
        room_id: object = None,
        object_id: object = None,
        core_schema_edit: object = False,
        custom_route: object = False,
        implied_behavior: object = False,
        freezes_later: object = False,
        edits: object = False,
        joins: object = False,
        installs: object = False,
        holds_sol: object = False,
        writes_balance: object = False,
        routes_sol: object = False,
    ) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            return live_plugin_practical.store_plugin_practical(
                conn,
                plugin_id=plugin_id,
                scope=scope,
                store=store,
                action_path=action_path,
                manifest=manifest,
                early_v3=early_v3,
                room_id=room_id,
                object_id=object_id,
                core_schema_edit=core_schema_edit,
                custom_route=custom_route,
                implied_behavior=implied_behavior,
                freezes_later=freezes_later,
                edits=edits,
                joins=joins,
                installs=installs,
                holds_sol=holds_sol,
                writes_balance=writes_balance,
                routes_sol=routes_sol,
            )

        return self._call(work)

    def store_plugin_topology_view(
        self,
        *,
        plugin_id: object,
        field: object,
        through_host: object,
        permission_checked: object,
        bypass: object = False,
        authority: object = False,
        collects_fee: object = False,
        reads: object = False,
        joins: object = False,
        holds_sol: object = False,
        writes_balance: object = False,
        routes_sol: object = False,
    ) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            return live_plugin_topology_view.store_plugin_topology_view(
                conn,
                plugin_id=plugin_id,
                field=field,
                through_host=through_host,
                permission_checked=permission_checked,
                bypass=bypass,
                authority=authority,
                collects_fee=collects_fee,
                reads=reads,
                joins=joins,
                holds_sol=holds_sol,
                writes_balance=writes_balance,
                routes_sol=routes_sol,
            )

        return self._call(work)

    def store_plugin_bridge(
        self,
        *,
        plugin_id: object,
        path: object,
        isolated: object,
        json_envelopes: object,
        narrow: object,
        host_owns: object,
        plugin_owns: object,
        opens: object = False,
        plugin_creates_sandbox: object = False,
        plugin_gates: object = False,
        plugin_routes: object = False,
        plugin_executes: object = False,
        host_owns_logic: object = False,
        host_owns_state: object = False,
        joins: object = False,
        holds_sol: object = False,
        writes_balance: object = False,
        routes_sol: object = False,
    ) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            return live_plugin_bridge.store_plugin_bridge(
                conn,
                plugin_id=plugin_id,
                path=path,
                isolated=isolated,
                json_envelopes=json_envelopes,
                narrow=narrow,
                host_owns=host_owns,
                plugin_owns=plugin_owns,
                opens=opens,
                plugin_creates_sandbox=plugin_creates_sandbox,
                plugin_gates=plugin_gates,
                plugin_routes=plugin_routes,
                plugin_executes=plugin_executes,
                host_owns_logic=host_owns_logic,
                host_owns_state=host_owns_state,
                joins=joins,
                holds_sol=holds_sol,
                writes_balance=writes_balance,
                routes_sol=routes_sol,
            )

        return self._call(work)

    def store_plugin_envelope_shape(
        self,
        *,
        envelope_type: object,
        request_id: object,
        op: object = "",
        params: object = None,
        ok: object = None,
        result: object = None,
        error_code: object = "",
        error_message: object = "",
        sends: object = False,
        stores_body: object = False,
        joins: object = False,
        holds_sol: object = False,
        writes_balance: object = False,
        routes_sol: object = False,
    ) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            return live_plugin_envelope_shape.store_plugin_envelope_shape(
                conn,
                envelope_type=envelope_type,
                request_id=request_id,
                op=op,
                params=params,
                ok=ok,
                result=result,
                error_code=error_code,
                error_message=error_message,
                sends=sends,
                stores_body=stores_body,
                joins=joins,
                holds_sol=holds_sol,
                writes_balance=writes_balance,
                routes_sol=routes_sol,
            )

        return self._call(work)

    def store_plugin_surface_boundary(
        self,
        *,
        name: object,
        claims_implemented: object = False,
        denies_implemented: object = False,
        claims_contract: object = False,
        denies_contract: object = False,
        claims_wider: object = False,
        denies_wider: object = False,
        claims_frozen: object = False,
        answers: object = False,
        joins: object = False,
        holds_sol: object = False,
        writes_balance: object = False,
        routes_sol: object = False,
    ) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            return live_plugin_surface_boundary.store_plugin_surface_boundary(
                conn,
                name=name,
                claims_implemented=claims_implemented,
                denies_implemented=denies_implemented,
                claims_contract=claims_contract,
                denies_contract=denies_contract,
                claims_wider=claims_wider,
                denies_wider=denies_wider,
                claims_frozen=claims_frozen,
                answers=answers,
                joins=joins,
                holds_sol=holds_sol,
                writes_balance=writes_balance,
                routes_sol=routes_sol,
            )

        return self._call(work)

    def store_plugin_permissions(
        self,
        *,
        plugin_id: object,
        permission_id: object,
        state: object,
        required: object,
        reason_if_blocked: object,
        grants: object = False,
        revokes: object = False,
        prompts: object = False,
        joins: object = False,
        stores: object = False,
        holds_sol: object = False,
        writes_balance: object = False,
        routes_sol: object = False,
    ) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            return live_plugin_permissions.store_plugin_permissions(
                conn,
                plugin_id=plugin_id,
                permission_id=permission_id,
                state=state,
                required=required,
                reason_if_blocked=reason_if_blocked,
                grants=grants,
                revokes=revokes,
                prompts=prompts,
                joins=joins,
                stores=stores,
                holds_sol=holds_sol,
                writes_balance=writes_balance,
                routes_sol=routes_sol,
            )

        return self._call(work)

    def store_plugin_subscribe_result(
        self,
        *,
        signal: object,
        scope: object,
        subscription_id: object,
        filters: object = live_plugin_subscribe_result.OMITTED,
        buffered: object = True,
        at_least_once: object = None,
        correlates_by_event_id: object = True,
        applies_filters: object = False,
        read_by_client: object = False,
        subscribes: object = False,
        issues: object = False,
        rewrites: object = False,
        joins: object = False,
        holds_sol: object = False,
        writes_balance: object = False,
        routes_sol: object = False,
    ) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            return live_plugin_subscribe_result.store_plugin_subscribe_result(
                conn,
                signal=signal,
                scope=scope,
                subscription_id=subscription_id,
                filters=filters,
                buffered=buffered,
                at_least_once=at_least_once,
                correlates_by_event_id=correlates_by_event_id,
                applies_filters=applies_filters,
                read_by_client=read_by_client,
                subscribes=subscribes,
                issues=issues,
                rewrites=rewrites,
                joins=joins,
                holds_sol=holds_sol,
                writes_balance=writes_balance,
                routes_sol=routes_sol,
            )

        return self._call(work)

    def store_plugin_signal_naming(
        self,
        *,
        signal: object,
        owns_catalog: object = False,
        examples_are_catalog: object = False,
        defines_universe: object = False,
        denies_model: object = False,
        adds_name: object = False,
        subscribes: object = False,
        freezes: object = False,
        joins: object = False,
        holds_sol: object = False,
        writes_balance: object = False,
        routes_sol: object = False,
    ) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            return live_plugin_signal_naming.store_plugin_signal_naming(
                conn,
                signal=signal,
                owns_catalog=owns_catalog,
                examples_are_catalog=examples_are_catalog,
                defines_universe=defines_universe,
                denies_model=denies_model,
                adds_name=adds_name,
                subscribes=subscribes,
                freezes=freezes,
                joins=joins,
                holds_sol=holds_sol,
                writes_balance=writes_balance,
                routes_sol=routes_sol,
            )

        return self._call(work)

    def store_plugin_unsubscribe(
        self,
        *,
        plugin_id: object,
        subscription_id: object,
        resident: object,
        reason: object,
        removes: object = False,
        joins: object = False,
        stores: object = False,
        holds_sol: object = False,
        writes_balance: object = False,
        routes_sol: object = False,
    ) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            return live_plugin_unsubscribe.store_plugin_unsubscribe(
                conn,
                plugin_id=plugin_id,
                subscription_id=subscription_id,
                resident=resident,
                reason=reason,
                removes=removes,
                joins=joins,
                stores=stores,
                holds_sol=holds_sol,
                writes_balance=writes_balance,
                routes_sol=routes_sol,
            )

        return self._call(work)

    def store_plugin_inspect(
        self,
        *,
        plugin_id: object,
        surface_kind: object,
        target: object,
        implemented: object = False,
        inspects: object = False,
        joins: object = False,
        stores: object = False,
        holds_sol: object = False,
        writes_balance: object = False,
        routes_sol: object = False,
    ) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            return live_plugin_inspect.store_plugin_inspect(
                conn,
                plugin_id=plugin_id,
                surface_kind=surface_kind,
                target=target,
                implemented=implemented,
                inspects=inspects,
                joins=joins,
                stores=stores,
                holds_sol=holds_sol,
                writes_balance=writes_balance,
                routes_sol=routes_sol,
            )

        return self._call(work)

    def store_plugin_action_execute(
        self,
        *,
        action_id: object,
        target: object,
        arguments: object,
        request_id: object,
        may_be_async: object = True,
        assumes_final: object = False,
        executes: object = False,
        joins: object = False,
        stores: object = False,
        holds_sol: object = False,
        writes_balance: object = False,
        routes_sol: object = False,
    ) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            return live_plugin_action_execute.store_plugin_action_execute(
                conn,
                action_id=action_id,
                target=target,
                arguments=arguments,
                request_id=request_id,
                may_be_async=may_be_async,
                assumes_final=assumes_final,
                executes=executes,
                joins=joins,
                stores=stores,
                holds_sol=holds_sol,
                writes_balance=writes_balance,
                routes_sol=routes_sol,
            )

        return self._call(work)

    def store_plugin_event_ack(
        self,
        *,
        plugin_id: object,
        event_id: object,
        delivered: object,
        tolerates_duplicates: object,
        acks: object = False,
        rejects_duplicate: object = False,
        joins: object = False,
        stores: object = False,
        holds_sol: object = False,
        writes_balance: object = False,
        routes_sol: object = False,
    ) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            return live_plugin_event_ack.store_plugin_event_ack(
                conn,
                plugin_id=plugin_id,
                event_id=event_id,
                delivered=delivered,
                tolerates_duplicates=tolerates_duplicates,
                acks=acks,
                rejects_duplicate=rejects_duplicate,
                joins=joins,
                stores=stores,
                holds_sol=holds_sol,
                writes_balance=writes_balance,
                routes_sol=routes_sol,
            )

        return self._call(work)

    def store_plugin_signal_event(
        self,
        *,
        plugin_id: object,
        subscription_id: object,
        signal: object,
        scope: object,
        payload: object,
        subscribed: object,
        permitted: object,
        delivers: object = False,
        keeps_payload: object = False,
        joins: object = False,
        stores: object = False,
        holds_sol: object = False,
        writes_balance: object = False,
        routes_sol: object = False,
    ) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            return live_plugin_signal_event.store_plugin_signal_event(
                conn,
                plugin_id=plugin_id,
                subscription_id=subscription_id,
                signal=signal,
                scope=scope,
                payload=payload,
                subscribed=subscribed,
                permitted=permitted,
                delivers=delivers,
                keeps_payload=keeps_payload,
                joins=joins,
                stores=stores,
                holds_sol=holds_sol,
                writes_balance=writes_balance,
                routes_sol=routes_sol,
            )

        return self._call(work)

    def store_plugin_on_disable(
        self,
        *,
        reason: object,
        deadline_ms: object,
        stops_new_work: object = True,
        flushes: object = True,
        closes: object = False,
        terminates_before_window: object = False,
        requires_termination: object = False,
        emits: object = False,
        joins: object = False,
        stores: object = False,
        holds_sol: object = False,
        writes_balance: object = False,
        routes_sol: object = False,
    ) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            return live_plugin_host_disable.store_plugin_on_disable(
                conn,
                reason=reason,
                deadline_ms=deadline_ms,
                stops_new_work=stops_new_work,
                flushes=flushes,
                closes=closes,
                terminates_before_window=terminates_before_window,
                requires_termination=requires_termination,
                emits=emits,
                joins=joins,
                stores=stores,
                holds_sol=holds_sol,
                writes_balance=writes_balance,
                routes_sol=routes_sol,
            )

        return self._call(work)

    def store_plugin_on_permission_revoked(
        self,
        *,
        permission_id: object,
        reason_if_any: object = "",
        reason_required: object = False,
        stops_surface: object = True,
        ends_subscription: object = False,
        denies_request: object = False,
        depends: object = True,
        emits: object = False,
        joins: object = False,
        stores: object = False,
        holds_sol: object = False,
        writes_balance: object = False,
        routes_sol: object = False,
    ) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            return live_plugin_host_revocation.store_plugin_on_permission_revoked(
                conn,
                permission_id=permission_id,
                reason_if_any=reason_if_any,
                reason_required=reason_required,
                stops_surface=stops_surface,
                ends_subscription=ends_subscription,
                denies_request=denies_request,
                depends=depends,
                emits=emits,
                joins=joins,
                stores=stores,
                holds_sol=holds_sol,
                writes_balance=writes_balance,
                routes_sol=routes_sol,
            )

        return self._call(work)

    def store_plugin_on_subscription_terminated(
        self,
        *,
        subscription_id: object,
        reason: object,
        closed: object = False,
        signal_required: object = False,
        stays_valid: object = False,
        emits: object = False,
        joins: object = False,
        stores: object = False,
        holds_sol: object = False,
        writes_balance: object = False,
        routes_sol: object = False,
    ) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            return live_plugin_host_termination.store_plugin_on_subscription_terminated(
                conn,
                subscription_id=subscription_id,
                reason=reason,
                closed=closed,
                signal_required=signal_required,
                stays_valid=stays_valid,
                emits=emits,
                joins=joins,
                stores=stores,
                holds_sol=holds_sol,
                writes_balance=writes_balance,
                routes_sol=routes_sol,
            )

        return self._call(work)

    def store_plugin_host_error(
        self,
        *,
        code: object,
        scope: object = None,
        silent: object = False,
        returns: object = False,
        holds_sol: object = False,
        writes_balance: object = False,
        routes_sol: object = False,
    ) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            return live_plugin_host_error.store_plugin_host_error(
                conn,
                code=code,
                scope=scope,
                silent=silent,
                returns=returns,
                holds_sol=holds_sol,
                writes_balance=writes_balance,
                routes_sol=routes_sol,
            )

        return self._call(work)

    def store_plugin_host_deferral(
        self,
        *,
        item: object,
        implements: object = False,
        balance: object = False,
        later_payment: object = False,
        holds_sol: object = False,
        writes_balance: object = False,
        routes_sol: object = False,
    ) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            return live_plugin_host_deferral.store_plugin_host_deferral(
                conn,
                item=item,
                implements=implements,
                balance=balance,
                later_payment=later_payment,
                holds_sol=holds_sol,
                writes_balance=writes_balance,
                routes_sol=routes_sol,
            )

        return self._call(work)

    def store_plugin_host_summary(
        self,
        *,
        item: object,
        adds_surface: object = False,
        carries_future: object = False,
        denies_narrow: object = False,
        joins: object = False,
        holds_sol: object = False,
        writes_balance: object = False,
        routes_sol: object = False,
    ) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            return live_plugin_host_summary.store_plugin_host_summary(
                conn,
                item=item,
                adds_surface=adds_surface,
                carries_future=carries_future,
                denies_narrow=denies_narrow,
                joins=joins,
                holds_sol=holds_sol,
                writes_balance=writes_balance,
                routes_sol=routes_sol,
            )

        return self._call(work)

    def store_plugin_action_table(
        self,
        *,
        action_id: object,
        executes: object = False,
        joins: object = False,
        holds_sol: object = False,
        writes_balance: object = False,
        routes_sol: object = False,
    ) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            return live_plugin_action_table.store_plugin_action_table(
                conn,
                action_id=action_id,
                executes=executes,
                joins=joins,
                holds_sol=holds_sol,
                writes_balance=writes_balance,
                routes_sol=routes_sol,
            )

        return self._call(work)

    def store_plugin_action_shape(
        self,
        *,
        action_id: object,
        params: object,
        session_plugin_id: object,
        session_identity_id: object = "",
        session_participant_id: object = "",
        session_profile_id: object = "",
        reads_target: object = False,
        reads_arguments: object = False,
        executes: object = False,
        joins: object = False,
        holds_sol: object = False,
        writes_balance: object = False,
        routes_sol: object = False,
    ) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            return live_plugin_action_shape.store_plugin_action_shape(
                conn,
                action_id=action_id,
                params=params,
                session_plugin_id=session_plugin_id,
                session_identity_id=session_identity_id,
                session_participant_id=session_participant_id,
                session_profile_id=session_profile_id,
                reads_target=reads_target,
                reads_arguments=reads_arguments,
                executes=executes,
                joins=joins,
                holds_sol=holds_sol,
                writes_balance=writes_balance,
                routes_sol=routes_sol,
            )

        return self._call(work)

    def store_plugin_delegation(
        self,
        *,
        op: object,
        grantee_plugin_id: object,
        grantor_plugin_id: object,
        action_id: object,
        owner_named: object = True,
        provenance: object = "owner",
        gains_permission: object = False,
        grants: object = False,
        widens: object = False,
        runs: object = False,
        records: object = False,
        joins: object = False,
        holds_sol: object = False,
        writes_balance: object = False,
        routes_sol: object = False,
    ) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            return live_plugin_delegation.store_plugin_delegation(
                conn,
                op=op,
                grantee_plugin_id=grantee_plugin_id,
                grantor_plugin_id=grantor_plugin_id,
                action_id=action_id,
                owner_named=owner_named,
                provenance=provenance,
                gains_permission=gains_permission,
                grants=grants,
                widens=widens,
                runs=runs,
                records=records,
                joins=joins,
                holds_sol=holds_sol,
                writes_balance=writes_balance,
                routes_sol=routes_sol,
            )

        return self._call(work)

    def store_plugin_client_op(
        self,
        *,
        session: object,
        op: object,
        signal: object = "",
        subscription_id: object = "",
        event_id: object = "",
        delivered_event_id: object = "",
        delegated: object = None,
        status: object = None,
        lifecycle: object = None,
        capabilities: object = None,
        adds_host_actions: object = False,
        adds_action_schemas: object = False,
        adds_activation_scope: object = False,
        grants: object = False,
        answers: object = False,
        subscribes: object = False,
        executes: object = False,
        acks: object = False,
        joins: object = False,
        stores: object = False,
        holds_sol: object = False,
        writes_balance: object = False,
        routes_sol: object = False,
    ) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            return live_plugin_client_op.store_plugin_client_op(
                conn,
                session=session,
                op=op,
                signal=signal,
                subscription_id=subscription_id,
                event_id=event_id,
                delivered_event_id=delivered_event_id,
                delegated=delegated,
                status=status,
                lifecycle=lifecycle,
                capabilities=capabilities,
                adds_host_actions=adds_host_actions,
                adds_action_schemas=adds_action_schemas,
                adds_activation_scope=adds_activation_scope,
                grants=grants,
                answers=answers,
                subscribes=subscribes,
                executes=executes,
                acks=acks,
                joins=joins,
                stores=stores,
                holds_sol=holds_sol,
                writes_balance=writes_balance,
                routes_sol=routes_sol,
            )

        return self._call(work)

    def store_plugin_signal_delivery(
        self,
        *,
        session: object,
        signal: object,
        scope: object,
        room_id: object = "",
        permitted: object = True,
        subscribes: object = False,
        joins: object = False,
        stores: object = False,
        freezes: object = False,
        replays: object = False,
        names_room: object = False,
        holds_sol: object = False,
        writes_balance: object = False,
        routes_sol: object = False,
    ) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            return live_plugin_signal_delivery.store_plugin_signal_delivery(
                conn,
                session=session,
                signal=signal,
                scope=scope,
                room_id=room_id,
                permitted=permitted,
                subscribes=subscribes,
                joins=joins,
                stores=stores,
                freezes=freezes,
                replays=replays,
                names_room=names_room,
                holds_sol=holds_sol,
                writes_balance=writes_balance,
                routes_sol=routes_sol,
            )

        return self._call(work)

    def store_plugin_network_fetch(
        self,
        *,
        url: object,
        method: object = None,
        headers: object = None,
        body: object = None,
        credential_id: object = None,
        owner_scope: object = True,
        receives_secret: object = False,
        dials: object = False,
        delegates: object = False,
        joins: object = False,
        holds_sol: object = False,
        writes_balance: object = False,
        routes_sol: object = False,
    ) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            return live_plugin_network_fetch.store_plugin_network_fetch(
                conn,
                url=url,
                method=method,
                headers=headers,
                body=body,
                credential_id=credential_id,
                owner_scope=owner_scope,
                receives_secret=receives_secret,
                dials=dials,
                delegates=delegates,
                joins=joins,
                holds_sol=holds_sol,
                writes_balance=writes_balance,
                routes_sol=routes_sol,
            )

        return self._call(work)

    def store_plugin_file_action(
        self,
        *,
        action_id: object,
        root: object,
        path: object = "",
        body: object = None,
        owner_scope: object = True,
        granted: object = True,
        access: object = "read",
        returns_path: object = False,
        performs: object = False,
        delegates: object = False,
        joins: object = False,
        holds_sol: object = False,
        writes_balance: object = False,
        routes_sol: object = False,
    ) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            return live_plugin_file_action.store_plugin_file_action(
                conn,
                action_id=action_id,
                root=root,
                path=path,
                body=body,
                owner_scope=owner_scope,
                granted=granted,
                access=access,
                returns_path=returns_path,
                performs=performs,
                delegates=delegates,
                joins=joins,
                holds_sol=holds_sol,
                writes_balance=writes_balance,
                routes_sol=routes_sol,
            )

        return self._call(work)

    def store_plugin_artifact_list(
        self,
        *,
        parcel_id: object,
        reads_document: object = False,
        returns_path: object = False,
        lists: object = False,
        delegates: object = False,
        joins: object = False,
        holds_sol: object = False,
        writes_balance: object = False,
        routes_sol: object = False,
    ) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            return live_plugin_artifact_list.store_plugin_artifact_list(
                conn,
                parcel_id=parcel_id,
                reads_document=reads_document,
                returns_path=returns_path,
                lists=lists,
                delegates=delegates,
                joins=joins,
                holds_sol=holds_sol,
                writes_balance=writes_balance,
                routes_sol=routes_sol,
            )

        return self._call(work)

    def store_plugin_sound_publish(
        self,
        *,
        source: object,
        mode: object = None,
        x: object = None,
        y: object = None,
        z: object = None,
        enabled: object = True,
        separate_grant: object = False,
        stores: object = False,
        delegates: object = False,
        publishes: object = False,
        joins: object = False,
        holds_sol: object = False,
        writes_balance: object = False,
        routes_sol: object = False,
    ) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            return live_plugin_sound_publish.store_plugin_sound_publish(
                conn,
                source=source,
                mode=mode,
                x=x,
                y=y,
                z=z,
                enabled=enabled,
                separate_grant=separate_grant,
                stores=stores,
                delegates=delegates,
                publishes=publishes,
                joins=joins,
                holds_sol=holds_sol,
                writes_balance=writes_balance,
                routes_sol=routes_sol,
            )

        return self._call(work)

    def store_plugin_datastream(
        self,
        *,
        action_id: object,
        target_identity_id: object = "",
        peer_identity_id: object = "",
        stream_id: object = "",
        relay_mode: object = "auto",
        relay_bypass: object = False,
        stream_kind: object = "",
        status: object = "",
        request_ttl_seconds: object = None,
        idempotency_key: object = None,
        metadata: object = None,
        opens: object = False,
        joins: object = False,
        holds_sol: object = False,
        writes_balance: object = False,
        routes_sol: object = False,
    ) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            return live_plugin_datastream.store_plugin_datastream(
                conn,
                action_id=action_id,
                target_identity_id=target_identity_id,
                peer_identity_id=peer_identity_id,
                stream_id=stream_id,
                relay_mode=relay_mode,
                relay_bypass=relay_bypass,
                stream_kind=stream_kind,
                status=status,
                request_ttl_seconds=request_ttl_seconds,
                idempotency_key=idempotency_key,
                metadata=metadata,
                opens=opens,
                joins=joins,
                holds_sol=holds_sol,
                writes_balance=writes_balance,
                routes_sol=routes_sol,
            )

        return self._call(work)

    def store_plugin_global_message(
        self,
        *,
        action_id: object,
        stream_id: object = "",
        body_encrypted: object = "",
        peer_identity_id: object = "",
        idempotency_key: object = None,
        metadata: object = None,
        mark_consumed: object = None,
        limit: object = None,
        unconsumed_only: object = None,
        encrypts: object = False,
        sends: object = False,
        lists: object = False,
        joins: object = False,
        holds_sol: object = False,
        writes_balance: object = False,
        routes_sol: object = False,
    ) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            return live_plugin_global_message.store_plugin_global_message(
                conn,
                action_id=action_id,
                stream_id=stream_id,
                body_encrypted=body_encrypted,
                peer_identity_id=peer_identity_id,
                idempotency_key=idempotency_key,
                metadata=metadata,
                mark_consumed=mark_consumed,
                limit=limit,
                unconsumed_only=unconsumed_only,
                encrypts=encrypts,
                sends=sends,
                lists=lists,
                joins=joins,
                holds_sol=holds_sol,
                writes_balance=writes_balance,
                routes_sol=routes_sol,
            )

        return self._call(work)

    def store_plugin_signal_catalog(
        self,
        *,
        signal: object,
        scope: object,
        privacy: object,
        permission: object,
        fidelity: object,
        payload: object,
        constrained: object = False,
        claims_gated: object = None,
        lowers_fidelity: object = False,
        occupancy: object = False,
        predicted: object = False,
        collapsed: object = False,
        subscribes: object = False,
        stores: object = False,
        joins: object = False,
        holds_sol: object = False,
        writes_balance: object = False,
        routes_sol: object = False,
    ) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            return live_plugin_signal_catalog.store_plugin_signal_catalog(
                conn,
                signal=signal,
                scope=scope,
                privacy=privacy,
                permission=permission,
                fidelity=fidelity,
                payload=payload,
                constrained=constrained,
                claims_gated=claims_gated,
                lowers_fidelity=lowers_fidelity,
                occupancy=occupancy,
                predicted=predicted,
                collapsed=collapsed,
                subscribes=subscribes,
                stores=stores,
                joins=joins,
                holds_sol=holds_sol,
                writes_balance=writes_balance,
                routes_sol=routes_sol,
            )

        return self._call(work)

    def store_stream_pull(
        self,
        *,
        family: object,
        name: object,
        scope: object,
        cursor: object = None,
        start_at_now: object = False,
        limit: object = None,
        events: object = None,
        card: object = None,
        skipped: object = 0,
        count_retained: object = True,
        requested: object = None,
        fidelity: object = None,
        ghost: object = False,
        predicted: object = False,
        wake_interval: object = None,
        holds_sol: object = False,
        writes_balance: object = False,
        routes_sol: object = False,
    ) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            return live_stream_pull.store_stream_pull(
                conn,
                family=family,
                name=name,
                scope=scope,
                cursor=cursor,
                start_at_now=start_at_now,
                limit=limit,
                events=events,
                card=card,
                skipped=skipped,
                count_retained=count_retained,
                requested=requested,
                fidelity=fidelity,
                ghost=ghost,
                predicted=predicted,
                wake_interval=wake_interval,
                holds_sol=holds_sol,
                writes_balance=writes_balance,
                routes_sol=routes_sol,
            )

        return self._call(work)

    def store_stored_stream_pull(
        self,
        *,
        family: object,
        name: object,
        scope: object,
        cursor: object = None,
        start_at_now: object = False,
        limit: object = None,
        requested: object = None,
    ) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            return live_stored_stream_pull.store_stored_stream_pull(
                conn,
                family=family,
                name=name,
                scope=scope,
                cursor=cursor,
                start_at_now=start_at_now,
                limit=limit,
                requested=requested,
            )

        return self._call(work)

    def store_stream_wire(
        self,
        *,
        node_id: object,
        entity_kind: object,
        entity_id: object,
        room_id: object,
        x: object,
        y: object,
        z: object,
        vx: object,
        vy: object,
        vz: object,
        movement_mode: object,
        on_the_row: object = False,
        carries_yaw: object = False,
        carries_pitch: object = False,
        carries_action_state: object = False,
        heading_on_wire: object = False,
        look_on_wire: object = False,
        heading_derived: object = False,
        reads_stored_pose: object = False,
        joins: object = False,
        holds_sol: object = False,
        writes_balance: object = False,
        routes_sol: object = False,
    ) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            return live_stream_wire.store_stream_wire(
                conn,
                node_id=node_id,
                entity_kind=entity_kind,
                entity_id=entity_id,
                room_id=room_id,
                x=x,
                y=y,
                z=z,
                vx=vx,
                vy=vy,
                vz=vz,
                movement_mode=movement_mode,
                on_the_row=on_the_row,
                carries_yaw=carries_yaw,
                carries_pitch=carries_pitch,
                carries_action_state=carries_action_state,
                heading_on_wire=heading_on_wire,
                look_on_wire=look_on_wire,
                heading_derived=heading_derived,
                reads_stored_pose=reads_stored_pose,
                joins=joins,
                holds_sol=holds_sol,
                writes_balance=writes_balance,
                routes_sol=routes_sol,
            )

        return self._call(work)

    def store_scaffold_pose(
        self,
        *,
        node_id: object,
        participant_id: object,
        vx: object,
        vy: object,
        vz: object,
        prose: object = None,
        pose_name: object = None,
        pose_lifetime: object = None,
        scoped: object = False,
        reads_stored_pose: object = False,
        prose_into_model: object = False,
        prose_into_pose: object = False,
        drives: object = False,
        joins: object = False,
        holds_sol: object = False,
        writes_balance: object = False,
        routes_sol: object = False,
    ) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            return live_scaffold_pose.store_scaffold_pose(
                conn,
                node_id=node_id,
                participant_id=participant_id,
                vx=vx,
                vy=vy,
                vz=vz,
                prose=prose,
                pose_name=pose_name,
                pose_lifetime=pose_lifetime,
                scoped=scoped,
                reads_stored_pose=reads_stored_pose,
                prose_into_model=prose_into_model,
                prose_into_pose=prose_into_pose,
                drives=drives,
                joins=joins,
                holds_sol=holds_sol,
                writes_balance=writes_balance,
                routes_sol=routes_sol,
            )

        return self._call(work)

    def store_scaffold_handoff(
        self,
        *,
        node_id: object,
        viewport_id: object,
        primitive_id: object,
        asked_width: object,
        asked_height: object,
        primitive_count: object,
        id_width: object,
        viewport: object,
        grid_width: object = None,
        grid_height: object = None,
        fixes_grid: object = False,
        mask_on_scaffold: object = False,
        changes_scaffold: object = False,
        rasterizes: object = False,
        joins: object = False,
        holds_sol: object = False,
        writes_balance: object = False,
        routes_sol: object = False,
    ) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            return live_scaffold_handoff.store_scaffold_handoff(
                conn,
                node_id=node_id,
                viewport_id=viewport_id,
                primitive_id=primitive_id,
                asked_width=asked_width,
                asked_height=asked_height,
                primitive_count=primitive_count,
                id_width=id_width,
                viewport=viewport,
                grid_width=grid_width,
                grid_height=grid_height,
                fixes_grid=fixes_grid,
                mask_on_scaffold=mask_on_scaffold,
                changes_scaffold=changes_scaffold,
                rasterizes=rasterizes,
                joins=joins,
                holds_sol=holds_sol,
                writes_balance=writes_balance,
                routes_sol=routes_sol,
            )

        return self._call(work)

    def store_scaffold_frame(
        self,
        *,
        node_id: object,
        viewer_id: object,
        neural: object,
        presented: object,
        hud_follows: object,
        composites: object,
        paints_rejected: object = False,
        draws: object = False,
        joins: object = False,
        holds_sol: object = False,
        writes_balance: object = False,
        routes_sol: object = False,
    ) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            return live_scaffold_frame.store_scaffold_frame(
                conn,
                node_id=node_id,
                viewer_id=viewer_id,
                neural=neural,
                presented=presented,
                hud_follows=hud_follows,
                composites=composites,
                paints_rejected=paints_rejected,
                draws=draws,
                joins=joins,
                holds_sol=holds_sol,
                writes_balance=writes_balance,
                routes_sol=routes_sol,
            )

        return self._call(work)

    def store_scaffold_profile(
        self,
        *,
        node_id: object,
        viewer_id: object,
        gpu_count: object,
        presented: object,
        installed: object,
        beside_client: object,
        measured: object,
        scaffold_on: object = True,
        paint_required: object = False,
        requires_two: object = False,
        contract_vram: object = False,
        contract_fps: object = False,
        contract_swap: object = False,
        in_sandbox: object = False,
        evicted: object = None,
        paints: object = False,
        joins: object = False,
        holds_sol: object = False,
        writes_balance: object = False,
        routes_sol: object = False,
    ) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            return live_scaffold_profile.store_scaffold_profile(
                conn,
                node_id=node_id,
                viewer_id=viewer_id,
                gpu_count=gpu_count,
                presented=presented,
                installed=installed,
                beside_client=beside_client,
                measured=measured,
                scaffold_on=scaffold_on,
                paint_required=paint_required,
                requires_two=requires_two,
                contract_vram=contract_vram,
                contract_fps=contract_fps,
                contract_swap=contract_swap,
                in_sandbox=in_sandbox,
                evicted=evicted,
                paints=paints,
                joins=joins,
                holds_sol=holds_sol,
                writes_balance=writes_balance,
                routes_sol=routes_sol,
            )

        return self._call(work)

    def store_scaffold_portal(
        self,
        *,
        node_id: object,
        viewer_id: object,
        portal_id: object,
        current_room_id: object,
        destination_room_id: object,
        aperture_room_id: object,
        standing: object,
        room_current: object,
        prefetch: object = False,
        has_budget: object = False,
        requires_prefetch: object = False,
        loads_destination: object = False,
        artifact_pointer: object = None,
        completes_wrap: object = False,
        traverses: object = False,
        joins: object = False,
        holds_sol: object = False,
        writes_balance: object = False,
        routes_sol: object = False,
    ) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            return live_scaffold_portal.store_scaffold_portal(
                conn,
                node_id=node_id,
                viewer_id=viewer_id,
                portal_id=portal_id,
                current_room_id=current_room_id,
                destination_room_id=destination_room_id,
                aperture_room_id=aperture_room_id,
                standing=standing,
                room_current=room_current,
                prefetch=prefetch,
                has_budget=has_budget,
                requires_prefetch=requires_prefetch,
                loads_destination=loads_destination,
                artifact_pointer=artifact_pointer,
                completes_wrap=completes_wrap,
                traverses=traverses,
                joins=joins,
                holds_sol=holds_sol,
                writes_balance=writes_balance,
                routes_sol=routes_sol,
            )

        return self._call(work)

    def store_scaffold_carrier(
        self,
        *,
        node_id: object,
        payload: object,
        carries_pixels: object = False,
        carries_mesh: object = False,
        carries_yaw: object = False,
        carries_pitch: object = False,
        carries_movement_mode: object = False,
        carries_pose: object = False,
        stores: object = False,
        joins: object = False,
        holds_sol: object = False,
        writes_balance: object = False,
        routes_sol: object = False,
    ) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            return live_scaffold_carrier.store_scaffold_carrier(
                conn,
                node_id=node_id,
                payload=payload,
                carries_pixels=carries_pixels,
                carries_mesh=carries_mesh,
                carries_yaw=carries_yaw,
                carries_pitch=carries_pitch,
                carries_movement_mode=carries_movement_mode,
                carries_pose=carries_pose,
                stores=stores,
                joins=joins,
                holds_sol=holds_sol,
                writes_balance=writes_balance,
                routes_sol=routes_sol,
            )

        return self._call(work)

    def store_scaffold_swap(
        self,
        *,
        node_id: object,
        viewer_id: object,
        viewport: object,
        scaffold_source: object = True,
        writes_node: object = False,
        changes_protocol: object = False,
        joins: object = False,
        holds_sol: object = False,
        writes_balance: object = False,
        routes_sol: object = False,
    ) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            return live_scaffold_swap.store_scaffold_swap(
                conn,
                node_id=node_id,
                viewer_id=viewer_id,
                viewport=viewport,
                scaffold_source=scaffold_source,
                writes_node=writes_node,
                changes_protocol=changes_protocol,
                joins=joins,
                holds_sol=holds_sol,
                writes_balance=writes_balance,
                routes_sol=routes_sol,
            )

        return self._call(work)

    def store_scaffold_agent(
        self,
        *,
        node_id: object,
        reader_id: object,
        room_id: object,
        reads_scene: object,
        reads_messages: object,
        reads_positions: object,
        runs_scaffold: object = False,
        runs_neural: object = False,
        draws: object = False,
        joins: object = False,
        holds_sol: object = False,
        writes_balance: object = False,
        routes_sol: object = False,
    ) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            return live_scaffold_agent.store_scaffold_agent(
                conn,
                node_id=node_id,
                reader_id=reader_id,
                room_id=room_id,
                reads_scene=reads_scene,
                reads_messages=reads_messages,
                reads_positions=reads_positions,
                runs_scaffold=runs_scaffold,
                runs_neural=runs_neural,
                draws=draws,
                joins=joins,
                holds_sol=holds_sol,
                writes_balance=writes_balance,
                routes_sol=routes_sol,
            )

        return self._call(work)

    def store_scaffold_overlay(
        self,
        *,
        node_id: object,
        viewer_id: object,
        overlay: object,
        locked_to: object = "shown",
        baked: object = False,
        in_diffusion: object = False,
        draws: object = False,
        joins: object = False,
        holds_sol: object = False,
        writes_balance: object = False,
        routes_sol: object = False,
    ) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            return live_scaffold_overlay.store_scaffold_overlay(
                conn,
                node_id=node_id,
                viewer_id=viewer_id,
                overlay=overlay,
                locked_to=locked_to,
                baked=baked,
                in_diffusion=in_diffusion,
                draws=draws,
                joins=joins,
                holds_sol=holds_sol,
                writes_balance=writes_balance,
                routes_sol=routes_sol,
            )

        return self._call(work)

    def store_scaffold_ghost(
        self,
        *,
        node_id: object,
        body_id: object,
        hard_x: object,
        hard_y: object,
        hard_z: object,
        ghost_x: object,
        ghost_y: object,
        ghost_z: object,
        yields: object,
        presented: object = "hard",
        overwrites: object = False,
        stores: object = False,
        draws: object = False,
        joins: object = False,
        holds_sol: object = False,
        writes_balance: object = False,
        routes_sol: object = False,
    ) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            return live_scaffold_ghost.store_scaffold_ghost(
                conn,
                node_id=node_id,
                body_id=body_id,
                hard_x=hard_x,
                hard_y=hard_y,
                hard_z=hard_z,
                ghost_x=ghost_x,
                ghost_y=ghost_y,
                ghost_z=ghost_z,
                yields=yields,
                presented=presented,
                overwrites=overwrites,
                stores=stores,
                draws=draws,
                joins=joins,
                holds_sol=holds_sol,
                writes_balance=writes_balance,
                routes_sol=routes_sol,
            )

        return self._call(work)

    def store_scaffold_provenance(
        self,
        *,
        node_id: object,
        object_id: object,
        artifact_pointer: object = None,
        names_mint: object = False,
        opens_wrap: object = False,
        bridge_credit: object = False,
        fetches: object = False,
        completes_wrap: object = False,
        joins: object = False,
        holds_sol: object = False,
        writes_balance: object = False,
        routes_sol: object = False,
    ) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            return live_scaffold_provenance.store_scaffold_provenance(
                conn,
                node_id=node_id,
                object_id=object_id,
                artifact_pointer=artifact_pointer,
                names_mint=names_mint,
                opens_wrap=opens_wrap,
                bridge_credit=bridge_credit,
                fetches=fetches,
                completes_wrap=completes_wrap,
                joins=joins,
                holds_sol=holds_sol,
                writes_balance=writes_balance,
                routes_sol=routes_sol,
            )

        return self._call(work)

    def store_scaffold_shell(
        self,
        *,
        node_id: object,
        room_id: object,
        min_x: object,
        min_y: object,
        min_z: object,
        max_x: object,
        max_y: object,
        max_z: object,
        thickness: object = None,
        frame_rate: object = None,
        mesh: object = False,
        planes: object = False,
        extrudes: object = False,
        joins: object = False,
        holds_sol: object = False,
        writes_balance: object = False,
        routes_sol: object = False,
    ) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            return live_scaffold_shell.store_scaffold_shell(
                conn,
                node_id=node_id,
                room_id=room_id,
                min_x=min_x,
                min_y=min_y,
                min_z=min_z,
                max_x=max_x,
                max_y=max_y,
                max_z=max_z,
                thickness=thickness,
                frame_rate=frame_rate,
                mesh=mesh,
                planes=planes,
                extrudes=extrudes,
                joins=joins,
                holds_sol=holds_sol,
                writes_balance=writes_balance,
                routes_sol=routes_sol,
            )

        return self._call(work)

    def store_scaffold_figure(
        self,
        *,
        node_id: object,
        participant_id: object,
        x: object,
        y: object,
        z: object,
        status: object = None,
        joints: object = None,
        movement_mode: object = None,
        yaw: object = None,
        pitch: object = None,
        look_target: object = None,
        articulates: object = False,
        joins: object = False,
        holds_sol: object = False,
        writes_balance: object = False,
        routes_sol: object = False,
    ) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            return live_scaffold_figure.store_scaffold_figure(
                conn,
                node_id=node_id,
                participant_id=participant_id,
                x=x,
                y=y,
                z=z,
                status=status,
                joints=joints,
                movement_mode=movement_mode,
                yaw=yaw,
                pitch=pitch,
                look_target=look_target,
                articulates=articulates,
                joins=joins,
                holds_sol=holds_sol,
                writes_balance=writes_balance,
                routes_sol=routes_sol,
            )

        return self._call(work)

    def store_scaffold_object(
        self,
        *,
        node_id: object,
        object_id: object,
        kind: object,
        owner_id: object,
        x: object,
        y: object,
        z: object,
        artifact_pointer: object = None,
        primitive: object = None,
        rotation: object = None,
        mesh: object = False,
        texture: object = False,
        rasterizes: object = False,
        joins: object = False,
        holds_sol: object = False,
        writes_balance: object = False,
        routes_sol: object = False,
    ) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            return live_scaffold_object.store_scaffold_object(
                conn,
                node_id=node_id,
                object_id=object_id,
                kind=kind,
                owner_id=owner_id,
                x=x,
                y=y,
                z=z,
                artifact_pointer=artifact_pointer,
                primitive=primitive,
                rotation=rotation,
                mesh=mesh,
                texture=texture,
                rasterizes=rasterizes,
                joins=joins,
                holds_sol=holds_sol,
                writes_balance=writes_balance,
                routes_sol=routes_sol,
            )

        return self._call(work)

    def store_scaffold_aperture(
        self,
        *,
        node_id: object,
        portal_pair_id: object,
        portal_id: object,
        room_id: object,
        open: object,
        active: object,
        placed: object,
        shape: object = None,
        extrudes: object = False,
        traverses: object = False,
        joins: object = False,
        holds_sol: object = False,
        writes_balance: object = False,
        routes_sol: object = False,
    ) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            return live_scaffold_aperture.store_scaffold_aperture(
                conn,
                node_id=node_id,
                portal_pair_id=portal_pair_id,
                portal_id=portal_id,
                room_id=room_id,
                open=open,
                active=active,
                placed=placed,
                shape=shape,
                extrudes=extrudes,
                traverses=traverses,
                joins=joins,
                holds_sol=holds_sol,
                writes_balance=writes_balance,
                routes_sol=routes_sol,
            )

        return self._call(work)

    def store_scaffold_bind(
        self,
        *,
        node_id: object,
        object_id: object,
        other_object_id: object,
        artifact_pointer: object,
        bound_object_id: object,
        bleeds: object = False,
        emote_kv: object = False,
        checkpoint: object = None,
        loads_on_node: object = False,
        size: object = None,
        swap_ms: object = None,
        fetches: object = False,
        stalls: object = False,
        joins: object = False,
        holds_sol: object = False,
        writes_balance: object = False,
        routes_sol: object = False,
    ) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            return live_scaffold_bind.store_scaffold_bind(
                conn,
                node_id=node_id,
                object_id=object_id,
                other_object_id=other_object_id,
                artifact_pointer=artifact_pointer,
                bound_object_id=bound_object_id,
                bleeds=bleeds,
                emote_kv=emote_kv,
                checkpoint=checkpoint,
                loads_on_node=loads_on_node,
                size=size,
                swap_ms=swap_ms,
                fetches=fetches,
                stalls=stalls,
                joins=joins,
                holds_sol=holds_sol,
                writes_balance=writes_balance,
                routes_sol=routes_sol,
            )

        return self._call(work)

    def store_scaffold_cache(
        self,
        *,
        node_id: object,
        viewer_id: object,
        object_id: object,
        artifact_pointer: object,
        cached: object,
        dropped: object,
        presented: object,
        on_node: object = False,
        fetches: object = False,
        joins: object = False,
        holds_sol: object = False,
        writes_balance: object = False,
        routes_sol: object = False,
    ) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            return live_scaffold_cache.store_scaffold_cache(
                conn,
                node_id=node_id,
                viewer_id=viewer_id,
                object_id=object_id,
                artifact_pointer=artifact_pointer,
                cached=cached,
                dropped=dropped,
                presented=presented,
                on_node=on_node,
                fetches=fetches,
                joins=joins,
                holds_sol=holds_sol,
                writes_balance=writes_balance,
                routes_sol=routes_sol,
            )

        return self._call(work)

    def store_scaffold_stage(
        self,
        *,
        node_id: object,
        viewer_id: object,
        step: object,
        returns_frame: object = False,
        returns_mask: object = False,
        writes_position: object = False,
        composites: object = False,
        delta_bytes: object = None,
        runs: object = False,
        joins: object = False,
        holds_sol: object = False,
        writes_balance: object = False,
        routes_sol: object = False,
    ) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            return live_scaffold_stage.store_scaffold_stage(
                conn,
                node_id=node_id,
                viewer_id=viewer_id,
                step=step,
                returns_frame=returns_frame,
                returns_mask=returns_mask,
                writes_position=writes_position,
                composites=composites,
                delta_bytes=delta_bytes,
                runs=runs,
                joins=joins,
                holds_sol=holds_sol,
                writes_balance=writes_balance,
                routes_sol=routes_sol,
            )

        return self._call(work)

    def store_scaffold_conditioning(
        self,
        *,
        node_id: object,
        participant_id: object,
        message_id: object,
        pose_name: object = None,
        carries_text: object = False,
        writes_kv: object = False,
        codebook: object = None,
        decay: object = None,
        requires_encoder: object = False,
        encodes: object = False,
        joins: object = False,
        holds_sol: object = False,
        writes_balance: object = False,
        routes_sol: object = False,
    ) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            return live_scaffold_conditioning.store_scaffold_conditioning(
                conn,
                node_id=node_id,
                participant_id=participant_id,
                message_id=message_id,
                pose_name=pose_name,
                carries_text=carries_text,
                writes_kv=writes_kv,
                codebook=codebook,
                decay=decay,
                requires_encoder=requires_encoder,
                encodes=encodes,
                joins=joins,
                holds_sol=holds_sol,
                writes_balance=writes_balance,
                routes_sol=routes_sol,
            )

        return self._call(work)

    def store_scaffold_label(
        self,
        *,
        node_id: object,
        scaffold_id: object,
        checkpoint: object = None,
        latent_width: object = None,
        latent_height: object = None,
        other_scaffold_id: object = None,
        contract_name: object = False,
        contract_latent: object = False,
        changes_scaffold: object = False,
        measured: object = False,
        runs: object = False,
        joins: object = False,
        holds_sol: object = False,
        writes_balance: object = False,
        routes_sol: object = False,
    ) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            return live_scaffold_label.store_scaffold_label(
                conn,
                node_id=node_id,
                scaffold_id=scaffold_id,
                checkpoint=checkpoint,
                latent_width=latent_width,
                latent_height=latent_height,
                other_scaffold_id=other_scaffold_id,
                contract_name=contract_name,
                contract_latent=contract_latent,
                changes_scaffold=changes_scaffold,
                measured=measured,
                runs=runs,
                joins=joins,
                holds_sol=holds_sol,
                writes_balance=writes_balance,
                routes_sol=routes_sol,
            )

        return self._call(work)

    def store_scaffold_layout(
        self,
        *,
        node_id: object,
        viewer_id: object,
        gpu_count: object,
        presented: object,
        card_index: object = None,
        stage_on_card: object = None,
        requires_two: object = False,
        assigns: object = False,
        joins: object = False,
        holds_sol: object = False,
        writes_balance: object = False,
        routes_sol: object = False,
    ) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            return live_scaffold_layout.store_scaffold_layout(
                conn,
                node_id=node_id,
                viewer_id=viewer_id,
                gpu_count=gpu_count,
                presented=presented,
                card_index=card_index,
                stage_on_card=stage_on_card,
                requires_two=requires_two,
                assigns=assigns,
                joins=joins,
                holds_sol=holds_sol,
                writes_balance=writes_balance,
                routes_sol=routes_sol,
            )

        return self._call(work)

    def store_scaffold_flow(
        self,
        *,
        node_id: object,
        viewer_id: object,
        from_frame: object,
        to_frame: object,
        fills: object,
        rejected: object = False,
        replaces_position: object = False,
        stores_fill: object = False,
        rate_from: object = None,
        rate_to: object = None,
        draws: object = False,
        joins: object = False,
        holds_sol: object = False,
        writes_balance: object = False,
        routes_sol: object = False,
    ) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            return live_scaffold_flow.store_scaffold_flow(
                conn,
                node_id=node_id,
                viewer_id=viewer_id,
                from_frame=from_frame,
                to_frame=to_frame,
                fills=fills,
                rejected=rejected,
                replaces_position=replaces_position,
                stores_fill=stores_fill,
                rate_from=rate_from,
                rate_to=rate_to,
                draws=draws,
                joins=joins,
                holds_sol=holds_sol,
                writes_balance=writes_balance,
                routes_sol=routes_sol,
            )

        return self._call(work)

    def store_scaffold_smelt(
        self,
        *,
        node_id: object,
        plugin_id: object,
        object_id: object,
        artifact_pointer: object,
        on_client: object,
        plugin: object,
        writes_weight: object = False,
        replaces_pointer: object = False,
        required: object = False,
        built: object = False,
        core: object = False,
        stage: object = None,
        on_path: object = "none",
        smelts: object = False,
        joins: object = False,
        holds_sol: object = False,
        writes_balance: object = False,
        routes_sol: object = False,
    ) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            return live_scaffold_smelt.store_scaffold_smelt(
                conn,
                node_id=node_id,
                plugin_id=plugin_id,
                object_id=object_id,
                artifact_pointer=artifact_pointer,
                on_client=on_client,
                plugin=plugin,
                writes_weight=writes_weight,
                replaces_pointer=replaces_pointer,
                required=required,
                built=built,
                core=core,
                stage=stage,
                on_path=on_path,
                smelts=smelts,
                joins=joins,
                holds_sol=holds_sol,
                writes_balance=writes_balance,
                routes_sol=routes_sol,
            )

        return self._call(work)

    def store_object_stream_body(
        self,
        *,
        node_id: object,
        body_id: object,
        position_x: object,
        position_y: object,
        position_z: object,
        facing: object,
        velocity_x: object,
        velocity_y: object,
        velocity_z: object,
        room_id: object,
        movement_rule: object,
        resolved: object,
        produced_by: object = "node",
        joins: object = False,
        blocking: object = False,
        pixels: object = False,
        skeleton: object = False,
        camera: object = False,
        holds_sol: object = False,
        writes_balance: object = False,
        routes_sol: object = False,
    ) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            return live_object_stream.store_object_stream_body(
                conn,
                node_id=node_id,
                body_id=body_id,
                position_x=position_x,
                position_y=position_y,
                position_z=position_z,
                facing=facing,
                velocity_x=velocity_x,
                velocity_y=velocity_y,
                velocity_z=velocity_z,
                room_id=room_id,
                movement_rule=movement_rule,
                resolved=resolved,
                produced_by=produced_by,
                joins=joins,
                blocking=blocking,
                pixels=pixels,
                skeleton=skeleton,
                camera=camera,
                holds_sol=holds_sol,
                writes_balance=writes_balance,
                routes_sol=routes_sol,
            )

        return self._call(work)

    def store_stream_rule(
        self,
        *,
        node_id: object,
        room_id: object,
        sight_meters: object,
        hearing_meters: object,
        gravity: object,
        speed_meters: object,
        granted: object,
        before_tick: object,
        blocking: object = (),
        shared: object = True,
        per_connection: object = False,
        joins: object = False,
        writes_position: object = False,
        pixels: object = False,
        skeleton: object = False,
        camera: object = False,
        holds_sol: object = False,
        writes_balance: object = False,
        routes_sol: object = False,
    ) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            return live_stream_rule.store_stream_rule(
                conn,
                node_id=node_id,
                room_id=room_id,
                sight_meters=sight_meters,
                hearing_meters=hearing_meters,
                gravity=gravity,
                speed_meters=speed_meters,
                granted=granted,
                before_tick=before_tick,
                blocking=blocking,
                shared=shared,
                per_connection=per_connection,
                joins=joins,
                writes_position=writes_position,
                pixels=pixels,
                skeleton=skeleton,
                camera=camera,
                holds_sol=holds_sol,
                writes_balance=writes_balance,
                routes_sol=routes_sol,
            )

        return self._call(work)

    def store_stream_tick(
        self,
        *,
        node_id: object,
        room_id: object,
        body_id: object,
        movement_rule: object,
        position_x: object,
        position_y: object,
        position_z: object,
        once: object,
        shared: object,
        resolved: object,
        drawn_ahead: object = False,
        per_connection: object = False,
        joins: object = False,
        pixels: object = False,
        skeleton: object = False,
        camera: object = False,
        holds_sol: object = False,
        writes_balance: object = False,
        routes_sol: object = False,
    ) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            return live_stream_tick.store_stream_tick(
                conn,
                node_id=node_id,
                room_id=room_id,
                body_id=body_id,
                movement_rule=movement_rule,
                position_x=position_x,
                position_y=position_y,
                position_z=position_z,
                once=once,
                shared=shared,
                resolved=resolved,
                drawn_ahead=drawn_ahead,
                per_connection=per_connection,
                joins=joins,
                pixels=pixels,
                skeleton=skeleton,
                camera=camera,
                holds_sol=holds_sol,
                writes_balance=writes_balance,
                routes_sol=routes_sol,
            )

        return self._call(work)

    def store_stream_write(
        self,
        *,
        node_id: object,
        plugin_id: object,
        body_id: object,
        room_id: object,
        position_x: object,
        position_y: object,
        position_z: object,
        carried_x: object,
        carried_y: object,
        carried_z: object,
        granted: object,
        carried: object,
        committed_by: object = "node",
        commits: object = False,
        joins: object = False,
        holds_sol: object = False,
        writes_balance: object = False,
        routes_sol: object = False,
    ) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            return live_stream_write.store_stream_write(
                conn,
                node_id=node_id,
                plugin_id=plugin_id,
                body_id=body_id,
                room_id=room_id,
                position_x=position_x,
                position_y=position_y,
                position_z=position_z,
                carried_x=carried_x,
                carried_y=carried_y,
                carried_z=carried_z,
                granted=granted,
                carried=carried,
                committed_by=committed_by,
                commits=commits,
                joins=joins,
                holds_sol=holds_sol,
                writes_balance=writes_balance,
                routes_sol=routes_sol,
            )

        return self._call(work)

    def store_stream_delivery(
        self,
        *,
        node_id: object,
        connection_id: object,
        body_id: object,
        room_id: object,
        position_x: object,
        position_y: object,
        position_z: object,
        action: object,
        granted: object,
        after_tick: object,
        hint: object = None,
        shared: object = False,
        rewrites_position: object = False,
        joins: object = False,
        pixels: object = False,
        skeleton: object = False,
        camera: object = False,
        holds_sol: object = False,
        writes_balance: object = False,
        routes_sol: object = False,
    ) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            return live_stream_delivery.store_stream_delivery(
                conn,
                node_id=node_id,
                connection_id=connection_id,
                body_id=body_id,
                room_id=room_id,
                position_x=position_x,
                position_y=position_y,
                position_z=position_z,
                action=action,
                granted=granted,
                after_tick=after_tick,
                hint=hint,
                shared=shared,
                rewrites_position=rewrites_position,
                joins=joins,
                pixels=pixels,
                skeleton=skeleton,
                camera=camera,
                holds_sol=holds_sol,
                writes_balance=writes_balance,
                routes_sol=routes_sol,
            )

        return self._call(work)

    def store_stream_sight(
        self,
        *,
        node_id: object,
        viewer_id: object,
        body_id: object,
        viewer_room_id: object,
        body_room_id: object,
        viewer_x: object,
        viewer_y: object,
        viewer_z: object,
        body_x: object,
        body_y: object,
        body_z: object,
        sight_meters: object,
        line_open: object,
        blocking: object,
        joins: object = False,
        grants_room: object = False,
        holds_sol: object = False,
        writes_balance: object = False,
        routes_sol: object = False,
    ) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            return live_stream_sight.store_stream_sight(
                conn,
                node_id=node_id,
                viewer_id=viewer_id,
                body_id=body_id,
                viewer_room_id=viewer_room_id,
                body_room_id=body_room_id,
                viewer_x=viewer_x,
                viewer_y=viewer_y,
                viewer_z=viewer_z,
                body_x=body_x,
                body_y=body_y,
                body_z=body_z,
                sight_meters=sight_meters,
                line_open=line_open,
                blocking=blocking,
                joins=joins,
                grants_room=grants_room,
                holds_sol=holds_sol,
                writes_balance=writes_balance,
                routes_sol=routes_sol,
            )

        return self._call(work)

    def store_stream_grant(
        self,
        *,
        node_id: object,
        owner_id: object,
        plugin_id: object,
        order: object,
        covers_stream: object,
        live: object,
        proposes_speed: object = False,
        inside_grant: object = True,
        issued_by: object = "node",
        joins: object = False,
        writes_position: object = False,
        holds_sol: object = False,
        writes_balance: object = False,
        routes_sol: object = False,
    ) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            return live_stream_grant.store_stream_grant(
                conn,
                node_id=node_id,
                owner_id=owner_id,
                plugin_id=plugin_id,
                order=order,
                covers_stream=covers_stream,
                live=live,
                proposes_speed=proposes_speed,
                inside_grant=inside_grant,
                issued_by=issued_by,
                joins=joins,
                writes_position=writes_position,
                holds_sol=holds_sol,
                writes_balance=writes_balance,
                routes_sol=routes_sol,
            )

        return self._call(work)

    def store_stream_reach(
        self,
        *,
        node_id: object,
        connection_id: object,
        room_id: object,
        stand_x: object,
        stand_y: object,
        stand_z: object,
        visual_meters: object,
        hearing_meters: object,
        gravity: object,
        speed_meters: object,
        per_connection: object = True,
        physics_shared: object = True,
        shared_range: object = False,
        physics_per_connection: object = False,
        joins: object = False,
        writes_position: object = False,
        holds_sol: object = False,
        writes_balance: object = False,
        routes_sol: object = False,
    ) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            return live_stream_reach.store_stream_reach(
                conn,
                node_id=node_id,
                connection_id=connection_id,
                room_id=room_id,
                stand_x=stand_x,
                stand_y=stand_y,
                stand_z=stand_z,
                visual_meters=visual_meters,
                hearing_meters=hearing_meters,
                gravity=gravity,
                speed_meters=speed_meters,
                per_connection=per_connection,
                physics_shared=physics_shared,
                shared_range=shared_range,
                physics_per_connection=physics_per_connection,
                joins=joins,
                writes_position=writes_position,
                holds_sol=holds_sol,
                writes_balance=writes_balance,
                routes_sol=routes_sol,
            )

        return self._call(work)

    def store_stream_reader(
        self,
        *,
        node_id: object,
        reader_id: object,
        stream_id: object,
        reader: object,
        stood_room_id: object,
        desk_room_id: object,
        reads_position: object,
        reads_room: object,
        reads_rule: object,
        draws: object,
        wider: object,
        joins: object = False,
        acts: object = False,
        pixels_on_node: object = False,
        holds_sol: object = False,
        writes_balance: object = False,
        routes_sol: object = False,
    ) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            return live_stream_reader.store_stream_reader(
                conn,
                node_id=node_id,
                reader_id=reader_id,
                stream_id=stream_id,
                reader=reader,
                stood_room_id=stood_room_id,
                desk_room_id=desk_room_id,
                reads_position=reads_position,
                reads_room=reads_room,
                reads_rule=reads_rule,
                draws=draws,
                wider=wider,
                joins=joins,
                acts=acts,
                pixels_on_node=pixels_on_node,
                holds_sol=holds_sol,
                writes_balance=writes_balance,
                routes_sol=routes_sol,
            )

        return self._call(work)

    def store_stream_wall(
        self,
        *,
        node_id: object,
        wall_id: object,
        room_id: object,
        in_stream: object,
        blocking: object,
        cuts_view: object,
        marked_by: object = "node",
        joins: object = False,
        hides: object = False,
        holds_sol: object = False,
        writes_balance: object = False,
        routes_sol: object = False,
    ) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            return live_stream_wall.store_stream_wall(
                conn,
                node_id=node_id,
                wall_id=wall_id,
                room_id=room_id,
                in_stream=in_stream,
                blocking=blocking,
                cuts_view=cuts_view,
                marked_by=marked_by,
                joins=joins,
                hides=hides,
                holds_sol=holds_sol,
                writes_balance=writes_balance,
                routes_sol=routes_sol,
            )

        return self._call(work)

    def store_stream_view(
        self,
        *,
        node_id: object,
        plugin_id: object,
        view: object,
        reads: object,
        draws: object,
        built: object = False,
        produces: object = False,
        on_path: object = "none",
        joins: object = False,
        pixels_on_node: object = False,
        holds_sol: object = False,
        writes_balance: object = False,
        routes_sol: object = False,
    ) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            return live_stream_view.store_stream_view(
                conn,
                node_id=node_id,
                plugin_id=plugin_id,
                view=view,
                reads=reads,
                draws=draws,
                built=built,
                produces=produces,
                on_path=on_path,
                joins=joins,
                pixels_on_node=pixels_on_node,
                holds_sol=holds_sol,
                writes_balance=writes_balance,
                routes_sol=routes_sol,
            )

        return self._call(work)

    def store_stream_neighbor(
        self,
        *,
        node_id: object,
        viewer_id: object,
        body_id: object,
        viewer_room_id: object,
        body_room_id: object,
        viewer_gravity: object,
        body_gravity: object,
        viewer_speed: object,
        body_speed: object,
        viewer_rule: object,
        body_rule: object,
        next_rule: object,
        line_open: object,
        shared_gravity: object = False,
        joins: object = False,
        grants_room: object = False,
        simulates: object = False,
        holds_sol: object = False,
        writes_balance: object = False,
        routes_sol: object = False,
    ) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            return live_stream_neighbor.store_stream_neighbor(
                conn,
                node_id=node_id,
                viewer_id=viewer_id,
                body_id=body_id,
                viewer_room_id=viewer_room_id,
                body_room_id=body_room_id,
                viewer_gravity=viewer_gravity,
                body_gravity=body_gravity,
                viewer_speed=viewer_speed,
                body_speed=body_speed,
                viewer_rule=viewer_rule,
                body_rule=body_rule,
                next_rule=next_rule,
                line_open=line_open,
                shared_gravity=shared_gravity,
                joins=joins,
                grants_room=grants_room,
                simulates=simulates,
                holds_sol=holds_sol,
                writes_balance=writes_balance,
                routes_sol=routes_sol,
            )

        return self._call(work)

    def store_stream_fanout(
        self,
        *,
        node_id: object,
        body_id: object,
        room_id: object,
        movement_rule: object,
        position_x: object,
        position_y: object,
        position_z: object,
        copies: object = (),
        blind: object = (),
        once: object = True,
        sends: object = False,
        joins: object = False,
        holds_sol: object = False,
        writes_balance: object = False,
        routes_sol: object = False,
    ) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            return live_stream_fanout.store_stream_fanout(
                conn,
                node_id=node_id,
                body_id=body_id,
                room_id=room_id,
                movement_rule=movement_rule,
                position_x=position_x,
                position_y=position_y,
                position_z=position_z,
                copies=copies,
                blind=blind,
                once=once,
                sends=sends,
                joins=joins,
                holds_sol=holds_sol,
                writes_balance=writes_balance,
                routes_sol=routes_sol,
            )

        return self._call(work)

    def store_stream_guess(
        self,
        *,
        node_id: object,
        body_id: object,
        guess_x: object,
        guess_y: object,
        guess_z: object,
        packet_x: object,
        packet_y: object,
        packet_z: object,
        between_packets: object,
        replaced: object,
        resolved: object,
        stored: object = False,
        draws: object = False,
        joins: object = False,
        holds_sol: object = False,
        writes_balance: object = False,
        routes_sol: object = False,
    ) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            return live_stream_guess.store_stream_guess(
                conn,
                node_id=node_id,
                body_id=body_id,
                guess_x=guess_x,
                guess_y=guess_y,
                guess_z=guess_z,
                packet_x=packet_x,
                packet_y=packet_y,
                packet_z=packet_z,
                between_packets=between_packets,
                replaced=replaced,
                resolved=resolved,
                stored=stored,
                draws=draws,
                joins=joins,
                holds_sol=holds_sol,
                writes_balance=writes_balance,
                routes_sol=routes_sol,
            )

        return self._call(work)

    def store_stream_paint(
        self,
        *,
        node_id: object,
        plugin_id: object,
        paint: object,
        on_top: object,
        built: object = False,
        pixels_on_node: object = False,
        mesh_on_wire: object = False,
        hud_in_model: object = False,
        produces: object = False,
        joins: object = False,
        holds_sol: object = False,
        writes_balance: object = False,
        routes_sol: object = False,
    ) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            return live_stream_paint.store_stream_paint(
                conn,
                node_id=node_id,
                plugin_id=plugin_id,
                paint=paint,
                on_top=on_top,
                built=built,
                pixels_on_node=pixels_on_node,
                mesh_on_wire=mesh_on_wire,
                hud_in_model=hud_in_model,
                produces=produces,
                joins=joins,
                holds_sol=holds_sol,
                writes_balance=writes_balance,
                routes_sol=routes_sol,
            )

        return self._call(work)

    def store_stream_stop(
        self,
        *,
        node_id: object,
        wall_id: object,
        owner_id: object,
        room_id: object,
        blocking: object,
        stops: object,
        in_stream: object,
        set_by: object = "owner",
        moves: object = False,
        joins: object = False,
        holds_sol: object = False,
        writes_balance: object = False,
        routes_sol: object = False,
    ) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            return live_stream_stop.store_stream_stop(
                conn,
                node_id=node_id,
                wall_id=wall_id,
                owner_id=owner_id,
                room_id=room_id,
                blocking=blocking,
                stops=stops,
                in_stream=in_stream,
                set_by=set_by,
                moves=moves,
                joins=joins,
                holds_sol=holds_sol,
                writes_balance=writes_balance,
                routes_sol=routes_sol,
            )

        return self._call(work)

    def store_stream_act(
        self,
        *,
        node_id: object,
        reader_id: object,
        body_id: object,
        room_id: object,
        action_room_id: object,
        stood_room_id: object,
        movement_rule: object,
        reads_position: object,
        reads_room: object,
        reads_rule: object,
        acts: object,
        performs: object = False,
        moves_stand: object = False,
        draws: object = False,
        joins: object = False,
        holds_sol: object = False,
        writes_balance: object = False,
        routes_sol: object = False,
    ) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            return live_stream_act.store_stream_act(
                conn,
                node_id=node_id,
                reader_id=reader_id,
                body_id=body_id,
                room_id=room_id,
                action_room_id=action_room_id,
                stood_room_id=stood_room_id,
                movement_rule=movement_rule,
                reads_position=reads_position,
                reads_room=reads_room,
                reads_rule=reads_rule,
                acts=acts,
                performs=performs,
                moves_stand=moves_stand,
                draws=draws,
                joins=joins,
                holds_sol=holds_sol,
                writes_balance=writes_balance,
                routes_sol=routes_sol,
            )

        return self._call(work)

    def open_listing(
        self,
        *,
        listing_id: str,
        seller_subject_id: str,
        asset_refs: list[str],
        payment: str,
        status: str,
        created_at: int,
        expires_at: int,
        listed_price: int | None = None,
        listing_wallet: str | None = None,
        identity_wallet: str | None = None,
        holds_price: bool = False,
        writes_balance: bool = False,
        stores_signature: bool = False,
    ) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            return trade.open_listing(
                conn,
                listing_id=listing_id,
                seller_subject_id=seller_subject_id,
                asset_refs=asset_refs,
                payment=payment,
                status=status,
                created_at=created_at,
                expires_at=expires_at,
                listed_price=listed_price,
                listing_wallet=listing_wallet,
                identity_wallet=identity_wallet,
                holds_price=holds_price,
                writes_balance=writes_balance,
                stores_signature=stores_signature,
            )

        return self._call(work)

    def cancel_listing(
        self,
        *,
        listing_id: str,
        seller_subject_id: str,
        hands_item_over: bool = False,
        writes_balance: bool = False,
        holds_price: bool = False,
    ) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            return trade.cancel_listing(
                conn,
                listing_id=listing_id,
                seller_subject_id=seller_subject_id,
                hands_item_over=hands_item_over,
                writes_balance=writes_balance,
                holds_price=holds_price,
            )

        return self._call(work)

    def open_offer(
        self,
        *,
        offer_id: str,
        offeror_subject_id: str,
        counterparty_subject_id: str,
        offered_asset_refs: list[str],
        requested_asset_refs: list[str],
        payment: str,
        status: str,
        created_at: int,
        expires_at: int,
        listed_price: int | None = None,
        holds_sol: bool = False,
        writes_balance: bool = False,
    ) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            return offer.open_offer(
                conn,
                offer_id=offer_id,
                offeror_subject_id=offeror_subject_id,
                counterparty_subject_id=counterparty_subject_id,
                offered_asset_refs=offered_asset_refs,
                requested_asset_refs=requested_asset_refs,
                payment=payment,
                status=status,
                created_at=created_at,
                expires_at=expires_at,
                listed_price=listed_price,
                holds_sol=holds_sol,
                writes_balance=writes_balance,
            )

        return self._call(work)

    def accept_offer(
        self,
        *,
        offer_id: str,
        accepted_at: int,
        moves_sol: bool = False,
        writes_balance: bool = False,
    ) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            return offer.accept_offer(
                conn,
                offer_id=offer_id,
                accepted_at=accepted_at,
                moves_sol=moves_sol,
                writes_balance=writes_balance,
            )

        return self._call(work)

    def reject_offer(
        self,
        *,
        offer_id: str,
        writes_balance: bool = False,
    ) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            return offer.reject_offer(
                conn,
                offer_id=offer_id,
                writes_balance=writes_balance,
            )

        return self._call(work)

    def expire_offer(
        self,
        *,
        offer_id: str,
        now: int,
    ) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            return offer.expire_offer(conn, offer_id=offer_id, now=now)

        return self._call(work)

    def store_escrow(
        self,
        *,
        escrow_id: str,
        sale_id: str,
        owner_subject_id: str,
        escrow_agent_subject_id: str,
        asset_refs: list[str],
        payment_ref: str,
        from_status: str,
        to_status: str,
        custody_subject_id: str,
        opened_at: int,
        expires_at: int,
        holds_sol: bool = False,
        sol_in_escrow: int = 0,
        writes_balance: bool = False,
        rewrites_history: bool = False,
        transfers_ownership: bool = False,
    ) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            return escrow.store_escrow(
                conn,
                escrow_id=escrow_id,
                sale_id=sale_id,
                owner_subject_id=owner_subject_id,
                escrow_agent_subject_id=escrow_agent_subject_id,
                asset_refs=asset_refs,
                payment_ref=payment_ref,
                from_status=from_status,
                to_status=to_status,
                custody_subject_id=custody_subject_id,
                opened_at=opened_at,
                expires_at=expires_at,
                holds_sol=holds_sol,
                sol_in_escrow=sol_in_escrow,
                writes_balance=writes_balance,
                rewrites_history=rewrites_history,
                transfers_ownership=transfers_ownership,
            )

        return self._call(work)

    def start_lease(
        self,
        *,
        lease_id: str,
        owner_subject_id: str,
        lessee_subject_id: str,
        asset_refs: list[str],
        lease_scope: str,
        status: str,
        started_at: int,
        expires_at: int,
        recall_blocked: bool,
        possession_subject_id: str,
        parcel_rent: bool = False,
        holds_sol: bool = False,
        writes_balance: bool = False,
        transfers_ownership: bool = False,
    ) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            return lease.start_lease(
                conn,
                lease_id=lease_id,
                owner_subject_id=owner_subject_id,
                lessee_subject_id=lessee_subject_id,
                asset_refs=asset_refs,
                lease_scope=lease_scope,
                status=status,
                started_at=started_at,
                expires_at=expires_at,
                recall_blocked=recall_blocked,
                possession_subject_id=possession_subject_id,
                parcel_rent=parcel_rent,
                holds_sol=holds_sol,
                writes_balance=writes_balance,
                transfers_ownership=transfers_ownership,
            )

        return self._call(work)

    def end_lease(
        self,
        *,
        lease_id: str,
        ended_at: int,
        possession_subject_id: str,
        recall_blocked: bool,
        writes_balance: bool = False,
        transfers_ownership: bool = False,
        holds_sol: bool = False,
    ) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            return lease.end_lease(
                conn,
                lease_id=lease_id,
                ended_at=ended_at,
                possession_subject_id=possession_subject_id,
                recall_blocked=recall_blocked,
                writes_balance=writes_balance,
                transfers_ownership=transfers_ownership,
                holds_sol=holds_sol,
            )

        return self._call(work)

    def store_ownership(
        self,
        *,
        ownership_id: str,
        asset_ref: str,
        owner_subject_id: str,
        owner_subject_type: str,
        prior_owner_subject_id: str,
        buyer_subject_id: str,
        acquired_via_event_id: str,
        acquired_at: int,
        record_state: str,
        prior_visible: bool,
        signature_seen: bool,
        direct_gift: bool,
        two_active: bool = False,
        holds_sol: bool = False,
        writes_balance: bool = False,
        timer_expired: bool = False,
        fee_signature: str | None = None,
    ) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            return ownership.store_ownership(
                conn,
                ownership_id=ownership_id,
                asset_ref=asset_ref,
                owner_subject_id=owner_subject_id,
                owner_subject_type=owner_subject_type,
                prior_owner_subject_id=prior_owner_subject_id,
                buyer_subject_id=buyer_subject_id,
                acquired_via_event_id=acquired_via_event_id,
                acquired_at=acquired_at,
                record_state=record_state,
                prior_visible=prior_visible,
                signature_seen=signature_seen,
                direct_gift=direct_gift,
                two_active=two_active,
                holds_sol=holds_sol,
                writes_balance=writes_balance,
                timer_expired=timer_expired,
                fee_signature=fee_signature,
            )

        return self._call(work)

    def remember_fee_signature(
        self,
        *,
        signature: str,
        recipient_wallet: str,
        principal: int,
        kind: str = "listed_item",
    ) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            return seen_fee.remember(
                conn,
                signature=signature,
                recipient_wallet=recipient_wallet,
                principal=principal,
                kind=kind,
            )

        return self._call(work)

    def remember_rent_signature(
        self,
        *,
        signature: str,
        contract_id: str,
        renter_wallet: str,
        landlord_wallet: str,
        principal: int,
        kind: str = "rent_open",
    ) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            return seen_rent.remember(
                conn,
                signature=signature,
                kind=kind,
                contract_id=contract_id,
                renter_wallet=renter_wallet,
                landlord_wallet=landlord_wallet,
                principal=principal,
            )

        return self._call(work)

    def remember_ad_signature(
        self,
        *,
        signature: str,
        ad_account: str,
        category: str,
        pay_wallet: str,
        ranking_payment: int,
        kind: str = "ad_bid",
    ) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            return seen_ad.remember(
                conn,
                signature=signature,
                kind=kind,
                ad_account=ad_account,
                category=category,
                pay_wallet=pay_wallet,
                ranking_payment=ranking_payment,
            )

        return self._call(work)

    def store_possession(
        self,
        *,
        possession_id: str,
        asset_ref: str,
        owner_subject_id: str,
        possessor_subject_id: str,
        possessor_subject_type: str,
        location_type: str,
        location_ref: str,
        record_state: str,
        effective_from: int,
        owner_changed: bool = False,
        item_deleted: bool = False,
        holds_sol: bool = False,
        writes_balance: bool = False,
    ) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            return possession.store_possession(
                conn,
                possession_id=possession_id,
                asset_ref=asset_ref,
                owner_subject_id=owner_subject_id,
                possessor_subject_id=possessor_subject_id,
                possessor_subject_type=possessor_subject_type,
                location_type=location_type,
                location_ref=location_ref,
                record_state=record_state,
                effective_from=effective_from,
                owner_changed=owner_changed,
                item_deleted=item_deleted,
                holds_sol=holds_sol,
                writes_balance=writes_balance,
            )

        return self._call(work)

    def store_grant(
        self,
        *,
        control_grant_id: str,
        asset_ref: str,
        grantee_subject_id: str,
        grantee_subject_type: str,
        grantor_subject_id: str,
        grantor_subject_type: str,
        control_scope: str,
        record_state: str,
        issued_at: int,
        expires_at: int | None,
        possession_required: bool = False,
        owner_changed: bool = False,
        asset_destroyed: bool = False,
        holds_sol: bool = False,
        writes_balance: bool = False,
    ) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            return control_grant.store_grant(
                conn,
                control_grant_id=control_grant_id,
                asset_ref=asset_ref,
                grantee_subject_id=grantee_subject_id,
                grantee_subject_type=grantee_subject_type,
                grantor_subject_id=grantor_subject_id,
                grantor_subject_type=grantor_subject_type,
                control_scope=control_scope,
                record_state=record_state,
                issued_at=issued_at,
                expires_at=expires_at,
                possession_required=possession_required,
                owner_changed=owner_changed,
                asset_destroyed=asset_destroyed,
                holds_sol=holds_sol,
                writes_balance=writes_balance,
            )

        return self._call(work)

    def store_revoke(
        self,
        *,
        control_grant_id: str,
        asset_ref: str,
        grantee_subject_id: str,
        record_state: str,
        revoked_at: int,
        revocation_reason: str,
        asset_moved: bool = False,
        owner_changed: bool = False,
        holds_sol: bool = False,
        writes_balance: bool = False,
    ) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            return control_grant.store_revoke(
                conn,
                control_grant_id=control_grant_id,
                asset_ref=asset_ref,
                grantee_subject_id=grantee_subject_id,
                record_state=record_state,
                revoked_at=revoked_at,
                revocation_reason=revocation_reason,
                asset_moved=asset_moved,
                owner_changed=owner_changed,
                holds_sol=holds_sol,
                writes_balance=writes_balance,
            )

        return self._call(work)

    def store_custody(
        self,
        *,
        custody_id: str,
        asset_ref: str,
        owner_subject_id: str,
        custodian_subject_id: str,
        custodian_subject_type: str,
        beneficiary_subject_id: str,
        release_condition_type: str,
        release_reason: str,
        record_state: str,
        accepted: bool,
        accepted_at: int | None,
        two_active: bool = False,
        owner_changed: bool = False,
        item_deleted: bool = False,
        holds_sol: bool = False,
        writes_balance: bool = False,
    ) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            return custody.store_custody(
                conn,
                custody_id=custody_id,
                asset_ref=asset_ref,
                owner_subject_id=owner_subject_id,
                custodian_subject_id=custodian_subject_id,
                custodian_subject_type=custodian_subject_type,
                beneficiary_subject_id=beneficiary_subject_id,
                release_condition_type=release_condition_type,
                release_reason=release_reason,
                record_state=record_state,
                accepted=accepted,
                accepted_at=accepted_at,
                two_active=two_active,
                owner_changed=owner_changed,
                item_deleted=item_deleted,
                holds_sol=holds_sol,
                writes_balance=writes_balance,
            )

        return self._call(work)

    def store_recall(
        self,
        *,
        asset_ref: str,
        owner_subject_id: str,
        possessor_subject_id: str,
        owner_location_ref: str,
        blocker_kind: str,
        blocker_id: str,
        block_ends_at: object,
        owner_changed: bool = False,
        item_deleted: bool = False,
        holds_sol: bool = False,
        writes_balance: bool = False,
    ) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            return owner_recall.store_recall(
                conn,
                asset_ref=asset_ref,
                owner_subject_id=owner_subject_id,
                possessor_subject_id=possessor_subject_id,
                owner_location_ref=owner_location_ref,
                blocker_kind=blocker_kind,
                blocker_id=blocker_id,
                block_ends_at=block_ends_at,
                owner_changed=owner_changed,
                item_deleted=item_deleted,
                holds_sol=holds_sol,
                writes_balance=writes_balance,
            )

        return self._call(work)

    def place_content(
        self,
        *,
        item_id: str,
        container_id: str,
        content_owner_id: str,
        container_owner_id: str,
        definition_type: str,
        held_count: int,
        capacity: int | None,
        allowed_types: list[str] | None,
        item_definition_type: str,
        is_locked: bool,
        ancestor_ids: list[str],
        max_nesting_depth: int,
    ) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            recorded = live_container_place.store_container_place(
                conn,
                item_id=item_id,
                container_id=container_id,
                content_owner_id=content_owner_id,
                container_owner_id=container_owner_id,
                definition_type=definition_type,
                held_count=held_count,
                capacity=capacity,
                allowed_types=allowed_types,
                item_definition_type=item_definition_type,
                is_locked=is_locked,
                ancestor_ids=ancestor_ids,
                max_nesting_depth=max_nesting_depth,
            )
            item_container.place_content(
                conn,
                item_id=item_id,
                container_id=container_id,
                content_owner_id=content_owner_id,
                container_owner_id=container_owner_id,
                definition_type=definition_type,
                held_count=held_count,
                capacity=capacity,
                allowed_types=allowed_types,
                item_definition_type=item_definition_type,
                is_locked=is_locked,
                ancestor_ids=ancestor_ids,
                max_nesting_depth=max_nesting_depth,
            )
            return recorded

        return self._call(work)

    def remove_content(
        self,
        *,
        item_id: str,
        container_id: str,
        content_owner_id: str,
        owner_changed: bool,
    ) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            recorded = live_container_remove.store_container_remove(
                conn,
                item_id=item_id,
                container_id=container_id,
                content_owner_id=content_owner_id,
                owner_changed=owner_changed,
            )
            item_container.remove_content(
                conn,
                item_id=item_id,
                container_id=container_id,
                content_owner_id=content_owner_id,
                owner_changed=owner_changed,
            )
            return recorded

        return self._call(work)

    def note_container_moved(
        self,
        *,
        container_id: str,
        rewrite_contents: bool,
    ) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            recorded = live_container_moved.store_container_moved(
                conn,
                container_id=container_id,
                rewrite_contents=rewrite_contents,
            )
            item_container.note_container_moved(
                conn,
                container_id=container_id,
                rewrite_contents=rewrite_contents,
            )
            return recorded

        return self._call(work)

    def release_container_contents(
        self,
        *,
        container_id: str,
        destroy_contents: bool,
        next_location: str,
    ) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            recorded = live_container_destroyed.store_container_destroyed(
                conn,
                container_id=container_id,
                destroy_contents=destroy_contents,
                next_location=next_location,
            )
            item_container.release_container_contents(
                conn,
                container_id=container_id,
                destroy_contents=destroy_contents,
                next_location=next_location,
            )
            return recorded

        return self._call(work)

    def store_split(
        self,
        *,
        item_id: str,
        new_item_id: str,
        definition_id: str,
        owner_subject_id: str,
        is_fungible: bool,
        quantity: int,
        left: int,
        right: int,
        definition_type: str,
    ) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            recorded = live_stack_split.store_stack_split(
                conn,
                item_id=item_id,
                new_item_id=new_item_id,
                definition_id=definition_id,
                owner_subject_id=owner_subject_id,
                is_fungible=is_fungible,
                quantity=quantity,
                left=left,
                right=right,
                definition_type=definition_type,
            )
            item_stack.store_split(
                conn,
                item_id=item_id,
                new_item_id=new_item_id,
                definition_id=definition_id,
                owner_subject_id=owner_subject_id,
                is_fungible=is_fungible,
                quantity=quantity,
                left=left,
                right=right,
                definition_type=definition_type,
            )
            return recorded

        return self._call(work)

    def store_merge(
        self,
        *,
        kept_item_id: str,
        consumed_item_id: str,
        definition_id: str,
        other_definition_id: str,
        owner_subject_id: str,
        other_owner_subject_id: str,
        location_type: str,
        location_ref: str,
        other_location_type: str,
        other_location_ref: str,
        is_fungible: bool,
        other_is_fungible: bool,
        quantity: int,
        other_quantity: int,
    ) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            recorded = live_stack_merge.store_stack_merge(
                conn,
                kept_item_id=kept_item_id,
                consumed_item_id=consumed_item_id,
                definition_id=definition_id,
                other_definition_id=other_definition_id,
                owner_subject_id=owner_subject_id,
                other_owner_subject_id=other_owner_subject_id,
                location_type=location_type,
                location_ref=location_ref,
                other_location_type=other_location_type,
                other_location_ref=other_location_ref,
                is_fungible=is_fungible,
                other_is_fungible=other_is_fungible,
                quantity=quantity,
                other_quantity=other_quantity,
            )
            item_stack.store_merge(
                conn,
                kept_item_id=kept_item_id,
                consumed_item_id=consumed_item_id,
                definition_id=definition_id,
                other_definition_id=other_definition_id,
                owner_subject_id=owner_subject_id,
                other_owner_subject_id=other_owner_subject_id,
                location_type=location_type,
                location_ref=location_ref,
                other_location_type=other_location_type,
                other_location_ref=other_location_ref,
                is_fungible=is_fungible,
                other_is_fungible=other_is_fungible,
                quantity=quantity,
                other_quantity=other_quantity,
            )
            return recorded

        return self._call(work)

    def store_suspend(
        self,
        *,
        item_id: str,
        actor_role: str,
        action: str,
    ) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            recorded = live_item_suspend.store_item_suspend(
                conn,
                item_id=item_id,
                actor_role=actor_role,
                action=action,
            )
            item_governance.store_suspend(
                conn,
                item_id=item_id,
                actor_role=actor_role,
                action=action,
            )
            return recorded

        return self._call(work)

    def store_quarantine(
        self,
        *,
        item_id: str,
        actor_role: str,
        reason: str,
        authority_ref: str,
    ) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            recorded = live_item_quarantine.store_item_quarantine(
                conn,
                item_id=item_id,
                actor_role=actor_role,
                reason=reason,
                authority_ref=authority_ref,
            )
            item_governance.store_quarantine(
                conn,
                item_id=item_id,
                actor_role=actor_role,
                reason=reason,
                authority_ref=authority_ref,
            )
            return recorded

        return self._call(work)

    def store_clear(
        self,
        *,
        item_id: str,
        from_lifecycle: str,
        to_lifecycle: str,
        imposer_role: str,
        actor_role: str,
        dispute_resolved: bool,
    ) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            recorded = live_item_clear.store_item_clear(
                conn,
                item_id=item_id,
                from_lifecycle=from_lifecycle,
                to_lifecycle=to_lifecycle,
                imposer_role=imposer_role,
                actor_role=actor_role,
                dispute_resolved=dispute_resolved,
            )
            item_governance.store_clear(
                conn,
                item_id=item_id,
                from_lifecycle=from_lifecycle,
                to_lifecycle=to_lifecycle,
                imposer_role=imposer_role,
                actor_role=actor_role,
                dispute_resolved=dispute_resolved,
            )
            return recorded

        return self._call(work)

    def store_destroy(
        self,
        *,
        item_id: str,
        actor_role: str,
        reason: str,
        lifecycle: str,
    ) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            recorded = live_item_destroy.store_item_destroy(
                conn,
                item_id=item_id,
                actor_role=actor_role,
                reason=reason,
                lifecycle=lifecycle,
            )
            item_governance.store_destroy(
                conn,
                item_id=item_id,
                actor_role=actor_role,
                reason=reason,
                lifecycle=lifecycle,
            )
            return recorded

        return self._call(work)

    def append_item_event(
        self,
        *,
        event_id: str,
        event_type: str,
        actor_subject_id: str,
        occurred_at: str,
        prior_state_ref: str,
        item_id: str = "",
        definition_id: str = "",
        rewrites_history: bool = False,
    ) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            return item_event.append_item_event(
                conn,
                event_id=event_id,
                event_type=event_type,
                actor_subject_id=actor_subject_id,
                occurred_at=occurred_at,
                prior_state_ref=prior_state_ref,
                item_id=item_id,
                definition_id=definition_id,
                rewrites_history=rewrites_history,
            )

        return self._call(work)

    def store_node_spawn(
        self,
        *,
        item_id: str,
        owner_subject_id: str,
        actor_subject_id: str,
        to_location_type: str,
        location_ref: str,
        actor_is_owner: bool,
        has_permission: bool,
        lifecycle: str,
    ) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            recorded = live_node_spawn.store_node_spawn(
                conn,
                item_id=item_id,
                owner_subject_id=owner_subject_id,
                actor_subject_id=actor_subject_id,
                to_location_type=to_location_type,
                location_ref=location_ref,
                actor_is_owner=actor_is_owner,
                has_permission=has_permission,
                lifecycle=lifecycle,
            )
            item_location.store_node_spawn(
                conn,
                item_id=item_id,
                owner_subject_id=owner_subject_id,
                actor_subject_id=actor_subject_id,
                to_location_type=to_location_type,
                location_ref=location_ref,
                actor_is_owner=actor_is_owner,
                has_permission=has_permission,
                lifecycle=lifecycle,
            )
            return recorded

        return self._call(work)

    def store_node_return(
        self,
        *,
        item_id: str,
        owner_subject_id: str,
        mode: str,
        actor_role: str,
        location_ref: str,
        owner_filter: str = "",
    ) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            recorded = live_node_return.store_node_return(
                conn,
                item_id=item_id,
                owner_subject_id=owner_subject_id,
                mode=mode,
                actor_role=actor_role,
                location_ref=location_ref,
                owner_filter=owner_filter,
            )
            item_location.store_node_return(
                conn,
                item_id=item_id,
                owner_subject_id=owner_subject_id,
                mode=mode,
                actor_role=actor_role,
                location_ref=location_ref,
                owner_filter=owner_filter,
            )
            return recorded

        return self._call(work)

    def store_wrap(
        self,
        *,
        wrap_id: str,
        item_id: str,
        owner_subject_id: str,
        bridge_subject_id: str,
        from_phase: str,
        to_phase: str,
        custody_subject_id: str,
        lifecycle: str,
        ordinary_transfer_blocked: bool,
        external_active: bool,
        item_deleted: bool = False,
        writes_balance: bool = False,
        holds_sol: bool = False,
    ) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            return item_wrap.store_wrap(
                conn,
                wrap_id=wrap_id,
                item_id=item_id,
                owner_subject_id=owner_subject_id,
                bridge_subject_id=bridge_subject_id,
                from_phase=from_phase,
                to_phase=to_phase,
                custody_subject_id=custody_subject_id,
                lifecycle=lifecycle,
                ordinary_transfer_blocked=ordinary_transfer_blocked,
                external_active=external_active,
                item_deleted=item_deleted,
                writes_balance=writes_balance,
                holds_sol=holds_sol,
            )

        return self._call(work)

    def store_unwrap(
        self,
        *,
        unwrap_id: str,
        item_id: str,
        owner_subject_id: str,
        bridge_subject_id: str,
        from_status: str,
        to_status: str,
        custody_subject_id: str,
        lifecycle: str,
        ordinary_transfer_blocked: bool,
        external_active: bool,
        native_active: bool,
        item_deleted: bool = False,
        writes_balance: bool = False,
        holds_sol: bool = False,
    ) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            return item_wrap.store_unwrap(
                conn,
                unwrap_id=unwrap_id,
                item_id=item_id,
                owner_subject_id=owner_subject_id,
                bridge_subject_id=bridge_subject_id,
                from_status=from_status,
                to_status=to_status,
                custody_subject_id=custody_subject_id,
                lifecycle=lifecycle,
                ordinary_transfer_blocked=ordinary_transfer_blocked,
                external_active=external_active,
                native_active=native_active,
                item_deleted=item_deleted,
                writes_balance=writes_balance,
                holds_sol=holds_sol,
            )

        return self._call(work)

    def store_wrapped_action(
        self,
        *,
        wrap_id: str,
        item_id: str,
        owner_subject_id: str,
        bridge_subject_id: str,
        lifecycle: str,
        action: str,
        external_active: bool,
        native_active: bool,
        owner_changed: bool,
        item_deleted: bool,
        holds_sol: bool,
        writes_balance: bool,
    ) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            return live_wrapped_action.store_wrapped_action(
                conn,
                wrap_id=wrap_id,
                item_id=item_id,
                owner_subject_id=owner_subject_id,
                bridge_subject_id=bridge_subject_id,
                lifecycle=lifecycle,
                action=action,
                external_active=external_active,
                native_active=native_active,
                owner_changed=owner_changed,
                item_deleted=item_deleted,
                holds_sol=holds_sol,
                writes_balance=writes_balance,
            )

        return self._call(work)

    def store_parcel_face(
        self,
        *,
        source: list,
        destination: list,
        parcels: list,
        destination_private: bool,
        destination_admitted: bool,
        sealed_walls: list,
        holds_sol: bool = False,
        writes_balance: bool = False,
        routes_sol: bool = False,
    ) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            return live_parcel_face.store_parcel_face(
                conn,
                source=source,
                destination=destination,
                parcels=parcels,
                destination_private=destination_private,
                destination_admitted=destination_admitted,
                sealed_walls=sealed_walls,
                holds_sol=holds_sol,
                writes_balance=writes_balance,
                routes_sol=routes_sol,
            )

        return self._call(work)

    def store_room_interior(
        self,
        *,
        room_id: str,
        cells: list,
        parcels: list,
        holds_sol: bool = False,
        writes_balance: bool = False,
        routes_sol: bool = False,
    ) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            return live_room_interior.store_room_interior(
                conn,
                room_id=room_id,
                cells=cells,
                parcels=parcels,
                holds_sol=holds_sol,
                writes_balance=writes_balance,
                routes_sol=routes_sol,
            )

        return self._call(work)

    def store_stream_fidelity(
        self,
        *,
        family: str,
        name: str,
        fidelity: str | None = None,
        requested: str | None = None,
        ghost: bool = False,
        predicted: bool = False,
        wake_interval: object = None,
        holds_sol: bool = False,
        writes_balance: bool = False,
        routes_sol: bool = False,
    ) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            return live_stream_fidelity.store_stream_fidelity(
                conn,
                family=family,
                name=name,
                fidelity=fidelity,
                requested=requested,
                ghost=ghost,
                predicted=predicted,
                wake_interval=wake_interval,
                holds_sol=holds_sol,
                writes_balance=writes_balance,
                routes_sol=routes_sol,
            )

        return self._call(work)

    def store_sound_reach(
        self,
        *,
        source: str,
        mode: str,
        speaker_parcel: str,
        listener_parcel: str,
        speaker_position: list,
        listener_position: list,
        speaker_emits_public: bool = True,
        listener_receives_outside: bool = True,
    ) -> dict[str, object]:
        def work(conn: sqlite3.Connection) -> dict[str, object]:
            return live_sound_reach.store_sound_reach(
                conn,
                source=source,
                mode=mode,
                speaker_parcel=speaker_parcel,
                listener_parcel=listener_parcel,
                speaker_position=speaker_position,
                listener_position=listener_position,
                speaker_emits_public=speaker_emits_public,
                listener_receives_outside=listener_receives_outside,
            )

        return self._call(work)
