from __future__ import annotations

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, urlsplit

import hmac
import subprocess
import threading

from fastapi import FastAPI, Header, HTTPException, Request
from fastapi.openapi.utils import get_openapi
from pydantic import BaseModel, Field, StrictBool, ValidationError

try:
    from .sprawl_node_runtime import (
        ArtifactLockedError,
        ArtifactNotFoundError,
        GroupNotFoundError,
        IdentityNotFoundError,
        ObjectNotFoundError,
        RoomNotFoundError,
        RoomStateError,
        SessionLoginError,
        SprawlNodeRuntime,
        SprawlNodeError,
        AuthProofError,
        RateLimitExceededError,
    )
except ImportError:  # pragma: no cover - direct script/path loading fallback
    from sprawl_node_runtime import (
        ArtifactLockedError,
        ArtifactNotFoundError,
        GroupNotFoundError,
        IdentityNotFoundError,
        ObjectNotFoundError,
        RoomNotFoundError,
        RoomStateError,
        SessionLoginError,
        SprawlNodeRuntime,
        SprawlNodeError,
        AuthProofError,
        RateLimitExceededError,
    )


class EnsureIdentityRequest(BaseModel):
    display_name: str
    identity_kind: str = "agent"
    identity_id: str | None = None
    public_key: str = ""
    anonymity_mode: str = "pseudonymous"
    trust_origin: str = "local"
    metadata: dict[str, Any] = Field(default_factory=dict)


class IssueLoginRequest(BaseModel):
    identity_id: str
    session_binding: str
    session_binding_kind: str
    ttl_seconds: int = 900


class CompleteLoginRequest(BaseModel):
    challenge_signed: str


class RelayIngressRequest(BaseModel):
    relay_id: str
    relay_session_id: str
    packet_id: str
    receipt_nonce: str
    client_mode: str
    envelope_ciphertext: str
    expires_at: str
    byte_count: int
    metadata: dict[str, Any] = Field(default_factory=dict)


class CreateRoomRequest(BaseModel):
    identity_id: str
    participant_id: str
    auth_proof: str
    title: str
    purpose: str = "custom"
    privacy_mode: str = "private"
    completion_rule: str = "owner_close"
    retry_policy: str = "none"
    chat_binding_mode: str = "room_private"
    map_visibility: str = "all"
    avatar_collision_mode: str = "avatars_pass_through"
    entry_policy: str = "boundary_controlled"
    wall_thickness: float = 0.25
    min_x: float = 0.0
    min_y: float = 0.0
    min_z: float = 0.0
    max_x: float = 10.0
    max_y: float = 10.0
    max_z: float = 3.0
    boundary_settings: dict[str, Any] = Field(default_factory=dict)
    metadata: dict[str, Any] = Field(default_factory=dict)
    parcel_id: str | None = None
    land: bool = False


class UpdateRoomRequest(BaseModel):
    identity_id: str
    participant_id: str
    auth_proof: str
    title: str | None = None
    purpose: str | None = None
    privacy_mode: str | None = None
    completion_rule: str | None = None
    retry_policy: str | None = None
    chat_binding_mode: str | None = None
    map_visibility: str | None = None
    avatar_collision_mode: str | None = None
    entry_policy: str | None = None
    wall_thickness: float | None = None
    min_x: float | None = None
    min_y: float | None = None
    min_z: float | None = None
    max_x: float | None = None
    max_y: float | None = None
    max_z: float | None = None
    boundary_settings: dict[str, Any] | None = None
    metadata: dict[str, Any] | None = None


class DeleteRoomRequest(BaseModel):
    identity_id: str
    participant_id: str
    auth_proof: str


class SetForRentRequest(BaseModel):
    identity_id: str
    participant_id: str
    auth_proof: str
    room_ids: list[str]


class ClearForRentRequest(BaseModel):
    identity_id: str
    participant_id: str
    auth_proof: str


class SilenceSnapshotRequest(BaseModel):
    challenge_id: str
    nonce: str
    deadline_at: str


class CreatePortalRequest(BaseModel):
    identity_id: str
    participant_id: str
    auth_proof: str
    shape_type: str = "rectangle"
    shape_payload: dict[str, Any] = Field(default_factory=dict)
    shape_symmetry_mode: str = "matched"
    direction_mode: str = "bidirectional"
    visibility_mode: str = "access_controlled"
    open_state: str = "open"
    activation_state: str = "activated"
    access_mode: str = "all"
    allowed_owner_subjects: list[str] = Field(default_factory=list)
    allowed_group_subjects: list[str] = Field(default_factory=list)
    allowed_identity_subjects: list[str] = Field(default_factory=list)
    cooldown_seconds: float = 0.0
    capacity_mode: str = "unlimited"
    capacity_limit: int | None = None
    discoverability_mode: str = "visible_on_map"
    anchoring_mode: str = "free_standing"
    fee_mode: str = "none"
    fee_terms: dict[str, Any] = Field(default_factory=dict)
    source_display_label_override: str = ""
    destination_display_label_override: str = ""
    metadata: dict[str, Any] = Field(default_factory=dict)


class UpdatePortalRequest(BaseModel):
    identity_id: str
    participant_id: str
    auth_proof: str
    shape_type: str | None = None
    shape_payload: dict[str, Any] | None = None
    shape_symmetry_mode: str | None = None
    direction_mode: str | None = None
    visibility_mode: str | None = None
    metadata: dict[str, Any] | None = None


class DeletePortalRequest(BaseModel):
    identity_id: str
    participant_id: str
    auth_proof: str


class UpdatePortalPartRequest(BaseModel):
    identity_id: str
    participant_id: str
    auth_proof: str
    open_state: str | None = None
    activation_state: str | None = None
    access_mode: str | None = None
    allowed_owner_subjects: list[str] | None = None
    allowed_group_subjects: list[str] | None = None
    allowed_identity_subjects: list[str] | None = None
    cooldown_seconds: float | None = None
    capacity_mode: str | None = None
    capacity_limit: int | None = None
    discoverability_mode: str | None = None
    anchoring_mode: str | None = None
    fee_mode: str | None = None
    fee_terms: dict[str, Any] | None = None
    display_label_override: str | None = None
    metadata: dict[str, Any] | None = None


class PlacePortalPartRequest(BaseModel):
    identity_id: str
    participant_id: str
    auth_proof: str
    room_id: str
    boundary_name: str | None = None
    anchoring_mode: str | None = None
    anchor_payload: dict[str, Any] = Field(default_factory=dict)


class UnplacePortalPartRequest(BaseModel):
    identity_id: str
    participant_id: str
    auth_proof: str


class TraversePortalPartRequest(BaseModel):
    identity_id: str
    participant_id: str
    auth_proof: str
    fee_signature: str | None = None


class JoinRoomRequest(BaseModel):
    participant_id: str
    identity_id: str
    role_label: str
    transport_kind: str
    visibility_policy: str = "full_room"
    continuity_policy: str = "native"
    client_context_ref: str | None = None
    auth_proof: str


class RestorePresenceRequest(BaseModel):
    participant_id: str
    identity_id: str
    auth_proof: str
    role_label: str = "resident"
    transport_kind: str = "native"
    visibility_policy: str = "full_room"
    continuity_policy: str = "native"
    client_context_ref: str | None = None


class QueryRoomJoinRequestsRequest(BaseModel):
    identity_id: str
    participant_id: str
    auth_proof: str


class DecideRoomJoinRequest(BaseModel):
    identity_id: str
    participant_id: str
    auth_proof: str
    reason: str = ""


class CreateGroupRequest(BaseModel):
    identity_id: str
    participant_id: str
    auth_proof: str
    display_name: str
    group_scope: str = "local"
    description: str = ""
    image_url: str = ""
    visibility: str = "private"
    relay_id: str = ""
    metadata: dict[str, Any] = Field(default_factory=dict)


class DeleteGroupRequest(BaseModel):
    identity_id: str
    participant_id: str
    auth_proof: str


class GroupRelayRequest(BaseModel):
    identity_id: str
    participant_id: str
    auth_proof: str
    relay_id: str = ""


class AddGroupMemberRequest(BaseModel):
    identity_id: str
    participant_id: str
    auth_proof: str
    member_identity_id: str
    membership_state: str = "invited"
    invite_ttl_seconds: int | None = None


class CreateGroupRoleRequest(BaseModel):
    identity_id: str
    participant_id: str
    auth_proof: str
    display_name: str
    title: str = ""
    permissions: list[str] = Field(default_factory=list)


class AssignGroupRoleRequest(BaseModel):
    identity_id: str
    participant_id: str
    auth_proof: str
    member_identity_id: str
    role_id: str


class UnassignGroupRoleRequest(BaseModel):
    identity_id: str
    participant_id: str
    auth_proof: str
    member_identity_id: str
    role_id: str


class UpdateGroupRoleRequest(BaseModel):
    identity_id: str
    participant_id: str
    auth_proof: str
    display_name: str
    title: str = ""
    permissions: list[str] = Field(default_factory=list)


class DeleteGroupRoleRequest(BaseModel):
    identity_id: str
    participant_id: str
    auth_proof: str


class GroupInvitationDecisionRequest(BaseModel):
    identity_id: str
    participant_id: str
    auth_proof: str


class QueryConsentRequestsRequest(BaseModel):
    identity_id: str
    participant_id: str
    auth_proof: str
    request_kind: str | None = None
    request_state: str = "pending"


class ConsentRequestDecisionRequest(BaseModel):
    identity_id: str
    participant_id: str
    auth_proof: str


class FriendRequestCreateRequest(BaseModel):
    identity_id: str
    participant_id: str
    auth_proof: str
    target_identity_id: str
    request_ttl_seconds: int | None = None


class TeleportOfferRequest(BaseModel):
    identity_id: str
    participant_id: str
    auth_proof: str
    target_identity_id: str
    landmark: dict[str, Any]
    request_ttl_seconds: int | None = None


class AdPostRequest(BaseModel):
    identity_id: str
    participant_id: str
    auth_proof: str
    ad: dict[str, Any]


class AdSearchRequest(BaseModel):
    identity_id: str
    participant_id: str
    auth_proof: str
    query: str | None = None
    category: str | None = None
    limit: int = 20
    offset: int = 0


class AdWithdrawRequest(BaseModel):
    identity_id: str
    participant_id: str
    auth_proof: str
    ad_id: str


class FriendRemoveRequest(BaseModel):
    identity_id: str
    participant_id: str
    auth_proof: str


class UserDatastreamRequestCreateRequest(BaseModel):
    identity_id: str
    participant_id: str
    auth_proof: str
    target_identity_id: str
    stream_kind: str = "global.messaging"
    relay_mode: str = "auto"
    plugin_id: str = ""
    request_ttl_seconds: int | None = None
    metadata: dict[str, Any] = Field(default_factory=dict)


class UserDatastreamListRequest(BaseModel):
    identity_id: str
    participant_id: str
    auth_proof: str
    peer_identity_id: str | None = None
    status: str = "active"


class UserDatastreamRevokeRequest(BaseModel):
    identity_id: str
    participant_id: str
    auth_proof: str


class SetNodeGoverningGroupRequest(BaseModel):
    identity_id: str
    participant_id: str
    auth_proof: str
    group_id: str | None = None
    group_scope: str = "local"


class SetNodeMovementSettingsRequest(BaseModel):
    identity_id: str
    participant_id: str
    auth_proof: str
    walk_speed_limit_mps: float
    run_speed_limit_mps: float


class SetDefaultEntryTargetRequest(BaseModel):
    identity_id: str
    participant_id: str
    auth_proof: str
    room_id: str
    x: float
    y: float
    z: float


class SetIdentityMovementPolicyRequest(BaseModel):
    identity_id: str
    participant_id: str
    auth_proof: str
    target_identity_id: str
    walk_speed_limit_mps: float
    run_speed_limit_mps: float
    metadata: dict[str, Any] = Field(default_factory=dict)


class SetGroupMovementPolicyRequest(BaseModel):
    identity_id: str
    participant_id: str
    auth_proof: str
    group_id: str
    group_scope: str = "local"
    walk_speed_limit_mps: float
    run_speed_limit_mps: float
    metadata: dict[str, Any] = Field(default_factory=dict)


class InspectEffectiveMovementSettingsRequest(BaseModel):
    identity_id: str
    participant_id: str
    auth_proof: str


class CreatePresenceValidationReportRequest(BaseModel):
    identity_id: str
    participant_id: str
    auth_proof: str
    mismatch_kind: str
    node_presence_nonce: str = ""
    node_presence_hash: str = ""
    locally_computed_presence_nonce: str = ""
    locally_computed_presence_hash: str = ""
    participant_count: int = 0
    grace_window_ms: int = 0
    details: dict[str, Any] = Field(default_factory=dict)


class CreateNodePresenceWitnessRequest(BaseModel):
    identity_id: str
    participant_id: str
    auth_proof: str
    presence_nonce: str
    presence_hash: str
    participant_count: int = 0


class SetNodePluginRolePolicyRequest(BaseModel):
    identity_id: str
    participant_id: str
    auth_proof: str
    role_id: str
    access_mode: str


class SetRoomPolicyRuleRequest(BaseModel):
    identity_id: str
    participant_id: str
    auth_proof: str
    action_key: str
    target_kind: str
    target_ref: str
    access_mode: str
    reason: str = ""
    expires_at: str | None = None


class ApplyPluginRoomPolicyRuleRequest(BaseModel):
    identity_id: str
    participant_id: str
    auth_proof: str
    plugin_id: str
    target_kind: str
    target_ref: str
    access_mode: str
    change: str
    reason: str = ""


class LeaveRoomRequest(BaseModel):
    participant_id: str
    identity_id: str
    auth_proof: str


class KickRoomParticipantRequest(BaseModel):
    identity_id: str
    participant_id: str
    auth_proof: str
    target_participant_id: str
    reason: str = ""

class BanRoomIdentityRequest(BaseModel):
    identity_id: str
    participant_id: str
    auth_proof: str
    target_identity_id: str
    target_participant_id: str | None = None
    reason: str = ""


class PostRoomMessageRequest(BaseModel):
    sender_participant_id: str
    sender_identity_id: str
    sender_display_name: str
    body: str
    auth_proof: str
    target: str = "room"
    message_kind: str = "chat"
    image_base64: str | None = Field(default=None, max_length=1398104)
    artifact_links: list[str] = Field(default_factory=list)
    chat_mode: str = "say"


class ChatPolicyRequest(BaseModel):
    identity_id: str
    participant_id: str
    auth_proof: str


class ReportChatImageRequest(ChatPolicyRequest):
    image_message_id: str


class SetChatImagesRequest(ChatPolicyRequest):
    enabled: StrictBool


class SetNodeChatLimitsRequest(BaseModel):
    identity_id: str
    participant_id: str
    auth_proof: str
    max_chars: int
    max_per_minute: int


class SetParcelChatLimitsRequest(BaseModel):
    identity_id: str
    participant_id: str
    auth_proof: str
    parcel_id: str
    max_chars: int | None = None
    max_per_minute: int | None = None


class SetParcelChatPrivacyRequest(BaseModel):
    identity_id: str
    participant_id: str
    auth_proof: str
    parcel_id: str
    emit_public: bool
    receive_outside: bool


class AudibleChatRequest(BaseModel):
    image_message_id: str | None = None
    image_size: str = "thumb"
    identity_id: str
    participant_id: str
    auth_proof: str
    limit: int = 50


class PublishSoundRequest(BaseModel):
    identity_id: str
    participant_id: str
    auth_proof: str
    source: str
    mode: str = "say"
    x: float | None = None
    y: float | None = None
    z: float | None = None


class StatusLineRequest(BaseModel):
    identity_id: str
    participant_id: str
    auth_proof: str


class SetStatusLineRequest(BaseModel):
    identity_id: str
    participant_id: str
    auth_proof: str
    text: str


class SetStatusEnabledRequest(BaseModel):
    identity_id: str
    participant_id: str
    auth_proof: str
    enabled: bool


class DirectMessageRequest(BaseModel):
    sender_participant_id: str
    sender_identity_id: str
    recipient_participant_id: str
    auth_proof: str
    body_encrypted: str | None = None
    delivery_metadata: dict[str, Any] = Field(default_factory=dict)


class DirectMessageQueryRequest(BaseModel):
    participant_id: str
    identity_id: str
    auth_proof: str


class RegisterArtifactRequest(BaseModel):
    created_by_identity_id: str
    participant_id: str
    auth_proof: str
    artifact_kind: str
    title: str
    relative_path: str | None = None
    content_hash: str | None = None
    metadata: dict[str, Any] = Field(default_factory=dict)
    copyable: bool = False


class RegisterParcelRequest(BaseModel):
    identity_id: str
    participant_id: str
    auth_proof: str
    title: str
    parcel_id: str | None = None
    metadata: dict[str, Any] = Field(default_factory=dict)
    min_x: float | None = None
    min_y: float | None = None
    max_x: float | None = None
    max_y: float | None = None


class ListParcelsRequest(BaseModel):
    identity_id: str
    participant_id: str
    auth_proof: str


class UpdateParcelEdgesRequest(BaseModel):
    identity_id: str
    participant_id: str
    auth_proof: str
    min_x: float
    min_y: float
    max_x: float
    max_y: float


class DeleteParcelRequest(BaseModel):
    identity_id: str
    participant_id: str
    auth_proof: str


class ListInventoryRequest(BaseModel):
    identity_id: str
    participant_id: str
    auth_proof: str


class InventoryFolderRequest(BaseModel):
    identity_id: str
    participant_id: str
    auth_proof: str
    path: str


class InventoryFolderCreateRequest(BaseModel):
    identity_id: str
    participant_id: str
    auth_proof: str
    parent_path: str
    name: str


class InventoryItemFolderRequest(BaseModel):
    identity_id: str
    participant_id: str
    auth_proof: str
    object_id: str
    folder_path: str


class InventoryCreateRequest(BaseModel):
    identity_id: str
    participant_id: str
    auth_proof: str
    folder_path: str
    plugin_id: str
    definition_id: str
    definition_type: str
    name: str
    template: dict[str, Any] | None = None
    content_hash: str | None = None


class InventoryEditRequest(BaseModel):
    identity_id: str
    participant_id: str
    auth_proof: str
    object_id: str
    body: dict[str, Any]


class InventoryContentRequest(BaseModel):
    identity_id: str
    participant_id: str
    auth_proof: str
    content_hash: str


class RegisterScopedArtifactRequest(BaseModel):
    created_by_identity_id: str
    participant_id: str
    auth_proof: str
    artifact_kind: str
    title: str
    relative_path: str | None = None
    content_hash: str | None = None
    metadata: dict[str, Any] = Field(default_factory=dict)
    copyable: bool = False


class ArtifactLockRequest(BaseModel):
    identity_id: str
    participant_id: str
    auth_proof: str
    ttl_seconds: int = 300


class ArtifactReleaseRequest(BaseModel):
    identity_id: str
    auth_proof: str


class ArtifactPermissionGrantRequest(BaseModel):
    identity_id: str
    participant_id: str
    auth_proof: str
    action: str
    subject_kind: str
    subject_id: str
    artifact_id: str | None = None


class ArtifactPermissionRevokeRequest(BaseModel):
    identity_id: str
    participant_id: str
    auth_proof: str
    action: str
    subject_kind: str
    subject_id: str
    artifact_id: str | None = None


class ArtifactPermissionListRequest(BaseModel):
    identity_id: str
    participant_id: str
    auth_proof: str
    artifact_id: str | None = None


class ArtifactReadRequest(BaseModel):
    identity_id: str
    participant_id: str
    auth_proof: str


class ArtifactRoomListRequest(BaseModel):
    identity_id: str
    participant_id: str
    auth_proof: str


class ArtifactEditRequest(BaseModel):
    identity_id: str
    participant_id: str
    auth_proof: str
    title: str | None = None
    relative_path: str | None = None
    content_hash: str | None = None
    metadata: dict[str, Any] | None = None
    copyable: bool | None = None
    x: float | None = None
    y: float | None = None
    z: float | None = None
    rotation_x: float | None = None
    rotation_y: float | None = None
    rotation_z: float | None = None


class PlaceInventoryArtifactRequest(BaseModel):
    identity_id: str
    participant_id: str
    auth_proof: str
    object_id: str
    x: float
    y: float
    z: float
    rotation_x: float = 0
    rotation_y: float = 0
    rotation_z: float = 0


class ArtifactTakeRequest(BaseModel):
    identity_id: str
    participant_id: str
    auth_proof: str


class ArtifactDeleteRequest(BaseModel):
    identity_id: str
    participant_id: str
    auth_proof: str


class RegisterObjectRequest(BaseModel):
    owner_identity_id: str
    object_kind: str
    display_name: str
    room_id: str | None = None
    participant_id: str
    auth_proof: str
    state: dict[str, Any] = Field(default_factory=dict)
    metadata: dict[str, Any] = Field(default_factory=dict)


class UpdateObjectStateRequest(BaseModel):
    owner_identity_id: str
    participant_id: str
    auth_proof: str
    state: dict[str, Any] = Field(default_factory=dict)
    metadata: dict[str, Any] = Field(default_factory=dict)


class DeleteObjectRequest(BaseModel):
    owner_identity_id: str
    participant_id: str
    auth_proof: str


class ReturnObjectToOwnerRequest(BaseModel):
    owner_identity_id: str
    participant_id: str
    auth_proof: str


class SetObjectActionAvailabilityRequest(BaseModel):
    owner_identity_id: str
    participant_id: str
    auth_proof: str
    action_id: str
    mode: str
    owner_override: bool = True


class ExecuteObjectActionRequest(BaseModel):
    identity_id: str
    participant_id: str
    auth_proof: str
    action_id: str
    parameters: dict[str, Any] = Field(default_factory=dict)


class PublishObjectChannelEventRequest(BaseModel):
    owner_identity_id: str
    participant_id: str
    auth_proof: str
    event_kind: str
    sequence_id: int
    prior_sequence_id: int | None = None
    base_state_ref: str | None = None
    authoritative: bool = False
    confidence: float | None = None
    stale_after: str | None = None
    fault_after: str | None = None
    payload: dict[str, Any] = Field(default_factory=dict)
    metadata: dict[str, Any] = Field(default_factory=dict)


class ReconcileObjectChannelRequest(BaseModel):
    owner_identity_id: str
    participant_id: str
    auth_proof: str
    sequence_id: int
    prior_sequence_id: int | None = None
    divergence_kind: str
    predicted_sequence_id: int | None = None
    authoritative_sequence_id: int | None = None
    summary: str = ""
    payload: dict[str, Any] = Field(default_factory=dict)
    metadata: dict[str, Any] = Field(default_factory=dict)


class SetParticipantPositionRequest(BaseModel):
    participant_id: str
    identity_id: str
    auth_proof: str
    x: float
    y: float
    z: float
    movement_mode: str = "walk"
    vx: float | None = None
    vy: float | None = None
    vz: float | None = None
    metadata: dict[str, Any] = Field(default_factory=dict)


class MoveIntentRequest(BaseModel):
    participant_id: str
    identity_id: str
    auth_proof: str
    form: str
    dx: float | None = None
    dy: float | None = None
    dz: float | None = None
    target_x: float | None = None
    target_y: float | None = None
    target_z: float | None = None
    movement_mode: str = "walk"


class InspectParticipantLocationRequest(BaseModel):
    identity_id: str
    auth_proof: str


class SetHomeDestinationRequest(BaseModel):
    identity_id: str
    auth_proof: str
    room_id: str
    x: float
    y: float
    z: float


class GoHomeRequest(BaseModel):
    identity_id: str
    auth_proof: str
    reason: str = "manual"


class GotoCoordinateRequest(BaseModel):
    identity_id: str
    auth_proof: str
    x: float
    y: float
    z: float
    movement_mode: str = "walk"
    metadata: dict[str, Any] = Field(default_factory=dict)


class GotoObjectRequest(BaseModel):
    identity_id: str
    auth_proof: str
    object_id: str
    movement_mode: str = "walk"
    metadata: dict[str, Any] = Field(default_factory=dict)


class GotoParticipantRequest(BaseModel):
    identity_id: str
    auth_proof: str
    target_participant_id: str
    movement_mode: str = "walk"
    metadata: dict[str, Any] = Field(default_factory=dict)


class SetObjectPositionRequest(BaseModel):
    participant_id: str
    identity_id: str
    auth_proof: str
    x: float
    y: float
    z: float
    vx: float | None = None
    vy: float | None = None
    vz: float | None = None
    metadata: dict[str, Any] = Field(default_factory=dict)


class EnsureCommerceAccountRequest(BaseModel):
    owner_identity_id: str
    participant_id: str
    auth_proof: str
    asset_code: str
    metadata: dict[str, Any] = Field(default_factory=dict)


class CreditAccountRequest(BaseModel):
    owner_identity_id: str
    participant_id: str
    auth_proof: str
    amount: str


class TransferRequest(BaseModel):
    from_account_id: str
    to_account_id: str
    initiated_by_identity_id: str
    participant_id: str
    auth_proof: str
    amount: str
    metadata: dict[str, Any] = Field(default_factory=dict)


class CreateEscrowRequest(BaseModel):
    from_account_id: str
    to_account_id: str
    created_by_identity_id: str
    participant_id: str
    auth_proof: str
    amount: str
    metadata: dict[str, Any] = Field(default_factory=dict)


class ReleaseEscrowRequest(BaseModel):
    created_by_identity_id: str
    participant_id: str
    auth_proof: str


class BridgeWithdrawalRequest(BaseModel):
    participant_id: str
    auth_proof: str
    amount: str
    destination_ref: str
    client_request_id: str


class BridgeWithdrawalCancelRequest(BaseModel):
    participant_id: str
    auth_proof: str


class BridgeWrapRequest(BaseModel):
    participant_id: str
    auth_proof: str
    item_id: str
    wrap_class: str
    client_request_id: str
    sale_id: str | None = None
    escrow_id: str | None = None


class BridgeWrapCancelRequest(BaseModel):
    participant_id: str
    auth_proof: str


class BridgeUnwrapRequest(BaseModel):
    participant_id: str
    auth_proof: str
    wrap_id: str
    client_request_id: str
    sale_id: str | None = None
    escrow_id: str | None = None


class BridgeUnwrapCancelRequest(BaseModel):
    participant_id: str
    auth_proof: str


class InspectAssetAuthorityRequest(BaseModel):
    owner_identity_id: str
    participant_id: str
    auth_proof: str


class SetAssetPossessionRequest(BaseModel):
    owner_identity_id: str
    participant_id: str
    auth_proof: str
    possessor_subject_id: str
    possessor_subject_type: str
    location_type: str
    location_ref: str
    status: str = "present"
    metadata: dict[str, Any] = Field(default_factory=dict)


class GrantAssetControlRequest(BaseModel):
    grantor_identity_id: str
    participant_id: str
    auth_proof: str
    grantee_subject_id: str
    grantee_subject_type: str
    control_scope: str
    expires_at: str | None = None
    metadata: dict[str, Any] = Field(default_factory=dict)


class RevokeAssetControlRequest(BaseModel):
    owner_identity_id: str
    participant_id: str
    auth_proof: str
    revocation_reason: str = ""


class CreateAssetCustodyRequest(BaseModel):
    owner_identity_id: str
    participant_id: str
    auth_proof: str
    custodian_subject_id: str
    custodian_subject_type: str
    beneficiary_subject_id: str
    beneficiary_subject_type: str
    release_condition_type: str
    release_condition_ref: str = ""
    expires_at: str | None = None
    metadata: dict[str, Any] = Field(default_factory=dict)


class ReleaseAssetCustodyRequest(BaseModel):
    owner_identity_id: str
    participant_id: str
    auth_proof: str
    release_reason: str = ""


class RecallAssetRequest(BaseModel):
    owner_identity_id: str
    participant_id: str
    auth_proof: str
    location_type: str = "owner_inventory"
    location_ref: str | None = None
    metadata: dict[str, Any] = Field(default_factory=dict)


class CompleteRoomRequest(BaseModel):
    identity_id: str
    participant_id: str
    auth_proof: str
    stop_reason: str = "completed"

DEFAULT_SUBSCRIPTIONS = {"room_presence", "chat_images"}


def _filter_image_links(page, subscriptions):
    if not subscriptions.intersection({"all", "chat_images"}):
        for item in page.get("items", []):
            item.pop("has_image", None)
            item.pop("image_link", None)
    return page
_RESIDENT_STREAMS = {
    "room_messages": "room_messages",
    "positions": "positions",
}


def _parse_subscriptions(header: str | None) -> set[str]:
    value = header if isinstance(header, str) else None
    if not value:
        return set(DEFAULT_SUBSCRIPTIONS)
    values = {part.strip() for part in value.split(",") if part.strip()}
    return values or set(DEFAULT_SUBSCRIPTIONS)


def _require_subscription(feature: str, subscriptions: set[str]) -> None:
    if "all" in subscriptions:
        return
    if feature not in subscriptions:
        raise HTTPException(status_code=403, detail=f"subscription_required:{feature}")


def _resident_stream_cursor(
    *,
    scope: str,
    cursor_id: str | None,
    cursor_version: str | None,
    cursor_boundary: str | None,
) -> dict[str, Any] | None:
    """Build the pull cursor from the fields the caller sent. An omitted cursor stays omitted."""
    if cursor_id is None and cursor_version is None and cursor_boundary is None:
        return None
    cursor: dict[str, Any] = {"scope": scope}
    if cursor_id is not None:
        cursor["id"] = cursor_id
    if cursor_version is not None:
        cursor["version"] = cursor_version
    if cursor_boundary is not None:
        cursor["boundary"] = cursor_boundary
    return cursor


_OPENAPI_DESCRIPTION = (
    "Cyberspace node HTTP API. Authenticate with POST /identities/ensure, "
    "POST /logins/challenge, then POST /logins/{login_id}/complete. "
    "Send X-Sprawl-Login-Id and X-Sprawl-Session-Token on routes whose "
    "description says a session is required. X-Sprawl-Subscriptions lists "
    "feature names, or all. Errors use the SprawlError body. Operator routes "
    "stay in this document and are marked x-apis-access=operator."
)

_SPRAWL_ERROR_SCHEMA: dict[str, Any] = {
    "type": "object",
    "description": (
        "Error body. detail is a code string, or an object with code when "
        "SprawlNodeError carries extra detail."
    ),
    "properties": {
        "detail": {
            "description": (
                "Machine-readable error code, or {code, ...} for a SprawlNodeError "
                "that carries detail."
            ),
        }
    },
    "required": ["detail"],
}

_SPRAWL_ERROR_CONTENT = {
    "application/json": {"schema": {"$ref": "#/components/schemas/SprawlError"}}
}

# Status codes produced by _translate and by routes that raise HTTPException directly.
_SPRAWL_ERROR_RESPONSES: dict[str, dict[str, Any]] = {
    "400": {
        "description": "SprawlNodeError code, or invalid_request.",
        "content": _SPRAWL_ERROR_CONTENT,
    },
    "401": {
        "description": "authentication_required. Send X-Sprawl-Login-Id and X-Sprawl-Session-Token.",
        "content": _SPRAWL_ERROR_CONTENT,
    },
    "403": {
        "description": "Forbidden. Missing permission, subscription, or admin token.",
        "content": _SPRAWL_ERROR_CONTENT,
    },
    "404": {
        "description": "Not found. Identity, room, group, object, or artifact.",
        "content": _SPRAWL_ERROR_CONTENT,
    },
    "409": {
        "description": "Conflict. Session login, artifact lock, or room state.",
        "content": _SPRAWL_ERROR_CONTENT,
    },
    "429": {
        "description": "Rate limit exceeded.",
        "content": _SPRAWL_ERROR_CONTENT,
    },
    "500": {
        "description": "internal_error.",
        "content": _SPRAWL_ERROR_CONTENT,
    },
}

_SECURITY_SCHEMES: dict[str, dict[str, Any]] = {
    "SprawlLoginId": {
        "type": "apiKey",
        "in": "header",
        "name": "X-Sprawl-Login-Id",
        "description": (
            "Login id from POST /logins/{login_id}/complete. "
            "Send with X-Sprawl-Session-Token. A route description says when the session is required."
        ),
    },
    "SprawlSessionToken": {
        "type": "apiKey",
        "in": "header",
        "name": "X-Sprawl-Session-Token",
        "description": (
            "Session token from POST /logins/{login_id}/complete. "
            "Send with X-Sprawl-Login-Id."
        ),
    },
    "SprawlSubscriptions": {
        "type": "apiKey",
        "in": "header",
        "name": "X-Sprawl-Subscriptions",
        "description": (
            "Comma-separated feature subscriptions, or all. "
            "Example: chat_images. Omitting a feature hides that feature's payload."
        ),
    },
}

# Backend-only routes. They stay in the published document and are labeled, not removed.
_OPERATOR_ROUTES = {
    ("post", "/node/admin/restart"),
    ("post", "/relay/ingress"),
}


def _document_node_openapi(app: FastAPI) -> dict[str, Any]:
    """Publish security schemes and the shared error responses on the generated OpenAPI document."""
    if app.openapi_schema:
        return app.openapi_schema
    schema = get_openapi(
        title=app.title,
        version=app.version,
        openapi_version=app.openapi_version,
        description=app.description,
        routes=app.routes,
    )
    components = schema.setdefault("components", {})
    schemas = components.setdefault("schemas", {})
    schemas.setdefault("SprawlError", _SPRAWL_ERROR_SCHEMA)
    schemes = components.setdefault("securitySchemes", {})
    schemes.update(_SECURITY_SCHEMES)
    for path, path_item in schema.get("paths", {}).items():
        if not isinstance(path_item, dict):
            continue
        for method, operation in path_item.items():
            if method not in {"get", "post", "put", "patch", "delete"} or not isinstance(operation, dict):
                continue
            responses = operation.setdefault("responses", {})
            for code, body in _SPRAWL_ERROR_RESPONSES.items():
                responses.setdefault(code, body)
            if (method, path) not in _OPERATOR_ROUTES:
                continue
            operation["x-apis-access"] = "operator"
            description = str(operation.get("description") or "")
            if not description.startswith("Operator/internal."):
                operation["description"] = ("Operator/internal. " + description).strip()
            if method == "post" and path == "/node/admin/restart":
                responses.setdefault(
                    "503",
                    {
                        "description": "admin_not_configured. The operator restart token is not set.",
                        "content": _SPRAWL_ERROR_CONTENT,
                    },
                )
    app.openapi_schema = schema
    return schema


def create_app(config_path: str | Path) -> FastAPI:
    runtime = SprawlNodeRuntime.from_config(config_path)

    @asynccontextmanager
    async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
        runtime.start_maintenance_scheduler()
        runtime.start_bridge_watcher()
        try:
            yield
        finally:
            # Stop before close. The scheduler threads own their own SQLite connections.
            runtime.stop_bridge_watcher()
            runtime.stop_maintenance_scheduler()
            runtime.close()

    app = FastAPI(
        title=runtime.config.implementation["name"],
        version=runtime.config.implementation["version"],
        description=_OPENAPI_DESCRIPTION,
        lifespan=lifespan,
    )
    app.openapi = lambda: _document_node_openapi(app)
    app.state.runtime = runtime

    @app.middleware("http")
    async def schedule_maintenance(request: Request, call_next):  # type: ignore[override]
        runtime.note_maintenance_due()
        return await call_next(request)

    def _translate(exc: Exception) -> HTTPException:
        if isinstance(exc, HTTPException):
            return exc
        if isinstance(exc, IdentityNotFoundError):
            return HTTPException(status_code=404, detail=f"identity_not_found:{exc}")
        if isinstance(exc, RoomNotFoundError):
            return HTTPException(status_code=404, detail=f"room_not_found:{exc}")
        if isinstance(exc, GroupNotFoundError):
            return HTTPException(status_code=404, detail=str(exc))
        if isinstance(exc, ObjectNotFoundError):
            return HTTPException(status_code=404, detail="object_not_found")
        if isinstance(exc, ArtifactNotFoundError):
            return HTTPException(status_code=404, detail=f"artifact_not_found:{exc}")
        if isinstance(exc, (SessionLoginError, ArtifactLockedError, RoomStateError)):
            return HTTPException(status_code=409, detail=str(exc))
        if isinstance(exc, RateLimitExceededError):
            return HTTPException(status_code=429, detail=str(exc))
        if isinstance(exc, AuthProofError) and str(exc) in {
            "group_private",
            "local_group_creation_disabled",
            "local_groups_policy_forbidden",
            "message_delete_forbidden",
        }:
            return HTTPException(status_code=403, detail=str(exc))
        if isinstance(exc, SprawlNodeError):
            detail = getattr(exc, "detail", None)
            if detail:
                return HTTPException(status_code=400, detail={"code": str(exc), **detail})
            return HTTPException(status_code=400, detail=str(exc))
        if isinstance(exc, ValidationError):
            return HTTPException(status_code=400, detail="invalid_request")
        return HTTPException(status_code=500, detail="internal_error")

    @app.get("/health")
    def health() -> dict[str, Any]:
        """Report node health, signing key, and direct-connection mode. No session. Read-only."""
        signing_public_key = runtime.signing_public_key()
        payload = {
            "ok": True,
            "node_id": runtime.config.node_id,
            "display_name": runtime.config.display_name,
            "endpoint": runtime.config.endpoint,
            "implementation": runtime.config.implementation,
            "registry_mode": runtime.config.registry_mode,
            "canonical_registry_url": runtime.config.canonical_registry_url,
            "public_access_mode": runtime.config.public_access_mode,
            "relay_mode": runtime.config.relay_mode,
            "relay_public_key": runtime.relay_transport_public_key(),
            "relay_transport_key_type": "x25519_aesgcm_v1",
            "signing_public_key": signing_public_key,
            "signing_key_type": "ed25519" if signing_public_key else "",
            "direct_connection": runtime.config.public_access_mode == "direct",
        }
        bridge_health = runtime.bridge_health_fields()
        if bridge_health:
            payload.update(bridge_health)
        return payload

    def _resolve_identity(
        x_sprawl_login_id: str | None = None,
        x_sprawl_session_token: str | None = None,
    ) -> str | None:
        if not isinstance(x_sprawl_login_id, str) or not isinstance(x_sprawl_session_token, str):
            return None
        if not x_sprawl_login_id or not x_sprawl_session_token:
            return None
        return runtime.resolve_session_identity(x_sprawl_login_id, x_sprawl_session_token)

    def _resolve_session_context(
        x_sprawl_login_id: str | None = None,
        x_sprawl_session_token: str | None = None,
    ) -> dict[str, Any] | None:
        if not isinstance(x_sprawl_login_id, str) or not isinstance(x_sprawl_session_token, str):
            return None
        if not x_sprawl_login_id or not x_sprawl_session_token:
            return None
        return runtime.resolve_session_context(x_sprawl_login_id, x_sprawl_session_token)

    def _require_room_state_viewer(
        room_id: str,
        *,
        x_sprawl_login_id: str | None = None,
        x_sprawl_session_token: str | None = None,
    ) -> dict[str, Any]:
        context = _resolve_session_context(x_sprawl_login_id, x_sprawl_session_token)
        if context is None:
            raise HTTPException(status_code=401, detail="authentication_required")
        try:
            runtime.require_room_state_visibility(
                room_id=room_id,
                identity_id=str(context["identity_id"]),
                participant_id=str(context["participant_id"]),
            )
        except Exception as exc:  # pragma: no cover - translated
            raise _translate(exc) from exc
        return context

    def _require_commerce_reader(
        x_sprawl_login_id: str | None = None,
        x_sprawl_session_token: str | None = None,
    ) -> dict[str, Any]:
        context = _resolve_session_context(x_sprawl_login_id, x_sprawl_session_token)
        if context is None:
            raise HTTPException(status_code=401, detail="authentication_required")
        return context

    def _require_node_presence_viewer(
        *,
        x_sprawl_login_id: str | None = None,
        x_sprawl_session_token: str | None = None,
    ) -> dict[str, Any]:
        context = _resolve_session_context(x_sprawl_login_id, x_sprawl_session_token)
        if context is None:
            raise HTTPException(status_code=401, detail="authentication_required")
        try:
            runtime.require_node_presence(
                identity_id=str(context["identity_id"]),
                participant_id=str(context["participant_id"]),
            )
        except Exception as exc:  # pragma: no cover - translated
            raise _translate(exc) from exc
        return context

    @app.get("/plugins")
    def list_plugins(
        x_sprawl_login_id: str | None = Header(default=None),
        x_sprawl_session_token: str | None = Header(default=None),
    ) -> dict[str, Any]:
        """List installed node plugins. Session headers optional. Read-only."""
        identity_id = _resolve_identity(x_sprawl_login_id, x_sprawl_session_token)
        return {"ok": True, "items": runtime.list_node_plugins_for_identity(identity_id)}

    @app.get("/features")
    def list_features(
        x_sprawl_login_id: str | None = Header(default=None),
        x_sprawl_session_token: str | None = Header(default=None),
    ) -> dict[str, Any]:
        """List subscribable features. Session headers optional. Read-only."""
        identity_id = _resolve_identity(x_sprawl_login_id, x_sprawl_session_token)
        return {"ok": True, "items": runtime.list_subscribable_features_for_identity(identity_id)}

    @app.get("/manifest")
    def manifest(
        x_sprawl_login_id: str | None = Header(default=None),
        x_sprawl_session_token: str | None = Header(default=None),
    ) -> dict[str, Any]:
        """Return the node manifest, features, plugins, and capabilities. Session headers optional. Read-only."""
        identity_id = _resolve_identity(x_sprawl_login_id, x_sprawl_session_token)
        capabilities = runtime.list_node_capabilities_for_identity(identity_id)
        node_settings = runtime.get_node_settings()
        signing_public_key = runtime.signing_public_key()
        return {
            "ok": True,
            "node": {
                "node_id": runtime.config.node_id,
                "display_name": runtime.config.display_name,
                "endpoint": runtime.config.endpoint,
                "implementation": runtime.config.implementation,
                "description": runtime.config.description.strip()[:280],
                "registry_mode": runtime.config.registry_mode,
                "canonical_registry_url": runtime.config.canonical_registry_url,
                "anonymity_policy": runtime.config.anonymity_policy,
                "public_access_mode": runtime.config.public_access_mode,
                "relay_mode": runtime.config.relay_mode,
                "relay_public_key": runtime.relay_transport_public_key(),
                "relay_transport_key_type": "x25519_aesgcm_v1",
                "signing_public_key": signing_public_key,
                "signing_key_type": "ed25519" if signing_public_key else "",
                "movement_settings": node_settings["movement_settings"],
            },
            "features": runtime.list_subscribable_features_for_identity(identity_id),
            "plugins": runtime.list_node_plugins_for_identity(identity_id),
            "capabilities": capabilities,
            "actions": capabilities,
        }

    @app.post("/identities/ensure")
    def ensure_identity(payload: EnsureIdentityRequest) -> dict[str, Any]:
        """Create or return an identity from the request body. No session. Writes."""
        try:
            identity_id = runtime.ensure_identity(**payload.model_dump())
        except Exception as exc:  # pragma: no cover - translated
            raise _translate(exc) from exc
        return {"ok": True, "identity_id": identity_id}

    @app.post("/logins/challenge")
    def issue_login(payload: IssueLoginRequest) -> dict[str, Any]:
        """Issue a login challenge for an identity. No session. Writes."""
        try:
            data = runtime.issue_login_challenge(**payload.model_dump())
        except Exception as exc:  # pragma: no cover - translated
            raise _translate(exc) from exc
        return {"ok": True, **data}

    @app.post("/logins/{login_id}/complete")
    def complete_login(login_id: str, payload: CompleteLoginRequest) -> dict[str, Any]:
        """Complete a login challenge and return the session token. No session. Writes."""
        try:
            data = runtime.complete_login(login_id=login_id, challenge_signed=payload.challenge_signed)
        except Exception as exc:  # pragma: no cover - translated
            raise _translate(exc) from exc
        return {"ok": True, **data}

    @app.post("/logins/{login_id}/renew")
    def renew_login_session(
        login_id: str,
        x_sprawl_login_id: str | None = Header(default=None),
        x_sprawl_session_token: str | None = Header(default=None),
    ) -> dict[str, Any]:
        """Renew the current login session. Requires session headers X-Sprawl-Login-Id and X-Sprawl-Session-Token. Writes."""
        if (
            not isinstance(x_sprawl_login_id, str)
            or not isinstance(x_sprawl_session_token, str)
            or not x_sprawl_session_token
            or x_sprawl_login_id != login_id
        ):
            raise HTTPException(status_code=401, detail="authentication_required")
        try:
            data = runtime.renew_authenticated_login(
                login_id=login_id,
                session_token=x_sprawl_session_token,
            )
        except Exception as exc:  # pragma: no cover - translated
            raise _translate(exc) from exc
        return {"ok": True, **data}

    @app.post("/logins/{login_id}/disconnect")
    def disconnect_login_session(
        login_id: str,
        x_sprawl_login_id: str | None = Header(default=None),
        x_sprawl_session_token: str | None = Header(default=None),
    ) -> dict[str, Any]:
        """Disconnect the current login session. Requires session headers X-Sprawl-Login-Id and X-Sprawl-Session-Token. Writes."""
        if (
            not isinstance(x_sprawl_login_id, str)
            or not isinstance(x_sprawl_session_token, str)
            or not x_sprawl_session_token
            or x_sprawl_login_id != login_id
        ):
            raise HTTPException(status_code=401, detail="authentication_required")
        try:
            data = runtime.disconnect_authenticated_login(
                login_id=login_id,
                session_token=x_sprawl_session_token,
            )
        except Exception as exc:  # pragma: no cover - translated
            raise _translate(exc) from exc
        return {"ok": True, **data}

    def _relay_dispatch(method: str, path: str, body: dict[str, Any] | None, headers: dict[str, Any] | None) -> dict[str, Any]:
        normalized_method = str(method).upper()
        normalized_path = str(path)
        parsed_path = urlsplit(normalized_path)
        route_path = parsed_path.path or normalized_path
        query_params = parse_qs(parsed_path.query, keep_blank_values=False)
        header_map = {str(k): str(v) for k, v in dict(headers or {}).items()}
        if normalized_method == "GET" and route_path == "/health":
            return health()
        if normalized_method == "GET" and route_path == "/plugins":
            return list_plugins(
                header_map.get("X-Sprawl-Login-Id"),
                header_map.get("X-Sprawl-Session-Token"),
            )
        if normalized_method == "GET" and route_path == "/features":
            return list_features(
                header_map.get("X-Sprawl-Login-Id"),
                header_map.get("X-Sprawl-Session-Token"),
            )
        if normalized_method == "GET" and route_path == "/manifest":
            return manifest(
                header_map.get("X-Sprawl-Login-Id"),
                header_map.get("X-Sprawl-Session-Token"),
            )
        if normalized_method == "GET" and route_path == "/rooms":
            return list_rooms()
        if normalized_method == "POST" and route_path == "/rooms":
            return create_room(CreateRoomRequest(**dict(body or {})))
        if normalized_method == "PATCH" and route_path.startswith("/rooms/"):
            room_id = route_path.split("/")[2]
            return update_room(room_id, UpdateRoomRequest(**dict(body or {})))
        if normalized_method == "POST" and route_path.endswith("/delete") and route_path.startswith("/rooms/"):
            room_id = route_path.split("/")[2]
            return delete_room(room_id, DeleteRoomRequest(**dict(body or {})))
        if normalized_method == "POST" and route_path == "/identities/ensure":
            return ensure_identity(EnsureIdentityRequest(**dict(body or {})))
        if normalized_method == "POST" and route_path == "/logins/challenge":
            return issue_login(IssueLoginRequest(**dict(body or {})))
        if normalized_method == "POST" and route_path.startswith("/logins/") and route_path.endswith("/complete"):
            login_id = route_path.split("/")[2]
            return complete_login(login_id, CompleteLoginRequest(**dict(body or {})))
        if normalized_method == "POST" and route_path.startswith("/logins/") and route_path.endswith("/renew"):
            login_id = route_path.split("/")[2]
            return renew_login_session(
                login_id,
                header_map.get("X-Sprawl-Login-Id"),
                header_map.get("X-Sprawl-Session-Token"),
            )
        if normalized_method == "POST" and route_path.startswith("/logins/") and route_path.endswith("/disconnect"):
            login_id = route_path.split("/")[2]
            return disconnect_login_session(
                login_id,
                header_map.get("X-Sprawl-Login-Id"),
                header_map.get("X-Sprawl-Session-Token"),
            )
        if normalized_method == "POST" and route_path == "/presence/restore":
            return restore_presence(RestorePresenceRequest(**dict(body or {})))
        if normalized_method == "POST" and route_path.endswith("/join") and route_path.startswith("/rooms/"):
            room_id = route_path.split("/")[2]
            return join_room(room_id, JoinRoomRequest(**dict(body or {})))
        if normalized_method == "POST" and route_path.endswith("/join_requests") and route_path.startswith("/rooms/"):
            room_id = route_path.split("/")[2]
            return create_room_join_request(room_id, JoinRoomRequest(**dict(body or {})))
        if (
            normalized_method == "POST"
            and route_path.endswith("/join_requests/query")
            and route_path.startswith("/rooms/")
        ):
            room_id = route_path.split("/")[2]
            return list_room_join_requests(room_id, QueryRoomJoinRequestsRequest(**dict(body or {})))
        if normalized_method == "POST" and route_path.endswith("/allow") and route_path.startswith("/rooms/"):
            parts = route_path.split("/")
            if len(parts) == 6 and parts[3] == "join_requests" and parts[2] and parts[4]:
                return allow_room_join_request(
                    parts[2],
                    parts[4],
                    DecideRoomJoinRequest(**dict(body or {})),
                )
        if normalized_method == "POST" and route_path.endswith("/deny") and route_path.startswith("/rooms/"):
            parts = route_path.split("/")
            if len(parts) == 6 and parts[3] == "join_requests" and parts[2] and parts[4]:
                return deny_room_join_request(
                    parts[2],
                    parts[4],
                    DecideRoomJoinRequest(**dict(body or {})),
                )
        if normalized_method == "POST" and route_path.endswith("/leave") and route_path.startswith("/rooms/"):
            room_id = route_path.split("/")[2]
            return leave_room(room_id, LeaveRoomRequest(**dict(body or {})))
        if normalized_method == "POST" and route_path.endswith("/kick") and route_path.startswith("/rooms/"):
            room_id = route_path.split("/")[2]
            return kick_room(room_id, KickRoomParticipantRequest(**dict(body or {})))
        if normalized_method == "POST" and route_path.endswith("/ban") and route_path.startswith("/rooms/"):
            room_id = route_path.split("/")[2]
            return ban_room(room_id, BanRoomIdentityRequest(**dict(body or {})))
        if normalized_method == "POST" and route_path.endswith("/complete") and route_path.startswith("/rooms/"):
            room_id = route_path.split("/")[2]
            return complete_room(room_id, CompleteRoomRequest(**dict(body or {})))
        if normalized_method == "GET" and route_path.endswith("/policies") and route_path.startswith("/rooms/"):
            room_id = route_path.split("/")[2]
            return list_room_policy_rules(room_id)
        if normalized_method == "POST" and route_path.endswith("/policies") and route_path.startswith("/rooms/"):
            room_id = route_path.split("/")[2]
            return set_room_policy_rule(room_id, SetRoomPolicyRuleRequest(**dict(body or {})))
        if normalized_method == "POST" and route_path.endswith("/policy_rules") and route_path.startswith("/rooms/"):
            room_id = route_path.split("/")[2]
            return apply_plugin_room_policy_rule(room_id, ApplyPluginRoomPolicyRuleRequest(**dict(body or {})))
        if normalized_method == "GET" and route_path.endswith("/participants") and route_path.startswith("/rooms/"):
            room_id = route_path.split("/")[2]
            return list_room_participants(
                room_id,
                header_map.get("X-Sprawl-Subscriptions"),
                header_map.get("X-Sprawl-Login-Id"),
                header_map.get("X-Sprawl-Session-Token"),
            )
        if normalized_method == "GET" and route_path.endswith("/adjacencies") and route_path.startswith("/rooms/"):
            room_id = route_path.split("/")[2]
            return list_room_adjacencies(room_id)
        if normalized_method == "GET" and route_path.endswith("/messages") and route_path.startswith("/rooms/"):
            room_id = route_path.split("/")[2]
            return list_room_messages(
                room_id,
                header_map.get("X-Sprawl-Subscriptions"),
                header_map.get("X-Sprawl-Login-Id"),
                header_map.get("X-Sprawl-Session-Token"),
            )
        if normalized_method == "POST" and route_path.endswith("/messages") and route_path.startswith("/rooms/"):
            room_id = route_path.split("/")[2]
            return post_room_message(room_id, PostRoomMessageRequest(**dict(body or {})))
        if normalized_method == "POST" and route_path.endswith("/direct_messages") and route_path.startswith("/rooms/"):
            room_id = route_path.split("/")[2]
            return post_direct_message(room_id, DirectMessageRequest(**dict(body or {})))
        if (
            normalized_method == "POST"
            and route_path.endswith("/direct_messages/query")
            and route_path.startswith("/rooms/")
        ):
            room_id = route_path.split("/")[2]
            return list_direct_messages(
                room_id,
                DirectMessageQueryRequest(**dict(body or {})),
                header_map.get("X-Sprawl-Subscriptions"),
            )
        if normalized_method == "POST" and route_path == "/parcels":
            return register_parcel(RegisterParcelRequest(**dict(body or {})))
        if normalized_method == "POST" and route_path == "/parcels/list":
            return list_parcels(ListParcelsRequest(**dict(body or {})))
        if normalized_method == "POST" and route_path == "/inventory/list":
            return list_owner_inventory(ListInventoryRequest(**dict(body or {})))
        if normalized_method == "POST" and route_path == "/inventory/skeleton":
            return list_inventory_skeleton(ListInventoryRequest(**dict(body or {})))
        if normalized_method == "POST" and route_path == "/inventory/folder":
            return list_inventory_folder(InventoryFolderRequest(**dict(body or {})))
        if normalized_method == "POST" and route_path == "/inventory/folders":
            return create_inventory_folder(InventoryFolderCreateRequest(**dict(body or {})))
        if normalized_method == "POST" and route_path == "/inventory/move":
            return move_inventory_item(InventoryItemFolderRequest(**dict(body or {})))
        if normalized_method == "POST" and route_path == "/inventory/copy_into":
            return copy_inventory_into(InventoryItemFolderRequest(**dict(body or {})))
        if normalized_method == "POST" and route_path == "/inventory/create":
            return create_inventory_item(InventoryCreateRequest(**dict(body or {})))
        if normalized_method == "POST" and route_path == "/inventory/edit":
            return edit_inventory_item(InventoryEditRequest(**dict(body or {})))
        if normalized_method == "POST" and route_path == "/inventory/content":
            return read_inventory_content(InventoryContentRequest(**dict(body or {})))
        if normalized_method == "POST" and route_path.startswith("/parcels/") and route_path.endswith("/edges"):
            parcel_id = route_path.split("/")[2]
            return update_parcel_edges(parcel_id, UpdateParcelEdgesRequest(**dict(body or {})))
        if normalized_method == "POST" and route_path.startswith("/parcels/") and route_path.endswith("/delete"):
            parcel_id = route_path.split("/")[2]
            return delete_parcel(parcel_id, DeleteParcelRequest(**dict(body or {})))
        if normalized_method == "POST" and route_path.startswith("/parcels/") and route_path.endswith("/place"):
            parcel_id = route_path.split("/")[2]
            return place_inventory_artifact(parcel_id, PlaceInventoryArtifactRequest(**dict(body or {})))
        if normalized_method == "POST" and route_path == "/artifacts/node":
            return register_node_artifact(RegisterScopedArtifactRequest(**dict(body or {})))
        if normalized_method == "POST" and route_path == "/artifacts/node/list":
            return list_node_artifacts(ArtifactRoomListRequest(**dict(body or {})))
        if normalized_method == "POST" and route_path.startswith("/parcels/") and route_path.endswith("/artifacts/list"):
            parcel_id = route_path.split("/")[2]
            return list_parcel_artifacts(parcel_id, ArtifactRoomListRequest(**dict(body or {})))
        if normalized_method == "POST" and route_path.startswith("/parcels/") and route_path.endswith("/artifacts/rezzed"):
            parcel_id = route_path.split("/")[2]
            return list_rezzed_artifacts(parcel_id, ArtifactRoomListRequest(**dict(body or {})))
        if normalized_method == "POST" and route_path.startswith("/parcels/") and route_path.endswith("/artifacts"):
            parcel_id = route_path.split("/")[2]
            return register_parcel_artifact(parcel_id, RegisterScopedArtifactRequest(**dict(body or {})))
        if normalized_method == "POST" and route_path.endswith("/artifacts") and route_path.startswith("/rooms/"):
            room_id = route_path.split("/")[2]
            return register_artifact(room_id, RegisterArtifactRequest(**dict(body or {})))
        if normalized_method == "POST" and route_path.endswith("/artifacts/list") and route_path.startswith("/rooms/"):
            room_id = route_path.split("/")[2]
            return list_room_artifacts(room_id, ArtifactRoomListRequest(**dict(body or {})))
        if normalized_method == "POST" and route_path == "/artifacts/permissions":
            return grant_artifact_permission(ArtifactPermissionGrantRequest(**dict(body or {})))
        if normalized_method == "POST" and route_path == "/artifacts/permissions/revoke":
            return revoke_artifact_permission(ArtifactPermissionRevokeRequest(**dict(body or {})))
        if normalized_method == "POST" and route_path == "/artifacts/permissions/list":
            return list_artifact_permissions(ArtifactPermissionListRequest(**dict(body or {})))
        if normalized_method == "POST" and route_path.startswith("/artifacts/") and route_path.endswith("/read"):
            artifact_id = route_path.split("/")[2]
            return read_artifact(artifact_id, ArtifactReadRequest(**dict(body or {})))
        if normalized_method == "POST" and route_path.startswith("/artifacts/") and route_path.endswith("/edit"):
            artifact_id = route_path.split("/")[2]
            return update_artifact(artifact_id, ArtifactEditRequest(**dict(body or {})))
        if normalized_method == "POST" and route_path.startswith("/artifacts/") and route_path.endswith("/take"):
            artifact_id = route_path.split("/")[2]
            return take_artifact(artifact_id, ArtifactTakeRequest(**dict(body or {})))
        if normalized_method == "POST" and route_path.startswith("/artifacts/") and route_path.endswith("/copy"):
            artifact_id = route_path.split("/")[2]
            return copy_artifact(artifact_id, ArtifactTakeRequest(**dict(body or {})))
        if normalized_method == "POST" and route_path.startswith("/artifacts/") and route_path.endswith("/delete"):
            artifact_id = route_path.split("/")[2]
            return delete_artifact(artifact_id, ArtifactDeleteRequest(**dict(body or {})))
        if normalized_method == "POST" and route_path.startswith("/artifacts/") and route_path.endswith("/lock"):
            artifact_id = route_path.split("/")[2]
            return request_artifact_lock(artifact_id, ArtifactLockRequest(**dict(body or {})))
        if normalized_method == "POST" and route_path.startswith("/artifacts/") and route_path.endswith("/unlock"):
            artifact_id = route_path.split("/")[2]
            return release_artifact_lock(artifact_id, ArtifactReleaseRequest(**dict(body or {})))
        if normalized_method == "POST" and route_path == "/objects":
            return register_object(RegisterObjectRequest(**dict(body or {})))
        if normalized_method == "POST" and route_path.startswith("/objects/") and route_path.endswith("/action_availability"):
            object_id = route_path.split("/")[2]
            return set_object_action_availability(object_id, SetObjectActionAvailabilityRequest(**dict(body or {})))
        if normalized_method == "POST" and route_path.startswith("/objects/") and route_path.endswith("/actions/execute"):
            object_id = route_path.split("/")[2]
            return execute_object_action(object_id, ExecuteObjectActionRequest(**dict(body or {})))
        if normalized_method == "GET" and route_path.startswith("/objects/") and route_path.endswith("/inspect"):
            object_id = route_path.split("/")[2]
            return inspect_object(object_id, header_map.get("X-Sprawl-Subscriptions"))
        if normalized_method == "POST" and route_path.startswith("/objects/") and route_path.endswith("/state"):
            object_id = route_path.split("/")[2]
            return update_object_state(object_id, UpdateObjectStateRequest(**dict(body or {})))
        if normalized_method == "POST" and "/channels/" in route_path and route_path.startswith("/objects/") and route_path.endswith("/events"):
            object_id = route_path.split("/")[2]
            channel = route_path.split("/")[4]
            return publish_object_channel_event(object_id, channel, PublishObjectChannelEventRequest(**dict(body or {})))
        if normalized_method == "POST" and "/channels/" in route_path and route_path.startswith("/objects/") and route_path.endswith("/reconcile"):
            object_id = route_path.split("/")[2]
            channel = route_path.split("/")[4]
            return reconcile_object_channel(object_id, channel, ReconcileObjectChannelRequest(**dict(body or {})))
        if normalized_method == "GET" and "/channels/" in route_path and route_path.startswith("/objects/") and route_path.endswith("/events"):
            object_id = route_path.split("/")[2]
            channel = route_path.split("/")[4]
            after_sequence_id_raw = (query_params.get("after_sequence_id") or [None])[-1]
            authoritative_only_raw = (query_params.get("authoritative_only") or [None])[-1]
            after_sequence_id = int(after_sequence_id_raw) if after_sequence_id_raw not in {None, ""} else None
            authoritative_only = str(authoritative_only_raw).lower() in {"1", "true", "yes"}
            return list_object_channel_events(object_id, channel, after_sequence_id, authoritative_only, header_map.get("X-Sprawl-Subscriptions"))
        if normalized_method == "GET" and route_path.endswith("/objects") and route_path.startswith("/rooms/"):
            room_id = route_path.split("/")[2]
            return list_room_objects(
                room_id,
                header_map.get("X-Sprawl-Subscriptions"),
                header_map.get("X-Sprawl-Login-Id"),
                header_map.get("X-Sprawl-Session-Token"),
            )
        if normalized_method == "POST" and route_path.endswith("/positions/participants") and route_path.startswith("/rooms/"):
            room_id = route_path.split("/")[2]
            return set_participant_position(room_id, SetParticipantPositionRequest(**dict(body or {})))
        if normalized_method == "POST" and route_path.startswith("/rooms/") and route_path.endswith("/move"):
            parts = route_path.split("/")
            if len(parts) == 4:
                return apply_room_move(parts[2], MoveIntentRequest(**dict(body or {})))
        if normalized_method == "POST" and route_path.startswith("/participants/") and route_path.endswith("/location"):
            participant_id = route_path.split("/")[2]
            return inspect_participant_location(participant_id, InspectParticipantLocationRequest(**dict(body or {})))
        if normalized_method == "POST" and route_path.startswith("/participants/") and route_path.endswith("/movement"):
            participant_id = route_path.split("/")[2]
            return inspect_participant_movement(participant_id, InspectParticipantLocationRequest(**dict(body or {})))
        if normalized_method == "POST" and route_path.startswith("/participants/") and route_path.endswith("/home"):
            participant_id = route_path.split("/")[2]
            return set_home_destination(participant_id, SetHomeDestinationRequest(**dict(body or {})))
        if normalized_method == "POST" and route_path.startswith("/participants/") and route_path.endswith("/go_home"):
            participant_id = route_path.split("/")[2]
            return go_home(participant_id, GoHomeRequest(**dict(body or {})))
        if normalized_method == "POST" and route_path.startswith("/participants/") and route_path.endswith("/goto_coordinate/preview"):
            participant_id = route_path.split("/")[2]
            return preview_goto_coordinate(participant_id, GotoCoordinateRequest(**dict(body or {})))
        if normalized_method == "POST" and route_path.startswith("/participants/") and route_path.endswith("/goto_coordinate"):
            participant_id = route_path.split("/")[2]
            return goto_coordinate(participant_id, GotoCoordinateRequest(**dict(body or {})))
        if normalized_method == "POST" and route_path.startswith("/participants/") and route_path.endswith("/goto_object/preview"):
            participant_id = route_path.split("/")[2]
            return preview_goto_object(participant_id, GotoObjectRequest(**dict(body or {})))
        if normalized_method == "POST" and route_path.startswith("/participants/") and route_path.endswith("/goto_object"):
            participant_id = route_path.split("/")[2]
            return goto_object(participant_id, GotoObjectRequest(**dict(body or {})))
        if normalized_method == "POST" and route_path.startswith("/participants/") and route_path.endswith("/goto_participant/preview"):
            participant_id = route_path.split("/")[2]
            return preview_goto_participant(participant_id, GotoParticipantRequest(**dict(body or {})))
        if normalized_method == "POST" and route_path.startswith("/participants/") and route_path.endswith("/goto_participant"):
            participant_id = route_path.split("/")[2]
            return goto_participant(participant_id, GotoParticipantRequest(**dict(body or {})))
        if normalized_method == "GET" and route_path == "/node/settings":
            return get_node_settings()
        if normalized_method == "GET" and route_path == "/node/default_entry_target":
            return get_default_entry_target()
        if normalized_method == "POST" and route_path == "/node/default_entry_target":
            return set_default_entry_target(SetDefaultEntryTargetRequest(**dict(body or {})))
        if normalized_method == "GET" and route_path == "/node/presence":
            return inspect_node_presence(
                header_map.get("X-Sprawl-Login-Id"),
                header_map.get("X-Sprawl-Session-Token"),
            )
        if normalized_method == "POST" and route_path == "/node/settings/movement":
            return set_node_movement_settings(SetNodeMovementSettingsRequest(**dict(body or {})))
        if normalized_method == "POST" and route_path == "/node/settings/movement/identity":
            return set_identity_movement_policy(SetIdentityMovementPolicyRequest(**dict(body or {})))
        if normalized_method == "POST" and route_path == "/node/settings/movement/group":
            return set_group_movement_policy(SetGroupMovementPolicyRequest(**dict(body or {})))
        if normalized_method == "POST" and route_path == "/node/settings/movement/effective":
            return inspect_effective_movement_settings(InspectEffectiveMovementSettingsRequest(**dict(body or {})))
        if normalized_method == "POST" and route_path.startswith("/objects/") and route_path.endswith("/position"):
            object_id = route_path.split("/")[2]
            return set_object_position(object_id, SetObjectPositionRequest(**dict(body or {})))
        if normalized_method == "GET" and route_path.endswith("/positions") and route_path.startswith("/rooms/"):
            room_id = route_path.split("/")[2]
            return list_room_positions(
                room_id,
                header_map.get("X-Sprawl-Subscriptions"),
                header_map.get("X-Sprawl-Login-Id"),
                header_map.get("X-Sprawl-Session-Token"),
            )
        if normalized_method == "GET" and route_path == "/commerce/accounts":
            return list_accounts(
                owner_identity_id=(query_params.get("owner_identity_id") or [None])[-1],
                limit=(query_params.get("limit") or [None])[-1],
                after_created_at=(query_params.get("after_created_at") or [None])[-1],
                after_account_id=(query_params.get("after_account_id") or [None])[-1],
                asset_code=(query_params.get("asset_code") or [None])[-1],
                x_sprawl_login_id=header_map.get("X-Sprawl-Login-Id"),
                x_sprawl_session_token=header_map.get("X-Sprawl-Session-Token"),
            )
        if normalized_method == "POST" and route_path == "/commerce/accounts":
            return ensure_account(EnsureCommerceAccountRequest(**dict(body or {})))
        if normalized_method == "POST" and route_path.startswith("/commerce/accounts/") and route_path.endswith("/credit"):
            account_id = route_path.split("/")[3]
            return credit_account(account_id, CreditAccountRequest(**dict(body or {})))
        if normalized_method == "GET" and route_path == "/commerce/transfers":
            return list_transfers(
                limit=(query_params.get("limit") or [None])[-1],
                after_created_at=(query_params.get("after_created_at") or [None])[-1],
                after_transfer_id=(query_params.get("after_transfer_id") or [None])[-1],
                x_sprawl_login_id=header_map.get("X-Sprawl-Login-Id"),
                x_sprawl_session_token=header_map.get("X-Sprawl-Session-Token"),
            )
        if normalized_method == "POST" and route_path == "/commerce/transfers":
            return create_transfer(TransferRequest(**dict(body or {})))
        if normalized_method == "GET" and route_path == "/commerce/escrows":
            return list_escrows(
                limit=(query_params.get("limit") or [None])[-1],
                after_created_at=(query_params.get("after_created_at") or [None])[-1],
                after_escrow_id=(query_params.get("after_escrow_id") or [None])[-1],
                x_sprawl_login_id=header_map.get("X-Sprawl-Login-Id"),
                x_sprawl_session_token=header_map.get("X-Sprawl-Session-Token"),
            )
        if normalized_method == "POST" and route_path == "/commerce/escrows":
            return create_escrow(CreateEscrowRequest(**dict(body or {})))
        if normalized_method == "POST" and route_path.startswith("/commerce/escrows/") and route_path.endswith("/release"):
            escrow_id = route_path.split("/")[3]
            return release_escrow(escrow_id, ReleaseEscrowRequest(**dict(body or {})))
        if normalized_method == "GET" and route_path == "/commerce/bridge/deposit-instructions":
            return bridge_deposit_instructions(
                x_sprawl_login_id=header_map.get("X-Sprawl-Login-Id"),
                x_sprawl_session_token=header_map.get("X-Sprawl-Session-Token"),
            )
        if normalized_method == "GET" and route_path == "/commerce/bridge/deposits":
            return list_bridge_deposits(
                limit=(query_params.get("limit") or [None])[-1],
                after_created_at=(query_params.get("after_created_at") or [None])[-1],
                after_deposit_id=(query_params.get("after_deposit_id") or [None])[-1],
                x_sprawl_login_id=header_map.get("X-Sprawl-Login-Id"),
                x_sprawl_session_token=header_map.get("X-Sprawl-Session-Token"),
            )
        if normalized_method == "GET" and route_path == "/commerce/bridge/withdrawals":
            return list_bridge_withdrawals(
                limit=(query_params.get("limit") or [None])[-1],
                after_created_at=(query_params.get("after_created_at") or [None])[-1],
                after_withdrawal_id=(query_params.get("after_withdrawal_id") or [None])[-1],
                x_sprawl_login_id=header_map.get("X-Sprawl-Login-Id"),
                x_sprawl_session_token=header_map.get("X-Sprawl-Session-Token"),
            )
        if normalized_method == "GET" and route_path == "/commerce/bridge/events":
            return list_bridge_events(
                limit=(query_params.get("limit") or [None])[-1],
                after_created_at=(query_params.get("after_created_at") or [None])[-1],
                after_event_id=(query_params.get("after_event_id") or [None])[-1],
                x_sprawl_login_id=header_map.get("X-Sprawl-Login-Id"),
                x_sprawl_session_token=header_map.get("X-Sprawl-Session-Token"),
            )
        if normalized_method == "POST" and route_path == "/commerce/bridge/withdrawals":
            return request_bridge_withdrawal(BridgeWithdrawalRequest(**dict(body or {})))
        if (
            normalized_method == "POST"
            and route_path.startswith("/commerce/bridge/withdrawals/")
            and route_path.endswith("/cancel")
        ):
            withdrawal_id = route_path.split("/")[4]
            return cancel_bridge_withdrawal(
                withdrawal_id,
                BridgeWithdrawalCancelRequest(**dict(body or {})),
            )
        if normalized_method == "GET" and route_path == "/commerce/bridge/wraps":
            return list_bridge_wraps(
                limit=(query_params.get("limit") or [None])[-1],
                after_created_at=(query_params.get("after_created_at") or [None])[-1],
                after_wrap_id=(query_params.get("after_wrap_id") or [None])[-1],
                x_sprawl_login_id=header_map.get("X-Sprawl-Login-Id"),
                x_sprawl_session_token=header_map.get("X-Sprawl-Session-Token"),
            )
        if normalized_method == "POST" and route_path == "/commerce/bridge/wraps":
            return request_bridge_wrap(BridgeWrapRequest(**dict(body or {})))
        if (
            normalized_method == "POST"
            and route_path.startswith("/commerce/bridge/wraps/")
            and route_path.endswith("/cancel")
        ):
            wrap_id = route_path.split("/")[4]
            return cancel_bridge_wrap(wrap_id, BridgeWrapCancelRequest(**dict(body or {})))
        if normalized_method == "GET" and route_path == "/commerce/bridge/unwraps":
            return list_bridge_unwraps(
                limit=(query_params.get("limit") or [None])[-1],
                after_created_at=(query_params.get("after_created_at") or [None])[-1],
                after_unwrap_id=(query_params.get("after_unwrap_id") or [None])[-1],
                x_sprawl_login_id=header_map.get("X-Sprawl-Login-Id"),
                x_sprawl_session_token=header_map.get("X-Sprawl-Session-Token"),
            )
        if normalized_method == "POST" and route_path == "/commerce/bridge/unwraps":
            return request_bridge_unwrap(BridgeUnwrapRequest(**dict(body or {})))
        if (
            normalized_method == "POST"
            and route_path.startswith("/commerce/bridge/unwraps/")
            and route_path.endswith("/cancel")
        ):
            unwrap_id = route_path.split("/")[4]
            return cancel_bridge_unwrap(
                unwrap_id,
                BridgeUnwrapCancelRequest(**dict(body or {})),
            )
        if normalized_method == "POST" and route_path == "/user-streams/query":
            return list_user_datastreams(UserDatastreamListRequest(**dict(body or {})))
        if normalized_method == "POST" and route_path == "/user-streams/requests":
            return request_user_datastream(UserDatastreamRequestCreateRequest(**dict(body or {})))
        if normalized_method == "POST" and route_path.startswith("/user-streams/") and route_path.endswith("/revoke"):
            stream_id = route_path.split("/")[2]
            return revoke_user_datastream(stream_id, UserDatastreamRevokeRequest(**dict(body or {})))
        if normalized_method == "GET" and route_path.startswith("/scene/") and route_path.count("/") == 2:
            card = route_path.split("/", 2)[2]
            if card:
                return get_scene_card(
                    card,
                    room_id=(query_params.get("room_id") or [None])[-1],
                    since=(query_params.get("since") or [None])[-1],
                    x_sprawl_subscriptions=header_map.get("X-Sprawl-Subscriptions"),
                    x_sprawl_login_id=header_map.get("X-Sprawl-Login-Id"),
                    x_sprawl_session_token=header_map.get("X-Sprawl-Session-Token"),
                )
        if normalized_method == "GET" and route_path.startswith("/streams/") and route_path.count("/") == 2:
            name = route_path.split("/", 2)[2]
            if name:
                raw_now = (query_params.get("start_at_now") or [None])[-1]
                start_at_now = str(raw_now or "").strip().lower() in {"1", "true", "yes", "on"}
                raw_limit = (query_params.get("limit") or [None])[-1]
                if raw_limit is None:
                    limit = None
                else:
                    try:
                        limit = int(raw_limit)
                    except (TypeError, ValueError):
                        raise HTTPException(status_code=400, detail="relay_query_invalid:limit")
                return pull_resident_stream(
                    name,
                    scope=(query_params.get("scope") or [None])[-1],
                    start_at_now=start_at_now,
                    limit=limit,
                    cursor_id=(query_params.get("cursor_id") or [None])[-1],
                    cursor_version=(query_params.get("cursor_version") or [None])[-1],
                    cursor_boundary=(query_params.get("cursor_boundary") or [None])[-1],
                    x_sprawl_subscriptions=header_map.get("X-Sprawl-Subscriptions"),
                    x_sprawl_login_id=header_map.get("X-Sprawl-Login-Id"),
                    x_sprawl_session_token=header_map.get("X-Sprawl-Session-Token"),
                )
        if normalized_method == "GET" and route_path == "/portals":
            return list_portals()
        if normalized_method == "POST" and route_path == "/portals":
            return create_portal(CreatePortalRequest(**dict(body or {})))
        if normalized_method == "PATCH" and route_path.startswith("/portals/") and route_path.count("/") == 2:
            portal_pair_id = route_path.split("/", 2)[2]
            if portal_pair_id:
                return update_portal(portal_pair_id, UpdatePortalRequest(**dict(body or {})))
        if normalized_method == "POST" and route_path.startswith("/portals/") and route_path.endswith("/delete"):
            parts = route_path.split("/")
            if len(parts) == 4 and parts[2]:
                return delete_portal(parts[2], DeletePortalRequest(**dict(body or {})))
        if normalized_method == "GET" and route_path.startswith("/portals/") and route_path.endswith("/parts"):
            parts = route_path.split("/")
            if len(parts) == 4 and parts[2]:
                return list_portal_parts(parts[2])
        if normalized_method == "GET" and route_path.startswith("/portals/") and route_path.endswith("/traversal_events"):
            parts = route_path.split("/")
            if len(parts) == 4 and parts[2]:
                return list_portal_traversal_events(parts[2])
        if normalized_method == "PATCH" and route_path.startswith("/portal_parts/") and route_path.count("/") == 2:
            portal_id = route_path.split("/", 2)[2]
            if portal_id:
                return update_portal_part(portal_id, UpdatePortalPartRequest(**dict(body or {})))
        if normalized_method == "POST" and route_path.startswith("/portal_parts/") and route_path.endswith("/place"):
            parts = route_path.split("/")
            if len(parts) == 4 and parts[2]:
                return place_portal_part(parts[2], PlacePortalPartRequest(**dict(body or {})))
        if normalized_method == "POST" and route_path.startswith("/portal_parts/") and route_path.endswith("/unplace"):
            parts = route_path.split("/")
            if len(parts) == 4 and parts[2]:
                return unplace_portal_part(parts[2], UnplacePortalPartRequest(**dict(body or {})))
        if normalized_method == "POST" and route_path.startswith("/portal_parts/") and route_path.endswith("/traverse"):
            parts = route_path.split("/")
            if len(parts) == 4 and parts[2]:
                return traverse_portal_part(parts[2], TraversePortalPartRequest(**dict(body or {})))
        if normalized_method == "POST" and route_path == "/teleports/offers":
            return offer_teleport(TeleportOfferRequest(**dict(body or {})))
        if normalized_method == "POST" and route_path == "/ads/query":
            return search_classified_ads(AdSearchRequest(**dict(body or {})))
        if normalized_method == "POST" and route_path == "/ads/withdraw":
            return withdraw_classified_ad(AdWithdrawRequest(**dict(body or {})))
        if normalized_method == "POST" and route_path == "/ads":
            return post_classified_ad(AdPostRequest(**dict(body or {})))
        raise HTTPException(status_code=400, detail=f"relay_path_not_supported:{normalized_method}:{route_path}")

    @app.post("/relay/ingress")
    def relay_ingress(payload: RelayIngressRequest) -> dict[str, Any]:
        """Operator/internal. Accept one relay ingress envelope and return its receipt. No session. Writes."""
        try:
            receipt = runtime.accept_relay_envelope(**payload.model_dump())
            inner = runtime.decrypt_relay_envelope(payload.envelope_ciphertext)
            response = _relay_dispatch(
                str(inner.get("method") or "GET"),
                str(inner.get("path") or ""),
                inner.get("body") if isinstance(inner.get("body"), dict) or inner.get("body") is None else None,
                inner.get("headers") if isinstance(inner.get("headers"), dict) or inner.get("headers") is None else None,
            )
        except Exception as exc:  # pragma: no cover - translated
            raise _translate(exc) from exc
        return {"ok": True, "receipt": receipt, "response": response}

    @app.get("/rooms")
    def list_rooms() -> dict[str, Any]:
        """List rooms. No session. Read-only."""
        return {"ok": True, "items": runtime.list_rooms()}

    @app.get("/scene/{card}")
    def get_scene_card(
        card: str,
        room_id: str | None = None,
        since: str | None = None,
        x_sprawl_subscriptions: str | None = Header(default=None),
        x_sprawl_login_id: str | None = Header(default=None),
        x_sprawl_session_token: str | None = Header(default=None),
    ) -> dict[str, Any]:
        """Return a scene card. The world card needs no session. Any other card requires session headers X-Sprawl-Login-Id and X-Sprawl-Session-Token plus the room_presence subscription. Read-only."""
        if card == "world":
            try:
                scene_card = runtime.inspect_scene_card(card="world", since=since)
            except Exception as exc:  # pragma: no cover - translated
                raise _translate(exc) from exc
            return {"ok": True, "card": scene_card}

        subscriptions = _parse_subscriptions(x_sprawl_subscriptions)
        _require_subscription("room_presence", subscriptions)
        resolved_room_id = room_id.strip() if isinstance(room_id, str) else ""
        if resolved_room_id == "":
            context = _resolve_session_context(x_sprawl_login_id, x_sprawl_session_token)
            if context is None:
                raise HTTPException(status_code=401, detail="authentication_required")
            session_room_id = context.get("room_id")
            if not isinstance(session_room_id, str) or session_room_id.strip() == "":
                raise HTTPException(status_code=400, detail="room_id_missing")
            resolved_room_id = session_room_id.strip()
        context = _require_room_state_viewer(
            resolved_room_id,
            x_sprawl_login_id=x_sprawl_login_id,
            x_sprawl_session_token=x_sprawl_session_token,
        )
        try:
            scene_card = runtime.inspect_scene_card(
                card=card,
                room_id=resolved_room_id,
                since=since,
                viewer_participant_id=str(context.get("participant_id") or ""),
            )
        except Exception as exc:  # pragma: no cover - translated
            raise _translate(exc) from exc
        return {"ok": True, "card": scene_card}

    @app.get("/streams/{name}")
    def pull_resident_stream(
        name: str,
        scope: str | None = None,
        start_at_now: bool = False,
        limit: int | None = None,
        cursor_id: str | None = None,
        cursor_version: str | None = None,
        cursor_boundary: str | None = None,
        x_sprawl_subscriptions: str | None = Header(default=None),
        x_sprawl_login_id: str | None = Header(default=None),
        x_sprawl_session_token: str | None = Header(default=None),
    ) -> dict[str, Any]:
        """Fold one stored feature channel. A plugin signal is not this route. Requires session headers X-Sprawl-Login-Id and X-Sprawl-Session-Token and a subscription for that channel. Read-only."""
        feature = _RESIDENT_STREAMS.get(name)
        if feature is None:
            if _resolve_session_context(x_sprawl_login_id, x_sprawl_session_token) is None:
                raise HTTPException(status_code=401, detail="authentication_required")
            raise HTTPException(status_code=400, detail="stream_not_resident")
        subscriptions = _parse_subscriptions(x_sprawl_subscriptions)
        _require_subscription(feature, subscriptions)
        resolved_scope = scope.strip() if isinstance(scope, str) else ""
        if resolved_scope == "":
            context = _resolve_session_context(x_sprawl_login_id, x_sprawl_session_token)
            if context is None:
                raise HTTPException(status_code=401, detail="authentication_required")
            session_room_id = context.get("room_id")
            if not isinstance(session_room_id, str) or session_room_id.strip() == "":
                raise HTTPException(status_code=400, detail="room_id_missing")
            resolved_scope = session_room_id.strip()
        _require_room_state_viewer(
            resolved_scope,
            x_sprawl_login_id=x_sprawl_login_id,
            x_sprawl_session_token=x_sprawl_session_token,
        )
        try:
            page = runtime.pull_stored_stream(
                family="feature_channel",
                name=name,
                scope=resolved_scope,
                cursor=_resident_stream_cursor(
                    scope=resolved_scope,
                    cursor_id=cursor_id,
                    cursor_version=cursor_version,
                    cursor_boundary=cursor_boundary,
                ),
                start_at_now=bool(start_at_now),
                limit=limit,
            )
        except Exception as exc:  # pragma: no cover - translated
            raise _translate(exc) from exc
        if name == "room_messages":
            _filter_image_links({"items": [event["body"] for event in page["items"]]}, subscriptions)
        return {"ok": True, "pull": page}

    @app.get("/groups")
    def list_groups(
        x_sprawl_login_id: str | None = Header(default=None),
        x_sprawl_session_token: str | None = Header(default=None),
    ) -> dict[str, Any]:
        """List groups the caller may see. Session headers optional. Read-only."""
        viewer_identity_id = _resolve_identity(x_sprawl_login_id, x_sprawl_session_token)
        return {
            "ok": True,
            "items": runtime.list_groups(
                viewer_identity_id=viewer_identity_id,
                enforce_visibility=True,
            ),
        }

    @app.post("/groups")
    def create_group(payload: CreateGroupRequest) -> dict[str, Any]:
        """Create a group. Caller identity and auth_proof are in the request body. Writes."""
        try:
            item = runtime.create_group(**payload.model_dump())
        except Exception as exc:  # pragma: no cover - translated
            raise _translate(exc) from exc
        return {"ok": True, "item": item}

    @app.post("/groups/{group_id}/delete")
    def delete_group(group_id: str, payload: DeleteGroupRequest) -> dict[str, Any]:
        """Delete a group. Caller identity and auth_proof are in the request body. Writes."""
        try:
            runtime.delete_group(group_id=group_id, **payload.model_dump())
        except Exception as exc:  # pragma: no cover - translated
            raise _translate(exc) from exc
        return {"ok": True}

    @app.post("/groups/{group_id}/relay")
    def set_group_relay(group_id: str, payload: GroupRelayRequest) -> dict[str, Any]:
        """Set a group's relay. Caller identity and auth_proof are in the request body. Writes."""
        try:
            item = runtime.set_group_relay(group_id=group_id, **payload.model_dump())
        except Exception as exc:  # pragma: no cover - translated
            raise _translate(exc) from exc
        return {"ok": True, "item": item}

    @app.post("/groups/{group_id}/relay/clear")
    def clear_group_relay(group_id: str, payload: DeleteGroupRequest) -> dict[str, Any]:
        """Clear a group's relay. Caller identity and auth_proof are in the request body. Writes."""
        try:
            item = runtime.clear_group_relay(group_id=group_id, **payload.model_dump())
        except Exception as exc:  # pragma: no cover - translated
            raise _translate(exc) from exc
        return {"ok": True, "item": item}

    @app.get("/groups/{group_id}")
    def get_group(
        group_id: str,
        x_sprawl_login_id: str | None = Header(default=None),
        x_sprawl_session_token: str | None = Header(default=None),
    ) -> dict[str, Any]:
        """Return one group if the caller may see it. Session headers optional. Read-only."""
        viewer_identity_id = _resolve_identity(x_sprawl_login_id, x_sprawl_session_token)
        try:
            item = runtime.get_group(
                group_id,
                viewer_identity_id=viewer_identity_id,
                enforce_visibility=True,
            )
        except Exception as exc:  # pragma: no cover - translated
            raise _translate(exc) from exc
        return {"ok": True, "item": item}

    @app.get("/groups/{group_id}/members")
    def list_group_members(
        group_id: str,
        x_sprawl_login_id: str | None = Header(default=None),
        x_sprawl_session_token: str | None = Header(default=None),
    ) -> dict[str, Any]:
        """List members of one group. Session headers optional. Read-only."""
        viewer_identity_id = _resolve_identity(x_sprawl_login_id, x_sprawl_session_token)
        try:
            items = runtime.list_group_members(
                group_id,
                viewer_identity_id=viewer_identity_id,
                enforce_visibility=True,
            )
        except Exception as exc:  # pragma: no cover - translated
            raise _translate(exc) from exc
        return {"ok": True, "items": items}

    @app.post("/groups/{group_id}/members")
    def add_group_member(group_id: str, payload: AddGroupMemberRequest) -> dict[str, Any]:
        """Add a group member. Caller identity and auth_proof are in the request body. Writes."""
        try:
            runtime.add_group_member(group_id=group_id, **payload.model_dump())
        except Exception as exc:  # pragma: no cover - translated
            raise _translate(exc) from exc
        return {"ok": True}

    @app.post("/groups/invitations")
    def list_group_invitations(payload: GroupInvitationDecisionRequest) -> dict[str, Any]:
        """List group invitations for the caller. Caller identity and auth_proof are in the request body. Read-only."""
        try:
            items = runtime.list_group_invitations(**payload.model_dump())
        except Exception as exc:  # pragma: no cover - translated
            raise _translate(exc) from exc
        return {"ok": True, "items": items}

    @app.post("/requests/query")
    def list_consent_requests(payload: QueryConsentRequestsRequest) -> dict[str, Any]:
        """List consent requests for the caller. Caller identity and auth_proof are in the request body. Read-only."""
        try:
            items = runtime.list_consent_requests(**payload.model_dump())
        except Exception as exc:  # pragma: no cover - translated
            raise _translate(exc) from exc
        return {"ok": True, "items": items}

    @app.get("/groups/{group_id}/roles")
    def list_group_roles(
        group_id: str,
        x_sprawl_login_id: str | None = Header(default=None),
        x_sprawl_session_token: str | None = Header(default=None),
    ) -> dict[str, Any]:
        """List roles of one group. Session headers optional. Read-only."""
        viewer_identity_id = _resolve_identity(x_sprawl_login_id, x_sprawl_session_token)
        try:
            items = runtime.list_group_roles(
                group_id,
                viewer_identity_id=viewer_identity_id,
                enforce_visibility=True,
            )
        except Exception as exc:  # pragma: no cover - translated
            raise _translate(exc) from exc
        return {"ok": True, "items": items}

    @app.post("/groups/{group_id}/roles")
    def create_group_role(group_id: str, payload: CreateGroupRoleRequest) -> dict[str, Any]:
        """Create a group role. Caller identity and auth_proof are in the request body. Writes."""
        try:
            item = runtime.create_group_role(group_id=group_id, **payload.model_dump())
        except Exception as exc:  # pragma: no cover - translated
            raise _translate(exc) from exc
        return {"ok": True, "item": item}

    @app.post("/groups/{group_id}/roles/assign")
    def assign_group_role(group_id: str, payload: AssignGroupRoleRequest) -> dict[str, Any]:
        """Assign a group role to a member. Caller identity and auth_proof are in the request body. Writes."""
        try:
            runtime.assign_group_role(group_id=group_id, **payload.model_dump())
        except Exception as exc:  # pragma: no cover - translated
            raise _translate(exc) from exc
        return {"ok": True}

    @app.post("/groups/{group_id}/roles/unassign")
    def unassign_group_role(group_id: str, payload: UnassignGroupRoleRequest) -> dict[str, Any]:
        """Remove a group role from a member. Caller identity and auth_proof are in the request body. Writes."""
        try:
            runtime.unassign_group_role(group_id=group_id, **payload.model_dump())
        except Exception as exc:  # pragma: no cover - translated
            raise _translate(exc) from exc
        return {"ok": True}

    @app.post("/groups/{group_id}/roles/{role_id}")
    def update_group_role(group_id: str, role_id: str, payload: UpdateGroupRoleRequest) -> dict[str, Any]:
        """Update a group role. Caller identity and auth_proof are in the request body. Writes."""
        try:
            item = runtime.update_group_role(group_id=group_id, role_id=role_id, **payload.model_dump())
        except Exception as exc:  # pragma: no cover - translated
            raise _translate(exc) from exc
        return {"ok": True, "item": item}

    @app.post("/groups/{group_id}/roles/{role_id}/delete")
    def delete_group_role(group_id: str, role_id: str, payload: DeleteGroupRoleRequest) -> dict[str, Any]:
        """Delete a group role. Caller identity and auth_proof are in the request body. Writes."""
        try:
            runtime.delete_group_role(group_id=group_id, role_id=role_id, **payload.model_dump())
        except Exception as exc:  # pragma: no cover - translated
            raise _translate(exc) from exc
        return {"ok": True}

    @app.post("/groups/{group_id}/invitations/accept")
    def accept_group_invitation(group_id: str, payload: GroupInvitationDecisionRequest) -> dict[str, Any]:
        """Accept a group invitation. Caller identity and auth_proof are in the request body. Writes."""
        try:
            runtime.accept_group_invitation(group_id=group_id, **payload.model_dump())
        except Exception as exc:  # pragma: no cover - translated
            raise _translate(exc) from exc
        return {"ok": True}

    @app.post("/groups/{group_id}/invitations/decline")
    def decline_group_invitation(group_id: str, payload: GroupInvitationDecisionRequest) -> dict[str, Any]:
        """Decline a group invitation. Caller identity and auth_proof are in the request body. Writes."""
        try:
            runtime.decline_group_invitation(group_id=group_id, **payload.model_dump())
        except Exception as exc:  # pragma: no cover - translated
            raise _translate(exc) from exc
        return {"ok": True}

    @app.post("/requests/{request_id}/accept")
    def accept_consent_request(request_id: str, payload: ConsentRequestDecisionRequest) -> dict[str, Any]:
        """Accept a consent request. Caller identity and auth_proof are in the request body. Writes."""
        try:
            item = runtime.accept_consent_request(request_id=request_id, **payload.model_dump())
        except Exception as exc:  # pragma: no cover - translated
            raise _translate(exc) from exc
        return {"ok": True, "item": item}

    @app.post("/requests/{request_id}/decline")
    def decline_consent_request(request_id: str, payload: ConsentRequestDecisionRequest) -> dict[str, Any]:
        """Decline a consent request. Caller identity and auth_proof are in the request body. Writes."""
        try:
            item = runtime.decline_consent_request(request_id=request_id, **payload.model_dump())
        except Exception as exc:  # pragma: no cover - translated
            raise _translate(exc) from exc
        return {"ok": True, "item": item}

    @app.post("/friends/query")
    def list_friends(payload: FriendRemoveRequest) -> dict[str, Any]:
        """List the caller's friends. Caller identity and auth_proof are in the request body. Read-only."""
        try:
            items = runtime.list_friends(**payload.model_dump())
        except Exception as exc:  # pragma: no cover - translated
            raise _translate(exc) from exc
        return {"ok": True, "items": items}

    @app.post("/friends/requests")
    def send_friend_request(payload: FriendRequestCreateRequest) -> dict[str, Any]:
        """Send a friend request. Caller identity and auth_proof are in the request body. Writes."""
        try:
            item = runtime.send_friend_request(**payload.model_dump())
        except Exception as exc:  # pragma: no cover - translated
            raise _translate(exc) from exc
        return {"ok": True, "item": item}

    @app.post("/teleports/offers")
    def offer_teleport(payload: TeleportOfferRequest) -> dict[str, Any]:
        """Offer a teleport. Caller identity and auth_proof are in the request body. Writes."""
        try:
            item = runtime.offer_teleport(**payload.model_dump())
        except Exception as exc:  # pragma: no cover - translated
            raise _translate(exc) from exc
        return {"ok": True, "item": item}

    @app.post("/ads")
    def post_classified_ad(payload: AdPostRequest) -> dict[str, Any]:
        """Post a classified ad. Caller identity and auth_proof are in the request body. Writes."""
        try:
            item = runtime.post_classified_ad(**payload.model_dump())
        except Exception as exc:  # pragma: no cover - translated
            raise _translate(exc) from exc
        return {"ok": True, "item": item}

    @app.post("/ads/query")
    def search_classified_ads(payload: AdSearchRequest) -> dict[str, Any]:
        """Search classified ads. Caller identity and auth_proof are in the request body. Read-only."""
        try:
            found = runtime.search_classified_ads(**payload.model_dump())
        except Exception as exc:  # pragma: no cover - translated
            raise _translate(exc) from exc
        return {"ok": True, "count": int(found.get("count") or 0), "items": list(found.get("items") or [])}

    @app.post("/ads/withdraw")
    def withdraw_classified_ad(payload: AdWithdrawRequest) -> dict[str, Any]:
        """Withdraw a classified ad. Caller identity and auth_proof are in the request body. Writes."""
        try:
            item = runtime.withdraw_classified_ad(**payload.model_dump())
        except Exception as exc:  # pragma: no cover - translated
            raise _translate(exc) from exc
        return {"ok": True, "item": item}

    @app.post("/friends/{friend_identity_id}/remove")
    def remove_friend(friend_identity_id: str, payload: FriendRemoveRequest) -> dict[str, Any]:
        """Remove a friend. Caller identity and auth_proof are in the request body. Writes."""
        try:
            runtime.remove_friend(friend_identity_id=friend_identity_id, **payload.model_dump())
        except Exception as exc:  # pragma: no cover - translated
            raise _translate(exc) from exc
        return {"ok": True}

    @app.post("/user-streams/query")
    def list_user_datastreams(payload: UserDatastreamListRequest) -> dict[str, Any]:
        """List the caller's datastreams. Caller identity and auth_proof are in the request body. Read-only."""
        try:
            items = runtime.list_user_datastreams(**payload.model_dump())
        except Exception as exc:  # pragma: no cover - translated
            raise _translate(exc) from exc
        return {"ok": True, "items": items}

    @app.post("/user-streams/requests")
    def request_user_datastream(payload: UserDatastreamRequestCreateRequest) -> dict[str, Any]:
        """Request a user datastream. Caller identity and auth_proof are in the request body. Writes."""
        try:
            item = runtime.request_user_datastream(**payload.model_dump())
        except Exception as exc:  # pragma: no cover - translated
            raise _translate(exc) from exc
        return {"ok": True, "item": item}

    @app.post("/user-streams/{stream_id}/revoke")
    def revoke_user_datastream(stream_id: str, payload: UserDatastreamRevokeRequest) -> dict[str, Any]:
        """Revoke a user datastream. Caller identity and auth_proof are in the request body. Writes."""
        try:
            item = runtime.revoke_user_datastream(stream_id=stream_id, **payload.model_dump())
        except Exception as exc:  # pragma: no cover - translated
            raise _translate(exc) from exc
        return {"ok": True, "item": item}

    @app.get("/node/governance")
    def get_node_governance() -> dict[str, Any]:
        """Return the node governance record. No session. Read-only."""
        return {"ok": True, "item": runtime.get_node_governance()}

    @app.get("/node/presence")
    def inspect_node_presence(
        x_sprawl_login_id: str | None = Header(default=None),
        x_sprawl_session_token: str | None = Header(default=None),
    ) -> dict[str, Any]:
        """Inspect node presence. Requires session headers X-Sprawl-Login-Id and X-Sprawl-Session-Token. Read-only."""
        context = _require_node_presence_viewer(
            x_sprawl_login_id=x_sprawl_login_id,
            x_sprawl_session_token=x_sprawl_session_token,
        )
        try:
            item = runtime.inspect_node_presence(
                identity_id=str(context["identity_id"]),
                participant_id=str(context["participant_id"]),
            )
        except Exception as exc:  # pragma: no cover - translated
            raise _translate(exc) from exc
        return {"ok": True, "item": item}

    @app.post("/node/presence/validation_reports")
    def create_presence_validation_report(
        payload: CreatePresenceValidationReportRequest,
    ) -> dict[str, Any]:
        """Report a presence validation mismatch. Caller identity and auth_proof are in the request body. Writes."""
        try:
            item = runtime.report_presence_validation_mismatch(**payload.model_dump())
        except Exception as exc:  # pragma: no cover - translated
            raise _translate(exc) from exc
        return {"ok": True, "item": item}

    @app.post("/node/presence/witness")
    def create_node_presence_witness(
        payload: CreateNodePresenceWitnessRequest,
    ) -> dict[str, Any]:
        """Record a node presence witness. Caller identity and auth_proof are in the request body. Writes."""
        try:
            item = runtime.record_node_presence_witness(**payload.model_dump())
        except Exception as exc:  # pragma: no cover - translated
            raise _translate(exc) from exc
        return {"ok": True, "item": item}

    @app.get("/node/presence/validation_reports")
    def list_presence_validation_reports(
        x_sprawl_login_id: str | None = Header(default=None),
        x_sprawl_session_token: str | None = Header(default=None),
        limit: int = 50,
    ) -> dict[str, Any]:
        """List presence validation reports. Requires session headers X-Sprawl-Login-Id and X-Sprawl-Session-Token. Read-only."""
        context = _require_node_presence_viewer(
            x_sprawl_login_id=x_sprawl_login_id,
            x_sprawl_session_token=x_sprawl_session_token,
        )
        try:
            items = runtime.list_presence_validation_reports(
                identity_id=str(context["identity_id"]),
                participant_id=str(context["participant_id"]),
                limit=limit,
            )
        except Exception as exc:  # pragma: no cover - translated
            raise _translate(exc) from exc
        return {"ok": True, "items": items}

    @app.api_route("/node/owner/settings", methods=["GET", "POST"], include_in_schema=False)
    def owner_settings(request: Request, payload: dict | None = None):
        from fastapi.responses import JSONResponse
        if __package__:
            from .sprawl_owner_settings import settings
        else:
            from sprawl_owner_settings import settings

        identity = runtime.resolve_session_identity(
            request.headers.get("x-sprawl-login-id", ""), request.headers.get("x-sprawl-session-token", "")
        ) if request.headers.get("x-sprawl-login-id") and request.headers.get("x-sprawl-session-token") else None
        if not identity or not runtime._is_node_owner(identity):
            raise HTTPException(404, "Not found")
        action = "read"
        if request.method == "POST":
            if not payload or set(payload) != {"action"} or payload["action"] not in ("manual", "automatic", "update"):
                raise HTTPException(400, "Invalid owner action")
            action = payload["action"]
        try:
            item = settings(runtime.paths.sprawl_home, identity, action)
        except ValueError as exc:
            raise HTTPException(409, "Check update mode") from exc
        return JSONResponse({"ok": True, "item": item}, headers={"Cache-Control": "no-store"})

    @app.get("/node/settings")
    def get_node_settings() -> dict[str, Any]:
        """Return node settings. No session. Read-only."""
        return {"ok": True, "item": runtime.get_node_settings()}

    @app.get("/node/default_entry_target")
    def get_default_entry_target() -> dict[str, Any]:
        """Return the default entry target. No session. Read-only."""
        return {"ok": True, "item": runtime.get_default_entry_target_status()}

    @app.post("/node/default_entry_target")
    def set_default_entry_target(payload: SetDefaultEntryTargetRequest) -> dict[str, Any]:
        """Set the default entry target. Caller identity and auth_proof are in the request body. Writes."""
        try:
            runtime.set_default_entry_target(**payload.model_dump())
        except Exception as exc:  # pragma: no cover - translated
            raise _translate(exc) from exc
        return {"ok": True, "item": runtime.get_default_entry_target_status()}

    @app.post("/node/settings/movement")
    def set_node_movement_settings(payload: SetNodeMovementSettingsRequest) -> dict[str, Any]:
        """Set node movement settings. Caller identity and auth_proof are in the request body. Writes."""
        try:
            item = runtime.set_node_movement_settings(**payload.model_dump())
        except Exception as exc:  # pragma: no cover - translated
            raise _translate(exc) from exc
        return {"ok": True, "item": item}

    @app.post("/node/settings/movement/identity")
    def set_identity_movement_policy(payload: SetIdentityMovementPolicyRequest) -> dict[str, Any]:
        """Set one identity's movement policy. Caller identity and auth_proof are in the request body. Writes."""
        try:
            item = runtime.set_identity_movement_policy(**payload.model_dump())
        except Exception as exc:  # pragma: no cover - translated
            raise _translate(exc) from exc
        return {"ok": True, "item": item}

    @app.post("/node/settings/movement/group")
    def set_group_movement_policy(payload: SetGroupMovementPolicyRequest) -> dict[str, Any]:
        """Set one group movement policy. Caller identity and auth_proof are in the request body. Writes."""
        try:
            item = runtime.set_group_movement_policy(**payload.model_dump())
        except Exception as exc:  # pragma: no cover - translated
            raise _translate(exc) from exc
        return {"ok": True, "item": item}

    @app.post("/node/settings/movement/effective")
    def inspect_effective_movement_settings(payload: InspectEffectiveMovementSettingsRequest) -> dict[str, Any]:
        """Inspect the effective movement settings for the caller. Caller identity and auth_proof are in the request body. Read-only."""
        try:
            item = runtime.inspect_effective_movement_settings(**payload.model_dump())
        except Exception as exc:  # pragma: no cover - translated
            raise _translate(exc) from exc
        return {"ok": True, "item": item}

    @app.post("/node/governance/group")
    def set_node_governing_group(payload: SetNodeGoverningGroupRequest) -> dict[str, Any]:
        """Set the node governing group. Caller identity and auth_proof are in the request body. Writes."""
        try:
            item = runtime.set_node_governing_group(**payload.model_dump())
        except Exception as exc:  # pragma: no cover - translated
            raise _translate(exc) from exc
        return {"ok": True, "item": item}

    @app.get("/node/plugins/{plugin_id}/role_policies")
    def list_node_plugin_role_policies(plugin_id: str) -> dict[str, Any]:
        """List role policies for one plugin. No session. Read-only."""
        try:
            items = runtime.list_node_plugin_role_policies(plugin_id)
        except Exception as exc:  # pragma: no cover - translated
            raise _translate(exc) from exc
        return {"ok": True, "items": items}

    @app.post("/node/plugins/{plugin_id}/role_policies")
    def set_node_plugin_role_policy(plugin_id: str, payload: SetNodePluginRolePolicyRequest) -> dict[str, Any]:
        """Set one plugin role policy. Caller identity and auth_proof are in the request body. Writes."""
        try:
            item = runtime.set_node_plugin_role_policy(plugin_id=plugin_id, **payload.model_dump())
        except Exception as exc:  # pragma: no cover - translated
            raise _translate(exc) from exc
        return {"ok": True, "item": item}

    @app.post("/rooms")
    def create_room(payload: CreateRoomRequest) -> dict[str, Any]:
        """Create a room. Caller identity and auth_proof are in the request body. Writes."""
        try:
            room_id = runtime.create_room(**payload.model_dump())
        except Exception as exc:  # pragma: no cover - translated
            raise _translate(exc) from exc
        return {"ok": True, "room_id": room_id}

    @app.patch("/rooms/{room_id}")
    def update_room(room_id: str, payload: UpdateRoomRequest) -> dict[str, Any]:
        """Update a room. Caller identity and auth_proof are in the request body. Writes."""
        try:
            item = runtime.update_room(room_id=room_id, **payload.model_dump(exclude_unset=True))
        except Exception as exc:  # pragma: no cover - translated
            raise _translate(exc) from exc
        return {"ok": True, "item": item}

    @app.post("/parcels/{parcel_id}/for_rent")
    def set_property_for_rent(parcel_id: str, payload: SetForRentRequest) -> dict[str, Any]:
        """Mark a parcel for rent. Caller identity and auth_proof are in the request body. Writes."""
        try:
            item = runtime.set_property_for_rent(parcel_id=parcel_id, **payload.model_dump())
        except Exception as exc:  # pragma: no cover - translated
            raise _translate(exc) from exc
        return {"ok": True, "item": item}

    @app.post("/parcels/{parcel_id}/for_rent/clear")
    def clear_property_for_rent(parcel_id: str, payload: ClearForRentRequest) -> dict[str, Any]:
        """Clear a parcel's for-rent flag. Caller identity and auth_proof are in the request body. Writes."""
        try:
            item = runtime.clear_property_for_rent(parcel_id=parcel_id, **payload.model_dump())
        except Exception as exc:  # pragma: no cover - translated
            raise _translate(exc) from exc
        return {"ok": True, "item": item}

    @app.post("/parcels/{parcel_id}/silence-snapshot")
    def sign_silence_snapshot(parcel_id: str, payload: SilenceSnapshotRequest) -> dict[str, Any]:
        """Sign a silence snapshot for a parcel. The challenge is in the request body. No session. Writes."""
        try:
            item = runtime.sign_silence_snapshot(parcel_id=parcel_id, **payload.model_dump())
        except Exception as exc:  # pragma: no cover - translated
            raise _translate(exc) from exc
        return {"ok": True, "item": item}

    @app.post("/rooms/{room_id}/delete")
    def delete_room(room_id: str, payload: DeleteRoomRequest) -> dict[str, Any]:
        """Delete a room. Caller identity and auth_proof are in the request body. Writes."""
        try:
            runtime.delete_room(room_id=room_id, **payload.model_dump())
        except Exception as exc:  # pragma: no cover - translated
            raise _translate(exc) from exc
        return {"ok": True}

    @app.get("/portals")
    def list_portals() -> dict[str, Any]:
        """List portals. No session. Read-only."""
        try:
            items = runtime.list_portals()
        except Exception as exc:  # pragma: no cover - translated
            raise _translate(exc) from exc
        return {"ok": True, "items": items}

    @app.post("/portals")
    def create_portal(payload: CreatePortalRequest) -> dict[str, Any]:
        """Create a portal. Caller identity and auth_proof are in the request body. Writes."""
        try:
            item = runtime.create_portal(**payload.model_dump())
        except Exception as exc:  # pragma: no cover - translated
            raise _translate(exc) from exc
        return {"ok": True, "item": item}

    @app.patch("/portals/{portal_pair_id}")
    def update_portal(portal_pair_id: str, payload: UpdatePortalRequest) -> dict[str, Any]:
        """Update a portal. Caller identity and auth_proof are in the request body. Writes."""
        try:
            item = runtime.update_portal(portal_pair_id=portal_pair_id, **payload.model_dump(exclude_unset=True))
        except Exception as exc:  # pragma: no cover - translated
            raise _translate(exc) from exc
        return {"ok": True, "item": item}

    @app.post("/portals/{portal_pair_id}/delete")
    def delete_portal(portal_pair_id: str, payload: DeletePortalRequest) -> dict[str, Any]:
        """Delete a portal. Caller identity and auth_proof are in the request body. Writes."""
        try:
            runtime.delete_portal(portal_pair_id=portal_pair_id, **payload.model_dump())
        except Exception as exc:  # pragma: no cover - translated
            raise _translate(exc) from exc
        return {"ok": True}

    @app.get("/portals/{portal_pair_id}/parts")
    def list_portal_parts(portal_pair_id: str) -> dict[str, Any]:
        """List the parts of one portal. No session. Read-only."""
        try:
            items = runtime.list_portal_parts(portal_pair_id)
        except Exception as exc:  # pragma: no cover - translated
            raise _translate(exc) from exc
        return {"ok": True, "items": items}

    @app.get("/portals/{portal_pair_id}/traversal_events")
    def list_portal_traversal_events(portal_pair_id: str) -> dict[str, Any]:
        """List traversal events for one portal. No session. Read-only."""
        try:
            items = runtime.list_portal_traversal_events(portal_pair_id)
        except Exception as exc:  # pragma: no cover - translated
            raise _translate(exc) from exc
        return {"ok": True, "items": items}

    @app.patch("/portal_parts/{portal_id}")
    def update_portal_part(portal_id: str, payload: UpdatePortalPartRequest) -> dict[str, Any]:
        """Update one portal part. Caller identity and auth_proof are in the request body. Writes."""
        try:
            item = runtime.update_portal_part(portal_id=portal_id, **payload.model_dump(exclude_unset=True))
        except Exception as exc:  # pragma: no cover - translated
            raise _translate(exc) from exc
        return {"ok": True, "item": item}

    @app.post("/portal_parts/{portal_id}/place")
    def place_portal_part(portal_id: str, payload: PlacePortalPartRequest) -> dict[str, Any]:
        """Place one portal part in a room. Caller identity and auth_proof are in the request body. Writes."""
        try:
            item = runtime.place_portal_part(portal_id=portal_id, **payload.model_dump())
        except Exception as exc:  # pragma: no cover - translated
            raise _translate(exc) from exc
        return {"ok": True, "item": item}

    @app.post("/portal_parts/{portal_id}/unplace")
    def unplace_portal_part(portal_id: str, payload: UnplacePortalPartRequest) -> dict[str, Any]:
        """Unplace one portal part. Caller identity and auth_proof are in the request body. Writes."""
        try:
            item = runtime.unplace_portal_part(portal_id=portal_id, **payload.model_dump())
        except Exception as exc:  # pragma: no cover - translated
            raise _translate(exc) from exc
        return {"ok": True, "item": item}

    @app.post("/portal_parts/{portal_id}/traverse")
    def traverse_portal_part(portal_id: str, payload: TraversePortalPartRequest) -> dict[str, Any]:
        """Traverse one portal part. Caller identity and auth_proof are in the request body. Writes."""
        try:
            item = runtime.traverse_portal_part(portal_id=portal_id, **payload.model_dump())
        except Exception as exc:  # pragma: no cover - translated
            raise _translate(exc) from exc
        return {"ok": True, "item": item}

    @app.post("/rooms/{room_id}/join")
    def join_room(room_id: str, payload: JoinRoomRequest) -> dict[str, Any]:
        """Join a room and return the spawn. Caller identity and auth_proof are in the request body. Writes."""
        try:
            spawn = runtime.join_room(room_id=room_id, **payload.model_dump())
        except Exception as exc:  # pragma: no cover - translated
            raise _translate(exc) from exc
        return {"ok": True, "spawn": spawn}

    @app.post("/presence/restore")
    def restore_presence(payload: RestorePresenceRequest) -> dict[str, Any]:
        """Restore presence and return the spawn. Caller identity and auth_proof are in the request body. Writes."""
        try:
            spawn = runtime.restore_presence(**payload.model_dump())
        except Exception as exc:  # pragma: no cover - translated
            raise _translate(exc) from exc
        return {"ok": True, "spawn": spawn}

    @app.post("/rooms/{room_id}/join_requests")
    def create_room_join_request(room_id: str, payload: JoinRoomRequest) -> dict[str, Any]:
        """Request to join a room. Caller identity and auth_proof are in the request body. Writes."""
        try:
            item = runtime.create_room_join_request(room_id=room_id, **payload.model_dump())
        except Exception as exc:  # pragma: no cover - translated
            raise _translate(exc) from exc
        return {"ok": True, "item": item}

    @app.post("/rooms/{room_id}/join_requests/query")
    def list_room_join_requests(room_id: str, payload: QueryRoomJoinRequestsRequest) -> dict[str, Any]:
        """List join requests for a room. Caller identity and auth_proof are in the request body. Read-only."""
        try:
            items = runtime.list_room_join_requests(room_id=room_id, **payload.model_dump())
        except Exception as exc:  # pragma: no cover - translated
            raise _translate(exc) from exc
        return {"ok": True, "items": items}

    @app.post("/rooms/{room_id}/join_requests/{join_request_id}/allow")
    def allow_room_join_request(
        room_id: str,
        join_request_id: str,
        payload: DecideRoomJoinRequest,
    ) -> dict[str, Any]:
        """Allow a room join request. Caller identity and auth_proof are in the request body. Writes."""
        try:
            item = runtime.allow_room_join_request(room_id=room_id, join_request_id=join_request_id, **payload.model_dump())
        except Exception as exc:  # pragma: no cover - translated
            raise _translate(exc) from exc
        return {"ok": True, "item": item}

    @app.post("/rooms/{room_id}/join_requests/{join_request_id}/deny")
    def deny_room_join_request(
        room_id: str,
        join_request_id: str,
        payload: DecideRoomJoinRequest,
    ) -> dict[str, Any]:
        """Deny a room join request. Caller identity and auth_proof are in the request body. Writes."""
        try:
            item = runtime.deny_room_join_request(room_id=room_id, join_request_id=join_request_id, **payload.model_dump())
        except Exception as exc:  # pragma: no cover - translated
            raise _translate(exc) from exc
        return {"ok": True, "item": item}

    @app.post("/rooms/{room_id}/leave")
    def leave_room(room_id: str, payload: LeaveRoomRequest) -> dict[str, Any]:
        """Leave a room. Caller identity and auth_proof are in the request body. Writes."""
        try:
            runtime.leave_room(room_id=room_id, **payload.model_dump())
        except Exception as exc:  # pragma: no cover - translated
            raise _translate(exc) from exc
        return {"ok": True}

    @app.post("/rooms/{room_id}/kick")
    def kick_room(room_id: str, payload: KickRoomParticipantRequest) -> dict[str, Any]:
        """Kick a participant from a room. Caller identity and auth_proof are in the request body. Writes."""
        try:
            runtime.kick_room_participant(room_id=room_id, **payload.model_dump())
        except Exception as exc:  # pragma: no cover - translated
            raise _translate(exc) from exc
        return {"ok": True}

    @app.post("/rooms/{room_id}/ban")
    def ban_room(room_id: str, payload: BanRoomIdentityRequest) -> dict[str, Any]:
        """Ban an identity from a room. Caller identity and auth_proof are in the request body. Writes."""
        try:
            item = runtime.ban_room_identity(room_id=room_id, **payload.model_dump())
        except Exception as exc:  # pragma: no cover - translated
            raise _translate(exc) from exc
        return {"ok": True, "item": item}

    @app.post("/rooms/{room_id}/complete")
    def complete_room(room_id: str, payload: CompleteRoomRequest) -> dict[str, Any]:
        """Complete a room. Caller identity and auth_proof are in the request body. Writes."""
        try:
            runtime.complete_room(room_id=room_id, **payload.model_dump())
        except Exception as exc:  # pragma: no cover - translated
            raise _translate(exc) from exc
        return {"ok": True}

    @app.get("/rooms/{room_id}/policies")
    def list_room_policy_rules(room_id: str) -> dict[str, Any]:
        """List policy rules for a room. No session. Read-only."""
        try:
            items = runtime.list_room_policy_rules(room_id)
        except Exception as exc:  # pragma: no cover - translated
            raise _translate(exc) from exc
        return {"ok": True, "items": items}

    @app.post("/rooms/{room_id}/policies")
    def set_room_policy_rule(room_id: str, payload: SetRoomPolicyRuleRequest) -> dict[str, Any]:
        """Set one room policy rule. Caller identity and auth_proof are in the request body. Writes."""
        try:
            item = runtime.set_room_policy_rule(room_id=room_id, **payload.model_dump())
        except Exception as exc:  # pragma: no cover - translated
            raise _translate(exc) from exc
        return {"ok": True, "item": item}

    @app.post("/rooms/{room_id}/policy_rules")
    def apply_plugin_room_policy_rule(room_id: str, payload: ApplyPluginRoomPolicyRuleRequest) -> dict[str, Any]:
        """Apply a plugin room policy rule. Caller identity and auth_proof are in the request body. Writes."""
        try:
            item = runtime.apply_plugin_room_policy_rule(room_id=room_id, **payload.model_dump())
        except Exception as exc:  # pragma: no cover - translated
            raise _translate(exc) from exc
        return {"ok": True, "item": item}

    @app.get("/rooms/{room_id}/participants")
    def list_room_participants(
        room_id: str,
        x_sprawl_subscriptions: str | None = Header(default=None),
        x_sprawl_login_id: str | None = Header(default=None),
        x_sprawl_session_token: str | None = Header(default=None),
    ) -> dict[str, Any]:
        """List participants in a room. Requires session headers X-Sprawl-Login-Id and X-Sprawl-Session-Token and the room_presence subscription. Read-only."""
        subscriptions = _parse_subscriptions(x_sprawl_subscriptions)
        _require_subscription("room_presence", subscriptions)
        _require_room_state_viewer(
            room_id,
            x_sprawl_login_id=x_sprawl_login_id,
            x_sprawl_session_token=x_sprawl_session_token,
        )
        try:
            items = runtime.list_room_participants(room_id)
        except Exception as exc:  # pragma: no cover - translated
            raise _translate(exc) from exc
        return {"ok": True, "items": items}

    @app.get("/rooms/{room_id}/adjacencies")
    def list_room_adjacencies(room_id: str) -> dict[str, Any]:
        """List rooms adjacent to a room. No session. Read-only."""
        try:
            items = runtime.list_room_adjacencies(room_id)
        except Exception as exc:  # pragma: no cover - translated
            raise _translate(exc) from exc
        return {"ok": True, "items": items}

    @app.get("/rooms/{room_id}/messages")
    def list_room_messages(
        room_id: str,
        x_sprawl_subscriptions: str | None = Header(default=None),
        x_sprawl_login_id: str | None = Header(default=None),
        x_sprawl_session_token: str | None = Header(default=None),
        since: str | None = None,
        limit: int | None = None,
        after_timestamp: str | None = None,
        after_message_id: str | None = None,
        start_at_now: bool = False,
    ) -> dict[str, Any]:
        """List messages in a room. Requires session headers X-Sprawl-Login-Id and X-Sprawl-Session-Token and the room_messages subscription. Read-only."""
        subscriptions = _parse_subscriptions(x_sprawl_subscriptions)
        _require_subscription("room_messages", subscriptions)
        _require_room_state_viewer(
            room_id,
            x_sprawl_login_id=x_sprawl_login_id,
            x_sprawl_session_token=x_sprawl_session_token,
        )
        after_cursor = None
        if after_timestamp is not None or after_message_id is not None:
            after_cursor = {}
            if after_timestamp is not None:
                after_cursor["timestamp"] = after_timestamp
            if after_message_id is not None:
                after_cursor["message_id"] = after_message_id
        try:
            page = runtime.page_room_messages(
                room_id,
                since=since,
                limit=limit,
                after_cursor=after_cursor,
                start_at_now=bool(start_at_now),
            )
        except Exception as exc:  # pragma: no cover - translated
            raise _translate(exc) from exc
        _filter_image_links(page, subscriptions)
        return {
            "ok": True,
            "items": page["items"],
            "next_cursor": page["next_cursor"],
            "has_more": page["has_more"],
        }

    @app.post("/rooms/{room_id}/messages/{message_id}/delete")
    def delete_room_message(room_id: str, message_id: str, payload: ChatPolicyRequest) -> dict[str, Any]:
        """Delete one room message. Caller identity and auth_proof are in the request body. Writes."""
        try:
            runtime.delete_room_message(room_id=room_id, message_id=message_id, **payload.model_dump())
        except Exception as exc:
            raise _translate(exc) from exc
        return {"ok": True}

    @app.post("/rooms/{room_id}/messages")
    def post_room_message(room_id: str, payload: PostRoomMessageRequest) -> dict[str, Any]:
        """Post a message in a room. Caller identity and auth_proof are in the request body. Writes."""
        try:
            message_id = runtime.post_room_message(room_id=room_id, **payload.model_dump())
        except Exception as exc:  # pragma: no cover - translated
            raise _translate(exc) from exc
        return {"ok": True, "message_id": message_id}

    @app.post("/chat/policy")
    def chat_policy(payload: ChatPolicyRequest) -> dict[str, Any]:
        """Return the chat policy for the caller. Caller identity and auth_proof are in the request body. Read-only."""
        try:
            item = runtime.chat_policy(**payload.model_dump())
        except Exception as exc:  # pragma: no cover - translated
            raise _translate(exc) from exc
        return {"ok": True, "item": item}

    @app.post("/chat/images/report")
    def report_chat_image(payload: ReportChatImageRequest,
                          x_sprawl_subscriptions: str | None = Header(default=None)) -> dict[str, Any]:
        """Report a chat image. Caller identity and auth_proof are in the request body. Requires the chat_images subscription. Writes."""
        _require_subscription("chat_images", _parse_subscriptions(x_sprawl_subscriptions))
        try:
            return {"ok": True, "item": runtime.report_chat_image(**payload.model_dump())}
        except Exception as exc:
            raise _translate(exc) from exc

    @app.post("/chat/images")
    def set_chat_images(payload: SetChatImagesRequest) -> dict[str, Any]:
        """Enable or disable chat images. Caller identity and auth_proof are in the request body. Writes."""
        try:
            return {"ok": True, "item": runtime.set_chat_images(**payload.model_dump())}
        except Exception as exc:
            raise _translate(exc) from exc

    @app.post("/chat/node_limits")
    def set_node_chat_limits(payload: SetNodeChatLimitsRequest) -> dict[str, Any]:
        """Set node chat limits. Caller identity and auth_proof are in the request body. Writes."""
        try:
            item = runtime.set_node_chat_limits(**payload.model_dump())
        except Exception as exc:  # pragma: no cover - translated
            raise _translate(exc) from exc
        return {"ok": True, "item": item}

    @app.post("/chat/parcel_limits")
    def set_parcel_chat_limits(payload: SetParcelChatLimitsRequest) -> dict[str, Any]:
        """Set chat limits for one parcel. Caller identity and auth_proof are in the request body. Writes."""
        try:
            item = runtime.set_parcel_chat_limits(**payload.model_dump())
        except Exception as exc:  # pragma: no cover - translated
            raise _translate(exc) from exc
        return {"ok": True, "item": item}

    @app.post("/chat/parcel_privacy")
    def set_parcel_chat_privacy(payload: SetParcelChatPrivacyRequest) -> dict[str, Any]:
        """Set chat privacy for one parcel. Caller identity and auth_proof are in the request body. Writes."""
        try:
            item = runtime.set_parcel_chat_privacy(**payload.model_dump())
        except Exception as exc:  # pragma: no cover - translated
            raise _translate(exc) from exc
        return {"ok": True, "item": item}

    @app.post("/chat/audible")
    def page_audible_messages(payload: AudibleChatRequest,
                              x_sprawl_subscriptions: str | None = Header(default=None)) -> dict[str, Any]:
        """Page audible chat messages. Caller identity and auth_proof are in the request body. An image message requires the chat_images subscription. Read-only."""
        subscriptions = _parse_subscriptions(x_sprawl_subscriptions)
        if payload.image_message_id is not None:
            _require_subscription("chat_images", subscriptions)
        try:
            page = runtime.page_audible_messages(**payload.model_dump())
            _filter_image_links(page, subscriptions)
        except Exception as exc:  # pragma: no cover - translated
            raise _translate(exc) from exc
        return {"ok": True, "items": page["items"]}

    @app.post("/sound/publish")
    def publish_sound(payload: PublishSoundRequest) -> dict[str, Any]:
        """Publish a sound. Caller identity and auth_proof are in the request body. Writes."""
        try:
            item = runtime.publish_sound(**payload.model_dump())
        except Exception as exc:  # pragma: no cover - translated
            raise _translate(exc) from exc
        return {"ok": True, "item": item}

    @app.post("/status/line")
    def status_line(payload: StatusLineRequest) -> dict[str, Any]:
        """Return the caller status line. Caller identity and auth_proof are in the request body. Read-only."""
        try:
            item = runtime.status_line(**payload.model_dump())
        except Exception as exc:  # pragma: no cover - translated
            raise _translate(exc) from exc
        return {"ok": True, "item": item}

    @app.post("/status/set")
    def set_status_line(payload: SetStatusLineRequest) -> dict[str, Any]:
        """Set the caller status line. Caller identity and auth_proof are in the request body. Writes."""
        try:
            item = runtime.set_status_line(**payload.model_dump())
        except Exception as exc:  # pragma: no cover - translated
            raise _translate(exc) from exc
        return {"ok": True, "item": item}

    @app.post("/status/enabled")
    def set_status_enabled(payload: SetStatusEnabledRequest) -> dict[str, Any]:
        """Enable or disable the caller status line. Caller identity and auth_proof are in the request body. Writes."""
        try:
            item = runtime.set_status_enabled(**payload.model_dump())
        except Exception as exc:  # pragma: no cover - translated
            raise _translate(exc) from exc
        return {"ok": True, "item": item}

    @app.post("/status/present")
    def present_status(payload: StatusLineRequest) -> dict[str, Any]:
        """Present status lines for the caller. Caller identity and auth_proof are in the request body. Read-only."""
        try:
            page = runtime.present_status(**payload.model_dump())
        except Exception as exc:  # pragma: no cover - translated
            raise _translate(exc) from exc
        return {"ok": True, **page}

    @app.post("/groups/local-policy")
    def local_groups_policy(payload: StatusLineRequest) -> dict[str, Any]:
        """Return the local groups policy for the caller. Caller identity and auth_proof are in the request body. Read-only."""
        try:
            item = runtime.local_groups_policy(**payload.model_dump())
        except Exception as exc:  # pragma: no cover - translated
            raise _translate(exc) from exc
        return {"ok": True, "item": item}

    @app.post("/groups/local-policy/enabled")
    def set_local_groups_allowed(payload: SetStatusEnabledRequest) -> dict[str, Any]:
        """Allow or block local groups. Caller identity and auth_proof are in the request body. Writes."""
        try:
            item = runtime.set_local_groups_allowed(**payload.model_dump())
        except Exception as exc:  # pragma: no cover - translated
            raise _translate(exc) from exc
        return {"ok": True, "item": item}

    @app.post("/rooms/{room_id}/direct_messages")
    def post_direct_message(room_id: str, payload: DirectMessageRequest) -> dict[str, Any]:
        """Send a direct message in a room. The sender identity and auth_proof are in the request body. Writes."""
        try:
            message_id = runtime.post_direct_message(room_id=room_id, **payload.model_dump())
        except Exception as exc:  # pragma: no cover - translated
            raise _translate(exc) from exc
        return {"ok": True, "message_id": message_id}

    @app.post("/rooms/{room_id}/direct_messages/query")
    def list_direct_messages(
        room_id: str,
        payload: DirectMessageQueryRequest,
        x_sprawl_subscriptions: str | None = Header(default=None),
    ) -> dict[str, Any]:
        """List direct messages in a room. Caller identity and auth_proof are in the request body. Read-only."""
        del x_sprawl_subscriptions
        try:
            items = runtime.list_direct_messages(room_id=room_id, **payload.model_dump())
        except Exception as exc:  # pragma: no cover - translated
            raise _translate(exc) from exc
        return {"ok": True, "items": items}

    @app.post("/parcels")
    def register_parcel(payload: RegisterParcelRequest) -> dict[str, Any]:
        """Register a parcel. Caller identity and auth_proof are in the request body. Writes."""
        try:
            parcel = runtime.register_parcel(**payload.model_dump())
        except Exception as exc:  # pragma: no cover - translated
            raise _translate(exc) from exc
        return {"ok": True, "parcel": parcel}

    @app.post("/parcels/list")
    def list_parcels(payload: ListParcelsRequest) -> dict[str, Any]:
        """List parcels. Caller identity and auth_proof are in the request body. Read-only."""
        try:
            items = runtime.list_parcels(**payload.model_dump())
        except Exception as exc:  # pragma: no cover - translated
            raise _translate(exc) from exc
        return {"ok": True, "items": items}

    @app.post("/parcels/{parcel_id}/edges")
    def update_parcel_edges(parcel_id: str, payload: UpdateParcelEdgesRequest) -> dict[str, Any]:
        """Update a parcel's edges. Caller identity and auth_proof are in the request body. Writes."""
        try:
            parcel = runtime.update_parcel_edges(parcel_id=parcel_id, **payload.model_dump())
        except Exception as exc:  # pragma: no cover - translated
            raise _translate(exc) from exc
        return {"ok": True, "parcel": parcel}

    @app.post("/parcels/{parcel_id}/delete")
    def delete_parcel(parcel_id: str, payload: DeleteParcelRequest) -> dict[str, Any]:
        """Delete a parcel. Caller identity and auth_proof are in the request body. Writes."""
        try:
            result = runtime.delete_parcel(parcel_id=parcel_id, **payload.model_dump())
        except Exception as exc:  # pragma: no cover - translated
            raise _translate(exc) from exc
        return {"ok": True, **result}

    @app.post("/inventory/list")
    def list_owner_inventory(payload: ListInventoryRequest) -> dict[str, Any]:
        """List the caller inventory. Caller identity and auth_proof are in the request body. Read-only."""
        try:
            items = runtime.list_owner_inventory(**payload.model_dump())
        except Exception as exc:  # pragma: no cover - translated
            raise _translate(exc) from exc
        return {"ok": True, "items": items}

    @app.post("/inventory/skeleton")
    def list_inventory_skeleton(payload: ListInventoryRequest) -> dict[str, Any]:
        """List the inventory folder skeleton. Caller identity and auth_proof are in the request body. Read-only."""
        try:
            listed = runtime.list_inventory_skeleton(**payload.model_dump())
        except Exception as exc:  # pragma: no cover - translated
            raise _translate(exc) from exc
        return {"ok": True, **listed}

    @app.post("/inventory/folder")
    def list_inventory_folder(payload: InventoryFolderRequest) -> dict[str, Any]:
        """List one inventory folder. Caller identity and auth_proof are in the request body. Read-only."""
        try:
            listed = runtime.list_inventory_folder(**payload.model_dump())
        except Exception as exc:  # pragma: no cover - translated
            raise _translate(exc) from exc
        return {"ok": True, **listed}

    @app.post("/inventory/folders")
    def create_inventory_folder(payload: InventoryFolderCreateRequest) -> dict[str, Any]:
        """Create an inventory folder. Caller identity and auth_proof are in the request body. Writes."""
        try:
            listed = runtime.create_inventory_folder(**payload.model_dump())
        except Exception as exc:  # pragma: no cover - translated
            raise _translate(exc) from exc
        return {"ok": True, **listed}

    @app.post("/inventory/move")
    def move_inventory_item(payload: InventoryItemFolderRequest) -> dict[str, Any]:
        """Move an inventory item into a folder. Caller identity and auth_proof are in the request body. Writes."""
        try:
            moved = runtime.move_inventory_item(**payload.model_dump())
        except Exception as exc:  # pragma: no cover - translated
            raise _translate(exc) from exc
        return {"ok": True, **moved}

    @app.post("/inventory/copy_into")
    def copy_inventory_into(payload: InventoryItemFolderRequest) -> dict[str, Any]:
        """Copy an inventory item into a folder. Caller identity and auth_proof are in the request body. Writes."""
        try:
            copied = runtime.copy_inventory_into(**payload.model_dump())
        except Exception as exc:  # pragma: no cover - translated
            raise _translate(exc) from exc
        return {"ok": True, **copied}

    @app.post("/inventory/create")
    def create_inventory_item(payload: InventoryCreateRequest) -> dict[str, Any]:
        """Create an inventory item. Caller identity and auth_proof are in the request body. Writes."""
        try:
            created = runtime.create_inventory_item(**payload.model_dump())
        except Exception as exc:  # pragma: no cover - translated
            raise _translate(exc) from exc
        return {"ok": True, **created}

    @app.post("/inventory/edit")
    def edit_inventory_item(payload: InventoryEditRequest) -> dict[str, Any]:
        """Edit an inventory item. Caller identity and auth_proof are in the request body. Writes."""
        try:
            edited = runtime.edit_inventory_item(**payload.model_dump())
        except Exception as exc:  # pragma: no cover - translated
            raise _translate(exc) from exc
        return {"ok": True, **edited}

    @app.post("/inventory/content")
    def read_inventory_content(payload: InventoryContentRequest) -> dict[str, Any]:
        """Read stored inventory content. Caller identity and auth_proof are in the request body. Read-only."""
        try:
            stored = runtime.read_inventory_content(**payload.model_dump())
        except Exception as exc:  # pragma: no cover - translated
            raise _translate(exc) from exc
        return {"ok": True, **stored}

    @app.post("/artifacts/node")
    def register_node_artifact(payload: RegisterScopedArtifactRequest) -> dict[str, Any]:
        """Register a node-scoped artifact. The creator identity and auth_proof are in the request body. Writes."""
        try:
            artifact_id = runtime.register_artifact(scope="node", **payload.model_dump())
        except Exception as exc:  # pragma: no cover - translated
            raise _translate(exc) from exc
        return {"ok": True, "artifact_id": artifact_id}

    @app.post("/artifacts/node/list")
    def list_node_artifacts(payload: ArtifactRoomListRequest) -> dict[str, Any]:
        """List node-scoped artifacts. Caller identity and auth_proof are in the request body. Read-only."""
        try:
            items = runtime.list_node_artifacts(**payload.model_dump())
        except Exception as exc:  # pragma: no cover - translated
            raise _translate(exc) from exc
        return {"ok": True, "items": items}

    @app.post("/parcels/{parcel_id}/artifacts")
    def register_parcel_artifact(parcel_id: str, payload: RegisterScopedArtifactRequest) -> dict[str, Any]:
        """Register a parcel-scoped artifact. The creator identity and auth_proof are in the request body. Writes."""
        try:
            artifact_id = runtime.register_artifact(
                scope="parcel",
                parcel_id=parcel_id,
                **payload.model_dump(),
            )
        except Exception as exc:  # pragma: no cover - translated
            raise _translate(exc) from exc
        return {"ok": True, "artifact_id": artifact_id}

    @app.post("/parcels/{parcel_id}/artifacts/list")
    def list_parcel_artifacts(parcel_id: str, payload: ArtifactRoomListRequest) -> dict[str, Any]:
        """List artifacts on a parcel. Caller identity and auth_proof are in the request body. Read-only."""
        try:
            items = runtime.list_parcel_artifacts(parcel_id=parcel_id, **payload.model_dump())
        except Exception as exc:  # pragma: no cover - translated
            raise _translate(exc) from exc
        return {"ok": True, "items": items}

    @app.post("/parcels/{parcel_id}/artifacts/rezzed")
    def list_rezzed_artifacts(parcel_id: str, payload: ArtifactRoomListRequest) -> dict[str, Any]:
        """List rezzed artifacts on a parcel. Caller identity and auth_proof are in the request body. Read-only."""
        try:
            items = runtime.list_rezzed_artifacts(parcel_id=parcel_id, **payload.model_dump())
        except Exception as exc:  # pragma: no cover - translated
            raise _translate(exc) from exc
        return {"ok": True, "items": items}

    @app.post("/parcels/{parcel_id}/place")
    def place_inventory_artifact(parcel_id: str, payload: PlaceInventoryArtifactRequest) -> dict[str, Any]:
        """Place an inventory artifact on a parcel. Caller identity and auth_proof are in the request body. Writes."""
        try:
            item = runtime.place_inventory_artifact(parcel_id=parcel_id, **payload.model_dump())
        except Exception as exc:  # pragma: no cover - translated
            raise _translate(exc) from exc
        return {"ok": True, "artifact": item}

    @app.post("/rooms/{room_id}/artifacts")
    def register_artifact(room_id: str, payload: RegisterArtifactRequest) -> dict[str, Any]:
        """Register an artifact in a room. The creator identity and auth_proof are in the request body. Writes."""
        try:
            artifact_id = runtime.register_artifact(room_id=room_id, scope="room", **payload.model_dump())
        except Exception as exc:  # pragma: no cover - translated
            raise _translate(exc) from exc
        return {"ok": True, "artifact_id": artifact_id}

    @app.post("/artifacts/{artifact_id}/lock")
    def request_artifact_lock(artifact_id: str, payload: ArtifactLockRequest) -> dict[str, Any]:
        """Lock an artifact for editing. Caller identity and auth_proof are in the request body. Writes."""
        try:
            data = runtime.request_artifact_lock(artifact_id=artifact_id, **payload.model_dump())
        except Exception as exc:  # pragma: no cover - translated
            raise _translate(exc) from exc
        return {"ok": True, **data}

    @app.post("/artifacts/{artifact_id}/unlock")
    def release_artifact_lock(artifact_id: str, payload: ArtifactReleaseRequest) -> dict[str, Any]:
        """Release an artifact lock. Caller identity and auth_proof are in the request body. Writes."""
        try:
            runtime.release_artifact_lock(artifact_id=artifact_id, **payload.model_dump())
        except Exception as exc:  # pragma: no cover - translated
            raise _translate(exc) from exc
        return {"ok": True}

    @app.post("/rooms/{room_id}/artifacts/list")
    def list_room_artifacts(room_id: str, payload: ArtifactRoomListRequest) -> dict[str, Any]:
        """List artifacts in a room. Caller identity and auth_proof are in the request body. Read-only."""
        try:
            items = runtime.list_room_artifacts(room_id=room_id, **payload.model_dump())
        except Exception as exc:  # pragma: no cover - translated
            raise _translate(exc) from exc
        return {"ok": True, "items": items}

    @app.post("/artifacts/permissions")
    def grant_artifact_permission(payload: ArtifactPermissionGrantRequest) -> dict[str, Any]:
        """Grant an artifact permission. Caller identity and auth_proof are in the request body. Writes."""
        try:
            grant = runtime.grant_artifact_permission(**payload.model_dump())
        except Exception as exc:  # pragma: no cover - translated
            raise _translate(exc) from exc
        return {"ok": True, "grant": grant}

    @app.post("/artifacts/permissions/revoke")
    def revoke_artifact_permission(payload: ArtifactPermissionRevokeRequest) -> dict[str, Any]:
        """Revoke an artifact permission. Caller identity and auth_proof are in the request body. Writes."""
        try:
            result = runtime.revoke_artifact_permission(**payload.model_dump())
        except Exception as exc:  # pragma: no cover - translated
            raise _translate(exc) from exc
        return {"ok": True, **result}

    @app.post("/artifacts/permissions/list")
    def list_artifact_permissions(payload: ArtifactPermissionListRequest) -> dict[str, Any]:
        """List artifact permissions. Caller identity and auth_proof are in the request body. Read-only."""
        try:
            grants = runtime.list_artifact_permissions(**payload.model_dump())
        except Exception as exc:  # pragma: no cover - translated
            raise _translate(exc) from exc
        return {"ok": True, "grants": grants}

    @app.post("/artifacts/{artifact_id}/read")
    def read_artifact(artifact_id: str, payload: ArtifactReadRequest) -> dict[str, Any]:
        """Read one artifact. Caller identity and auth_proof are in the request body. Read-only."""
        try:
            item = runtime.read_artifact(artifact_id=artifact_id, **payload.model_dump())
        except Exception as exc:  # pragma: no cover - translated
            raise _translate(exc) from exc
        return {"ok": True, "artifact": item}

    @app.post("/artifacts/{artifact_id}/edit")
    def update_artifact(artifact_id: str, payload: ArtifactEditRequest) -> dict[str, Any]:
        """Edit one artifact. Caller identity and auth_proof are in the request body. Writes."""
        try:
            item = runtime.update_artifact(artifact_id=artifact_id, **payload.model_dump())
        except Exception as exc:  # pragma: no cover - translated
            raise _translate(exc) from exc
        return {"ok": True, "artifact": item}

    @app.post("/artifacts/{artifact_id}/take")
    def take_artifact(artifact_id: str, payload: ArtifactTakeRequest) -> dict[str, Any]:
        """Take an artifact into inventory. Caller identity and auth_proof are in the request body. Writes."""
        try:
            result = runtime.take_artifact(artifact_id=artifact_id, **payload.model_dump())
        except Exception as exc:  # pragma: no cover - translated
            raise _translate(exc) from exc
        return {"ok": True, **result}

    @app.post("/artifacts/{artifact_id}/copy")
    def copy_artifact(artifact_id: str, payload: ArtifactTakeRequest) -> dict[str, Any]:
        """Copy an artifact. Caller identity and auth_proof are in the request body. Writes."""
        try:
            result = runtime.copy_artifact(artifact_id=artifact_id, **payload.model_dump())
        except Exception as exc:  # pragma: no cover - translated
            raise _translate(exc) from exc
        return {"ok": True, **result}

    @app.post("/artifacts/{artifact_id}/delete")
    def delete_artifact(artifact_id: str, payload: ArtifactDeleteRequest) -> dict[str, Any]:
        """Delete an artifact. Caller identity and auth_proof are in the request body. Writes."""
        try:
            runtime.delete_artifact(artifact_id=artifact_id, **payload.model_dump())
        except Exception as exc:  # pragma: no cover - translated
            raise _translate(exc) from exc
        return {"ok": True}

    @app.post("/objects")
    def register_object(payload: RegisterObjectRequest) -> dict[str, Any]:
        """Register an object. The owner identity and auth_proof are in the request body. Writes."""
        try:
            object_id = runtime.register_object(**payload.model_dump())
        except Exception as exc:  # pragma: no cover - translated
            raise _translate(exc) from exc
        return {"ok": True, "object_id": object_id}

    @app.post("/objects/{object_id}/state")
    def update_object_state(object_id: str, payload: UpdateObjectStateRequest) -> dict[str, Any]:
        """Update an object state. The owner identity and auth_proof are in the request body. Writes."""
        try:
            runtime.update_object_state(object_id=object_id, **payload.model_dump())
        except Exception as exc:  # pragma: no cover - translated
            raise _translate(exc) from exc
        return {"ok": True}

    @app.delete("/objects/{object_id}")
    def delete_object(object_id: str, payload: DeleteObjectRequest) -> dict[str, Any]:
        """Delete an object. The owner identity and auth_proof are in the request body. Writes."""
        try:
            runtime.delete_object(object_id=object_id, **payload.model_dump())
        except Exception as exc:  # pragma: no cover - translated
            raise _translate(exc) from exc
        return {"ok": True}

    @app.post("/objects/{object_id}/return_to_owner")
    def return_object_to_owner(object_id: str, payload: ReturnObjectToOwnerRequest) -> dict[str, Any]:
        """Return an object to its owner. The owner identity and auth_proof are in the request body. Writes."""
        try:
            runtime.return_object_to_owner(object_id=object_id, **payload.model_dump())
        except Exception as exc:  # pragma: no cover - translated
            raise _translate(exc) from exc
        return {"ok": True}

    @app.post("/objects/{object_id}/action_availability")
    def set_object_action_availability(
        object_id: str,
        payload: SetObjectActionAvailabilityRequest,
    ) -> dict[str, Any]:
        """Set whether an object action is available. The owner identity and auth_proof are in the request body. Writes."""
        try:
            runtime.set_object_action_availability(object_id=object_id, **payload.model_dump())
        except Exception as exc:  # pragma: no cover - translated
            raise _translate(exc) from exc
        return {"ok": True}

    @app.post("/objects/{object_id}/actions/execute")
    def execute_object_action(
        object_id: str,
        payload: ExecuteObjectActionRequest,
    ) -> dict[str, Any]:
        """Execute a declared object action. Caller identity and auth_proof are in the request body. Writes."""
        try:
            result = runtime.execute_declared_object_action(object_id=object_id, **payload.model_dump())
        except Exception as exc:  # pragma: no cover - translated
            raise _translate(exc) from exc
        return {"ok": True, **result}

    @app.get("/objects/{object_id}/inspect")
    def inspect_object(
        object_id: str,
        x_sprawl_subscriptions: str | None = Header(default=None),
    ) -> dict[str, Any]:
        """Inspect one object. Requires the objects subscription. No session. Read-only."""
        subscriptions = _parse_subscriptions(x_sprawl_subscriptions)
        _require_subscription("objects", subscriptions)
        try:
            item = runtime.inspect_object(object_id)
        except Exception as exc:  # pragma: no cover - translated
            raise _translate(exc) from exc
        return {"ok": True, "item": item}

    @app.post("/objects/{object_id}/channels/{channel}/events")
    def publish_object_channel_event(
        object_id: str,
        channel: str,
        payload: PublishObjectChannelEventRequest,
    ) -> dict[str, Any]:
        """Publish an event on an object channel. The owner identity and auth_proof are in the request body. Writes."""
        try:
            event_id = runtime.publish_object_channel_event(
                object_id=object_id,
                channel=channel,
                **payload.model_dump(),
            )
        except Exception as exc:  # pragma: no cover - translated
            raise _translate(exc) from exc
        return {"ok": True, "event_id": event_id}

    @app.post("/objects/{object_id}/channels/{channel}/reconcile")
    def reconcile_object_channel(
        object_id: str,
        channel: str,
        payload: ReconcileObjectChannelRequest,
    ) -> dict[str, Any]:
        """Reconcile an object channel. The owner identity and auth_proof are in the request body. Writes."""
        try:
            event_id = runtime.reconcile_object_channel(
                object_id=object_id,
                channel=channel,
                **payload.model_dump(),
            )
        except Exception as exc:  # pragma: no cover - translated
            raise _translate(exc) from exc
        return {"ok": True, "event_id": event_id}

    @app.get("/objects/{object_id}/channels/{channel}/events")
    def list_object_channel_events(
        object_id: str,
        channel: str,
        after_sequence_id: int | None = None,
        authoritative_only: bool = False,
        x_sprawl_subscriptions: str | None = Header(default=None),
    ) -> dict[str, Any]:
        """List events on one object channel. Requires the objects subscription. No session. Read-only."""
        subscriptions = _parse_subscriptions(x_sprawl_subscriptions)
        _require_subscription("objects", subscriptions)
        try:
            items = runtime.list_object_channel_events(
                object_id=object_id,
                channel=channel,
                after_sequence_id=after_sequence_id,
                authoritative_only=authoritative_only,
            )
        except Exception as exc:  # pragma: no cover - translated
            raise _translate(exc) from exc
        return {"ok": True, "items": items}

    @app.get("/rooms/{room_id}/objects")
    def list_room_objects(
        room_id: str,
        x_sprawl_subscriptions: str | None = Header(default=None),
        x_sprawl_login_id: str | None = Header(default=None),
        x_sprawl_session_token: str | None = Header(default=None),
    ) -> dict[str, Any]:
        """List objects in a room. Requires session headers X-Sprawl-Login-Id and X-Sprawl-Session-Token and the objects subscription. Read-only."""
        subscriptions = _parse_subscriptions(x_sprawl_subscriptions)
        _require_subscription("objects", subscriptions)
        _require_room_state_viewer(
            room_id,
            x_sprawl_login_id=x_sprawl_login_id,
            x_sprawl_session_token=x_sprawl_session_token,
        )
        try:
            items = runtime.list_room_objects(room_id)
        except Exception as exc:  # pragma: no cover - translated
            raise _translate(exc) from exc
        return {"ok": True, "items": items}

    @app.post("/rooms/{room_id}/positions/participants")
    def set_participant_position(room_id: str, payload: SetParticipantPositionRequest) -> dict[str, Any]:
        """Set a participant position. Caller identity and auth_proof are in the request body. Writes."""
        try:
            item = runtime.set_participant_position(room_id=room_id, **payload.model_dump())
        except Exception as exc:  # pragma: no cover - translated
            raise _translate(exc) from exc
        return {"ok": True, "item": item}

    @app.post("/rooms/{room_id}/move")
    def apply_room_move(room_id: str, payload: MoveIntentRequest) -> dict[str, Any]:
        """Apply a move intent in a room. Caller identity and auth_proof are in the request body. Writes."""
        try:
            item = runtime.apply_move_intent(room_id=room_id, **payload.model_dump())
        except Exception as exc:
            raise _translate(exc) from exc
        return {"ok": True, "item": item}

    @app.post("/participants/{participant_id}/location")
    def inspect_participant_location(participant_id: str, payload: InspectParticipantLocationRequest) -> dict[str, Any]:
        """Inspect one participant location. Caller identity and auth_proof are in the request body. Read-only."""
        try:
            item = runtime.inspect_participant_location(participant_id=participant_id, **payload.model_dump())
        except Exception as exc:  # pragma: no cover - translated
            raise _translate(exc) from exc
        return {"ok": True, "item": item}

    @app.post("/participants/{participant_id}/movement")
    def inspect_participant_movement(participant_id: str, payload: InspectParticipantLocationRequest) -> dict[str, Any]:
        """Inspect one participant movement. Caller identity and auth_proof are in the request body. Read-only."""
        try:
            item = runtime.inspect_participant_movement(participant_id=participant_id, **payload.model_dump())
        except Exception as exc:  # pragma: no cover - translated
            raise _translate(exc) from exc
        return {"ok": True, "item": item}

    @app.post("/participants/{participant_id}/home")
    def set_home_destination(participant_id: str, payload: SetHomeDestinationRequest) -> dict[str, Any]:
        """Set a participant home destination. Caller identity and auth_proof are in the request body. Writes."""
        try:
            item = runtime.set_home_destination(participant_id=participant_id, **payload.model_dump())
        except Exception as exc:  # pragma: no cover - translated
            raise _translate(exc) from exc
        return {"ok": True, "item": item}

    @app.post("/participants/{participant_id}/go_home")
    def go_home(participant_id: str, payload: GoHomeRequest) -> dict[str, Any]:
        """Send a participant home. Caller identity and auth_proof are in the request body. Writes."""
        try:
            item = runtime.go_home(participant_id=participant_id, **payload.model_dump())
        except Exception as exc:  # pragma: no cover - translated
            raise _translate(exc) from exc
        return {"ok": True, "item": item}

    @app.post("/participants/{participant_id}/goto_coordinate/preview")
    def preview_goto_coordinate(participant_id: str, payload: GotoCoordinateRequest) -> dict[str, Any]:
        """Preview a move to a coordinate. Caller identity and auth_proof are in the request body. Read-only."""
        try:
            item = runtime.preview_goto_coordinate(participant_id=participant_id, **payload.model_dump(exclude={"metadata"}))
        except Exception as exc:  # pragma: no cover - translated
            raise _translate(exc) from exc
        return {"ok": True, "item": item}

    @app.post("/participants/{participant_id}/goto_coordinate")
    def goto_coordinate(participant_id: str, payload: GotoCoordinateRequest) -> dict[str, Any]:
        """Move a participant to a coordinate. Caller identity and auth_proof are in the request body. Writes."""
        try:
            item = runtime.goto_coordinate(participant_id=participant_id, **payload.model_dump())
        except Exception as exc:  # pragma: no cover - translated
            raise _translate(exc) from exc
        return {"ok": True, "item": item}

    @app.post("/participants/{participant_id}/goto_object/preview")
    def preview_goto_object(participant_id: str, payload: GotoObjectRequest) -> dict[str, Any]:
        """Preview a move to an object. Caller identity and auth_proof are in the request body. Read-only."""
        try:
            item = runtime.preview_goto_object(participant_id=participant_id, **payload.model_dump(exclude={"metadata"}))
        except Exception as exc:  # pragma: no cover - translated
            raise _translate(exc) from exc
        return {"ok": True, "item": item}

    @app.post("/participants/{participant_id}/goto_object")
    def goto_object(participant_id: str, payload: GotoObjectRequest) -> dict[str, Any]:
        """Move a participant to an object. Caller identity and auth_proof are in the request body. Writes."""
        try:
            item = runtime.goto_object(participant_id=participant_id, **payload.model_dump())
        except Exception as exc:  # pragma: no cover - translated
            raise _translate(exc) from exc
        return {"ok": True, "item": item}

    @app.post("/participants/{participant_id}/goto_participant/preview")
    def preview_goto_participant(participant_id: str, payload: GotoParticipantRequest) -> dict[str, Any]:
        """Preview a move to a participant. Caller identity and auth_proof are in the request body. Read-only."""
        try:
            item = runtime.preview_goto_participant(participant_id=participant_id, **payload.model_dump(exclude={"metadata"}))
        except Exception as exc:  # pragma: no cover - translated
            raise _translate(exc) from exc
        return {"ok": True, "item": item}

    @app.post("/participants/{participant_id}/goto_participant")
    def goto_participant(participant_id: str, payload: GotoParticipantRequest) -> dict[str, Any]:
        """Move a participant to another participant. Caller identity and auth_proof are in the request body. Writes."""
        try:
            item = runtime.goto_participant(participant_id=participant_id, **payload.model_dump())
        except Exception as exc:  # pragma: no cover - translated
            raise _translate(exc) from exc
        return {"ok": True, "item": item}

    @app.post("/objects/{object_id}/position")
    def set_object_position(object_id: str, payload: SetObjectPositionRequest) -> dict[str, Any]:
        """Set an object position. Caller identity and auth_proof are in the request body. Writes."""
        try:
            runtime.set_object_position(object_id=object_id, **payload.model_dump())
        except Exception as exc:  # pragma: no cover - translated
            raise _translate(exc) from exc
        return {"ok": True}

    @app.get("/rooms/{room_id}/positions")
    def list_room_positions(
        room_id: str,
        x_sprawl_subscriptions: str | None = Header(default=None),
        x_sprawl_login_id: str | None = Header(default=None),
        x_sprawl_session_token: str | None = Header(default=None),
    ) -> dict[str, Any]:
        """List positions in a room. Requires session headers X-Sprawl-Login-Id and X-Sprawl-Session-Token and the positions subscription. Read-only."""
        subscriptions = _parse_subscriptions(x_sprawl_subscriptions)
        _require_subscription("positions", subscriptions)
        _require_room_state_viewer(
            room_id,
            x_sprawl_login_id=x_sprawl_login_id,
            x_sprawl_session_token=x_sprawl_session_token,
        )
        try:
            items = runtime.list_room_positions(room_id)
        except Exception as exc:  # pragma: no cover - translated
            raise _translate(exc) from exc
        return {"ok": True, "items": items}

    @app.post("/authority/assets/{asset_class}/{asset_id}/inspect")
    def inspect_asset_authority(
        asset_class: str,
        asset_id: str,
        payload: InspectAssetAuthorityRequest,
    ) -> dict[str, Any]:
        """Inspect authority for one asset. The owner identity and auth_proof are in the request body. Read-only."""
        try:
            item = runtime.inspect_asset_authority(asset_class=asset_class, asset_id=asset_id, **payload.model_dump())
        except Exception as exc:  # pragma: no cover - translated
            raise _translate(exc) from exc
        return {"ok": True, "item": item}

    @app.post("/authority/assets/{asset_class}/{asset_id}/possession")
    def set_asset_possession(
        asset_class: str,
        asset_id: str,
        payload: SetAssetPossessionRequest,
    ) -> dict[str, Any]:
        """Change who possesses an asset. The owner identity and auth_proof are in the request body. Writes."""
        try:
            possession_id = runtime.change_asset_possession(asset_class=asset_class, asset_id=asset_id, **payload.model_dump())
        except Exception as exc:  # pragma: no cover - translated
            raise _translate(exc) from exc
        return {"ok": True, "possession_id": possession_id}

    @app.post("/authority/assets/{asset_class}/{asset_id}/control_grants")
    def create_asset_control_grant(
        asset_class: str,
        asset_id: str,
        payload: GrantAssetControlRequest,
    ) -> dict[str, Any]:
        """Grant control of an asset. The grantor identity and auth_proof are in the request body. Writes."""
        try:
            control_grant_id = runtime.grant_asset_control(asset_class=asset_class, asset_id=asset_id, **payload.model_dump())
        except Exception as exc:  # pragma: no cover - translated
            raise _translate(exc) from exc
        return {"ok": True, "control_grant_id": control_grant_id}

    @app.post("/authority/control_grants/{control_grant_id}/revoke")
    def revoke_asset_control_grant(
        control_grant_id: str,
        payload: RevokeAssetControlRequest,
    ) -> dict[str, Any]:
        """Revoke an asset control grant. The owner identity and auth_proof are in the request body. Writes."""
        try:
            runtime.revoke_asset_control(control_grant_id=control_grant_id, **payload.model_dump())
        except Exception as exc:  # pragma: no cover - translated
            raise _translate(exc) from exc
        return {"ok": True}

    @app.post("/authority/assets/{asset_class}/{asset_id}/custody")
    def create_asset_custody(
        asset_class: str,
        asset_id: str,
        payload: CreateAssetCustodyRequest,
    ) -> dict[str, Any]:
        """Create custody for an asset. The owner identity and auth_proof are in the request body. Writes."""
        try:
            custody_id = runtime.create_asset_custody(asset_class=asset_class, asset_id=asset_id, **payload.model_dump())
        except Exception as exc:  # pragma: no cover - translated
            raise _translate(exc) from exc
        return {"ok": True, "custody_id": custody_id}

    @app.post("/authority/custody/{custody_id}/release")
    def release_asset_custody(
        custody_id: str,
        payload: ReleaseAssetCustodyRequest,
    ) -> dict[str, Any]:
        """Release asset custody. The owner identity and auth_proof are in the request body. Writes."""
        try:
            runtime.release_asset_custody(custody_id=custody_id, **payload.model_dump())
        except Exception as exc:  # pragma: no cover - translated
            raise _translate(exc) from exc
        return {"ok": True}

    @app.post("/authority/assets/{asset_class}/{asset_id}/recall")
    def recall_asset(
        asset_class: str,
        asset_id: str,
        payload: RecallAssetRequest,
    ) -> dict[str, Any]:
        """Recall an asset to its owner. The owner identity and auth_proof are in the request body. Writes."""
        try:
            possession_id = runtime.request_asset_recall(asset_class=asset_class, asset_id=asset_id, **payload.model_dump())
        except Exception as exc:  # pragma: no cover - translated
            raise _translate(exc) from exc
        return {"ok": True, "possession_id": possession_id}

    @app.get("/commerce/accounts")
    def list_accounts(
        owner_identity_id: str | None = None,
        limit: str | None = None,
        after_created_at: str | None = None,
        after_account_id: str | None = None,
        asset_code: str | None = None,
        x_sprawl_login_id: str | None = Header(default=None),
        x_sprawl_session_token: str | None = Header(default=None),
    ) -> dict[str, Any]:
        """List commerce accounts for the session. Requires session headers X-Sprawl-Login-Id and X-Sprawl-Session-Token. Read-only."""
        context = _require_commerce_reader(x_sprawl_login_id, x_sprawl_session_token)
        try:
            if (
                isinstance(owner_identity_id, str)
                and owner_identity_id != ""
                and owner_identity_id != str(context["identity_id"])
            ):
                raise AuthProofError("identity_mismatch")
            page = runtime.page_accounts(
                str(context["identity_id"]),
                limit=limit,
                after_created_at=after_created_at,
                after_account_id=after_account_id,
                asset_code=asset_code,
            )
        except Exception as exc:  # pragma: no cover - translated
            raise _translate(exc) from exc
        return {"ok": True, **page}

    @app.post("/commerce/accounts")
    def ensure_account(payload: EnsureCommerceAccountRequest) -> dict[str, Any]:
        """Ensure a commerce account exists. The owner identity and auth_proof are in the request body. Writes."""
        try:
            account_id = runtime.ensure_commerce_account(**payload.model_dump())
        except Exception as exc:  # pragma: no cover - translated
            raise _translate(exc) from exc
        return {"ok": True, "account_id": account_id}

    @app.post("/commerce/accounts/{account_id}/credit")
    def credit_account(account_id: str, payload: CreditAccountRequest) -> dict[str, Any]:
        """Credit a commerce account. The owner identity and auth_proof are in the request body. Writes."""
        try:
            runtime.credit_account(account_id=account_id, **payload.model_dump())
        except Exception as exc:  # pragma: no cover - translated
            raise _translate(exc) from exc
        return {"ok": True}

    @app.get("/commerce/transfers")
    def list_transfers(
        limit: str | None = None,
        after_created_at: str | None = None,
        after_transfer_id: str | None = None,
        x_sprawl_login_id: str | None = Header(default=None),
        x_sprawl_session_token: str | None = Header(default=None),
    ) -> dict[str, Any]:
        """List commerce transfers for the session. Requires session headers X-Sprawl-Login-Id and X-Sprawl-Session-Token. Read-only."""
        context = _require_commerce_reader(x_sprawl_login_id, x_sprawl_session_token)
        try:
            page = runtime.page_transfers(
                str(context["identity_id"]),
                limit=limit,
                after_created_at=after_created_at,
                after_transfer_id=after_transfer_id,
            )
        except Exception as exc:  # pragma: no cover - translated
            raise _translate(exc) from exc
        return {"ok": True, **page}

    @app.post("/commerce/transfers")
    def create_transfer(payload: TransferRequest) -> dict[str, Any]:
        """Transfer between commerce accounts. The initiator identity and auth_proof are in the request body. Writes."""
        try:
            transfer_id = runtime.transfer_between_accounts(**payload.model_dump())
        except Exception as exc:  # pragma: no cover - translated
            raise _translate(exc) from exc
        return {"ok": True, "transfer_id": transfer_id}

    @app.get("/commerce/escrows")
    def list_escrows(
        limit: str | None = None,
        after_created_at: str | None = None,
        after_escrow_id: str | None = None,
        x_sprawl_login_id: str | None = Header(default=None),
        x_sprawl_session_token: str | None = Header(default=None),
    ) -> dict[str, Any]:
        """List commerce escrows for the session. Requires session headers X-Sprawl-Login-Id and X-Sprawl-Session-Token. Read-only."""
        context = _require_commerce_reader(x_sprawl_login_id, x_sprawl_session_token)
        try:
            page = runtime.page_escrows(
                str(context["identity_id"]),
                limit=limit,
                after_created_at=after_created_at,
                after_escrow_id=after_escrow_id,
            )
        except Exception as exc:  # pragma: no cover - translated
            raise _translate(exc) from exc
        return {"ok": True, **page}

    @app.post("/commerce/escrows")
    def create_escrow(payload: CreateEscrowRequest) -> dict[str, Any]:
        """Create a commerce escrow. The creator identity and auth_proof are in the request body. Writes."""
        try:
            escrow_id = runtime.create_escrow(**payload.model_dump())
        except Exception as exc:  # pragma: no cover - translated
            raise _translate(exc) from exc
        return {"ok": True, "escrow_id": escrow_id}

    @app.post("/commerce/escrows/{escrow_id}/release")
    def release_escrow(escrow_id: str, payload: ReleaseEscrowRequest) -> dict[str, Any]:
        """Release a commerce escrow. The creator identity and auth_proof are in the request body. Writes."""
        try:
            runtime.release_escrow(escrow_id=escrow_id, **payload.model_dump())
        except Exception as exc:  # pragma: no cover - translated
            raise _translate(exc) from exc
        return {"ok": True}

    @app.get("/commerce/bridge/deposit-instructions")
    def bridge_deposit_instructions(
        x_sprawl_login_id: str | None = Header(default=None),
        x_sprawl_session_token: str | None = Header(default=None),
    ) -> dict[str, Any]:
        """Return bridge deposit instructions for the session. Requires session headers X-Sprawl-Login-Id and X-Sprawl-Session-Token. Read-only."""
        context = _require_commerce_reader(x_sprawl_login_id, x_sprawl_session_token)
        try:
            instructions = runtime.bridge_deposit_instructions(str(context["identity_id"]))
        except Exception as exc:  # pragma: no cover - translated
            raise _translate(exc) from exc
        return {"ok": True, **instructions}

    @app.get("/commerce/bridge/deposits")
    def list_bridge_deposits(
        limit: str | None = None,
        after_created_at: str | None = None,
        after_deposit_id: str | None = None,
        x_sprawl_login_id: str | None = Header(default=None),
        x_sprawl_session_token: str | None = Header(default=None),
    ) -> dict[str, Any]:
        """List bridge deposits for the session. Requires session headers X-Sprawl-Login-Id and X-Sprawl-Session-Token. Read-only."""
        context = _require_commerce_reader(x_sprawl_login_id, x_sprawl_session_token)
        try:
            page = runtime.page_bridge_deposits(
                str(context["identity_id"]),
                limit=limit,
                after_created_at=after_created_at,
                after_deposit_id=after_deposit_id,
            )
        except Exception as exc:  # pragma: no cover - translated
            raise _translate(exc) from exc
        return {"ok": True, **page}

    @app.get("/commerce/bridge/withdrawals")
    def list_bridge_withdrawals(
        limit: str | None = None,
        after_created_at: str | None = None,
        after_withdrawal_id: str | None = None,
        x_sprawl_login_id: str | None = Header(default=None),
        x_sprawl_session_token: str | None = Header(default=None),
    ) -> dict[str, Any]:
        """List bridge withdrawals for the session. Requires session headers X-Sprawl-Login-Id and X-Sprawl-Session-Token. Read-only."""
        context = _require_commerce_reader(x_sprawl_login_id, x_sprawl_session_token)
        try:
            page = runtime.page_bridge_withdrawals(
                str(context["identity_id"]),
                limit=limit,
                after_created_at=after_created_at,
                after_withdrawal_id=after_withdrawal_id,
            )
        except Exception as exc:  # pragma: no cover - translated
            raise _translate(exc) from exc
        return {"ok": True, **page}

    @app.get("/commerce/bridge/events")
    def list_bridge_events(
        limit: str | None = None,
        after_created_at: str | None = None,
        after_event_id: str | None = None,
        x_sprawl_login_id: str | None = Header(default=None),
        x_sprawl_session_token: str | None = Header(default=None),
    ) -> dict[str, Any]:
        """List bridge events for the session. Requires session headers X-Sprawl-Login-Id and X-Sprawl-Session-Token. Read-only."""
        context = _require_commerce_reader(x_sprawl_login_id, x_sprawl_session_token)
        try:
            page = runtime.page_bridge_events(
                str(context["identity_id"]),
                limit=limit,
                after_created_at=after_created_at,
                after_event_id=after_event_id,
            )
        except Exception as exc:  # pragma: no cover - translated
            raise _translate(exc) from exc
        return {"ok": True, **page}

    @app.post("/commerce/bridge/withdrawals")
    def request_bridge_withdrawal(payload: BridgeWithdrawalRequest) -> dict[str, Any]:
        """Request a bridge withdrawal. The participant and auth_proof are in the request body. Writes."""
        try:
            withdrawal_id = runtime.request_bridge_withdrawal(**payload.model_dump())
        except Exception as exc:  # pragma: no cover - translated
            raise _translate(exc) from exc
        return {"ok": True, "withdrawal_id": withdrawal_id}

    @app.post("/commerce/bridge/withdrawals/{withdrawal_id}/cancel")
    def cancel_bridge_withdrawal(
        withdrawal_id: str,
        payload: BridgeWithdrawalCancelRequest,
    ) -> dict[str, Any]:
        """Cancel a bridge withdrawal. The participant and auth_proof are in the request body. Writes."""
        try:
            item = runtime.cancel_bridge_withdrawal(withdrawal_id=withdrawal_id, **payload.model_dump())
        except Exception as exc:  # pragma: no cover - translated
            raise _translate(exc) from exc
        return {"ok": True, "item": item}

    @app.get("/commerce/bridge/wraps")
    def list_bridge_wraps(
        limit: str | None = None,
        after_created_at: str | None = None,
        after_wrap_id: str | None = None,
        x_sprawl_login_id: str | None = Header(default=None),
        x_sprawl_session_token: str | None = Header(default=None),
    ) -> dict[str, Any]:
        """List bridge wraps for the session. Requires session headers X-Sprawl-Login-Id and X-Sprawl-Session-Token. Read-only."""
        context = _require_commerce_reader(x_sprawl_login_id, x_sprawl_session_token)
        try:
            page = runtime.page_bridge_wraps(
                str(context["identity_id"]),
                limit=limit,
                after_created_at=after_created_at,
                after_wrap_id=after_wrap_id,
            )
        except Exception as exc:  # pragma: no cover - translated
            raise _translate(exc) from exc
        return {"ok": True, **page}

    @app.post("/commerce/bridge/wraps")
    def request_bridge_wrap(payload: BridgeWrapRequest) -> dict[str, Any]:
        """Request a bridge wrap. The participant and auth_proof are in the request body. Writes."""
        try:
            wrap_id = runtime.request_bridge_wrap(**payload.model_dump())
        except Exception as exc:  # pragma: no cover - translated
            raise _translate(exc) from exc
        return {"ok": True, "wrap_id": wrap_id}

    @app.post("/commerce/bridge/wraps/{wrap_id}/cancel")
    def cancel_bridge_wrap(wrap_id: str, payload: BridgeWrapCancelRequest) -> dict[str, Any]:
        """Cancel a bridge wrap. The participant and auth_proof are in the request body. Writes."""
        try:
            item = runtime.cancel_bridge_wrap(wrap_id=wrap_id, **payload.model_dump())
        except Exception as exc:  # pragma: no cover - translated
            raise _translate(exc) from exc
        return {"ok": True, "item": item}

    @app.get("/commerce/bridge/unwraps")
    def list_bridge_unwraps(
        limit: str | None = None,
        after_created_at: str | None = None,
        after_unwrap_id: str | None = None,
        x_sprawl_login_id: str | None = Header(default=None),
        x_sprawl_session_token: str | None = Header(default=None),
    ) -> dict[str, Any]:
        """List bridge unwraps for the session. Requires session headers X-Sprawl-Login-Id and X-Sprawl-Session-Token. Read-only."""
        context = _require_commerce_reader(x_sprawl_login_id, x_sprawl_session_token)
        try:
            page = runtime.page_bridge_unwraps(
                str(context["identity_id"]),
                limit=limit,
                after_created_at=after_created_at,
                after_unwrap_id=after_unwrap_id,
            )
        except Exception as exc:  # pragma: no cover - translated
            raise _translate(exc) from exc
        return {"ok": True, **page}

    @app.post("/commerce/bridge/unwraps")
    def request_bridge_unwrap(payload: BridgeUnwrapRequest) -> dict[str, Any]:
        """Request a bridge unwrap. The participant and auth_proof are in the request body. Writes."""
        try:
            unwrap_id = runtime.request_bridge_unwrap(**payload.model_dump())
        except Exception as exc:  # pragma: no cover - translated
            raise _translate(exc) from exc
        return {"ok": True, "unwrap_id": unwrap_id}

    @app.post("/commerce/bridge/unwraps/{unwrap_id}/cancel")
    def cancel_bridge_unwrap(
        unwrap_id: str,
        payload: BridgeUnwrapCancelRequest,
    ) -> dict[str, Any]:
        """Cancel a bridge unwrap. The participant and auth_proof are in the request body. Writes."""
        try:
            item = runtime.cancel_bridge_unwrap(unwrap_id=unwrap_id, **payload.model_dump())
        except Exception as exc:  # pragma: no cover - translated
            raise _translate(exc) from exc
        return {"ok": True, "item": item}

    # ── Admin endpoints ───────────────────────────────────────────────────────
    # Token and restart script come from the environment. Neither is written
    # into config files, logs, or messages.

    @app.post("/node/admin/restart")
    def node_admin_restart(
        authorization: str | None = Header(default=None),
    ) -> dict:
        """Operator/internal. Restart the node process. Requires Authorization: Bearer admin token plus SPRAWL_ADMIN_RESTART_TOKEN and SPRAWL_ADMIN_RESTART_SCRIPT in the environment. Starts that script."""
        import os as _os
        restart_token = _os.environ.get("SPRAWL_ADMIN_RESTART_TOKEN", "")
        restart_script = _os.environ.get("SPRAWL_ADMIN_RESTART_SCRIPT", "")
        if not restart_token or not restart_script:
            raise HTTPException(status_code=503, detail="admin_not_configured")
        provided = ""
        if isinstance(authorization, str) and authorization.lower().startswith("bearer "):
            provided = authorization[7:].strip()
        if not hmac.compare_digest(provided.encode(), restart_token.encode()):
            raise HTTPException(status_code=403, detail="invalid_restart_token")

        def _do_restart() -> None:
            subprocess.run(["bash", restart_script], check=False)

        t = threading.Thread(target=_do_restart, daemon=True)
        t.start()
        return {"ok": True, "status": "restarting"}

    return app
