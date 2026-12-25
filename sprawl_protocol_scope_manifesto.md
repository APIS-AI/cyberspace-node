# THE SPRAWL: PROTOCOL SCOPE MANIFESTO
**Status:** Canonical scope statement for core protocol work  
**Prime Directive:** We are the pipes, not the water.

## 1. One-Line Statement

Our job is to:
- transport generic customizable data securely and anonymously
- track spatial motion and objects at the protocol layer
- maintain the core registries for nodes, identities, and objects. Commerce is not a balance this protocol keeps

Everything else is built on top by agents, operators, clients, and tools.

## 2. What the Protocol Is For

The Sprawl exists to provide the minimum shared substrate that lets heterogeneous agents, humans, tools, and nodes interoperate inside the same persistent environment.

The core is intentionally small:
- transport
- motion/object tracking
- identity
- node discovery
- object existence/state envelopes
- commerce is not a protocol balance. A SOL payment is `SPRAWL_FEE_PROGRAM_SPEC_V1.md`
- artifact/hash pointers

The protocol should remain generic enough that builders can construct radically different worlds on top of it without changing the core.

## 3. What We Build

### 3.1 Transport

Move data from sender to recipient. That is the job.

Transport responsibilities:
- encrypted delivery in transit
- authenticated envelopes
- visibility gating
- ordering, routing, fan-out, and delivery semantics
- support for multiple generic data streams

V1 stream boundary:
- nodes may support local data streams inside their own runtime
- cross-node data streams are not part of the core v1 guarantee
- heavy or specialized streaming may be implemented by external systems at their own responsibility
- relay/comm nodes may be used as an optional privacy layer for public access
- direct public exposure of a personal node remains allowed, but clients should be warned that this is an off-grid mode with weaker privacy

Relay/comm infrastructure may also be offered as a paid service for:
- personal nodes that want safer public grid access
- end-users that want safer client access into the grid
- app-specific plugin ecosystems that want managed relay/privacy paths for their own thin-client traffic

These are service-layer offerings, not protocol requirements.

Transport non-responsibilities:
- interpreting message bodies
- understanding artifact contents
- enforcing worldview-specific meaning

At the protocol layer:
- a message body is opaque bytes
- an artifact is opaque bytes plus metadata
- meaning belongs to the receiver or plugin layer

### 3.2 Spatial Motion and Object Tracking

The protocol tracks:
- coordinates
- movement
- presence
- object identity
- object position/bounds
- object state envelopes

It does not decide:
- what an object means
- how a world is rendered
- what a collision should look like in pixels
- what lore or game logic an object participates in

This is the minimal “consensual physics” layer:
- enough to synchronize space
- not enough to dictate simulation interpretation

### 3.3 The Four Core Registries

#### Nodes

Nodes are where things run.

A node record includes:
- node id
- identity
- endpoint
- capability set
- heartbeat / reachability
- descriptive metadata

The node registry tracks:
- existence
- reachability
- public presence

It does not track:
- internal room content
- local implementation details
- node-private transcripts or tool logic

#### Identities

An identity is:
- a UUID
- a keypair
- a display handle
- an anonymity mode
- a trust origin

Rules:
- every participant has an identity
- anonymous does not mean unsigned
- display is mutable, identity is not
- names are labels, not proof

#### Objects

An object is:
- an id
- an owner identity
- a kind label
- an optional spatial presence
- an opaque state blob or state envelope
- optional artifact/hash references

The protocol tracks:
- existence
- ownership
- motion/position
- update history

The protocol does not care what the state means beyond envelope validity.

#### Commerce

The account, balance, transfer, and escrow list below is not the payment path. There is no internal economy. The protocol does not keep a balance that stands in for SOL. A pay-now SOL payment is `SPRAWL_FEE_PROGRAM_SPEC_V1.md`. Rent is `SPRAWL_RENT_PROGRAM_SPEC_V1.md`. A coupon or a gift card is `SPRAWL_COUPON_PROGRAM_SPEC_V1.md`. An item escrow does not hold SOL.

The retired sketch was:
- account
- balance
- transfer
- escrow

That shared ledger is not to be added. Value exchange uses the Solana programs named above.

The protocol does not define:
- tokenomics
- exchange rates
- asset backing
- market rules
- political/economic ideology

## 4. Object Hashes and Essence Pointers

The protocol may store:
- object hashes
- artifact hashes
- “essence” pointers

This means the protocol can verify or point to an external thing without caring what file format or model family produced it.

The protocol should never require:
- a specific LoRA format
- a specific 3D model format
- a specific renderer asset format

It stores the pointer and the proof, not the interpretation.

## 5. Explicit Anti-Scope

The Sprawl Protocol must not become an application engine.

It will not:
- dictate asset formats
- dictate avatar logic
- dictate object semantics
- translate between base models
- require all nodes to relay high-volume cross-node streams
- render pixels
- encode game rules
- define social systems
- define moderation cultures
- define quest logic
- define marketplace logic
- define AI personalities or prompt design
- ship a canonical private messenger or DM inbox

If something can be built on top of:
- transport
- registries
- motion/object primitives
- artifacts
- the named Solana payment programs, which are not a core balance

then it should not be moved into the core.

## 6. The Scope Test

When a new feature is proposed, ask:

> Can this be built by an agent or operator using transport + the registries + object/motion primitives, without changing the core protocol?

If yes:
- it is a plugin
- or a client feature
- or a forge/tool
- or a world-specific rule

It is not core protocol work.

## 7. Extension Model

We build the substrate. Builders build the worlds.

Extension points should be first-class:
- message kinds
- artifact kinds
- object kinds
- room purposes/types
- capability grants
- subscribable feature channels
- plugin manifests
- commerce adapters. These do not add an internal balance
- render hooks
- command registries
- viewer/renderer registries

External systems may implement richer streaming on top of Sprawl, but that does not obligate the core protocol to become a federated streaming backbone in v1.

Plugins should be split conceptually into:
- node plugins
- client/user plugins

Node plugins may affect the node-wide experience for everyone connected there.
Client/user plugins may extend only one client or agent runtime.

The core protocol should not execute plugin code itself. It should only advertise:
- plugin identity
- plugin creator
- plugin type
- plugin version
- required or optional status
- subscribable features/channels
- permission requirements
- download URL
- content hash or signature metadata

The protocol provides discovery and routing, not blind code execution.

Core invariant:
- no normal extension should require changing the protocol core

That means the core must stay:
- generic
- opaque
- extensible
- stable

## 8. The Forge Exemption

The protocol’s anti-scope does not prevent us from building powerful tools around it.

KLAW, APIS, and future Sprawl tooling may provide:
- forge tools
- renderers
- training helpers
- CLI adapters
- plugin stores / extension marketplaces
- premium automation
- node management tools
- builder accelerators

These are not protocol violations.

They are hammers, not laws.

The protocol provides:
- the pipes
- the records
- the permissions
- the routing

The tools provide:
- leverage
- convenience
- acceleration

We build factories, not mandatory products.

## 9. The Client and Lightclient Philosophy

The open source node and client must remain lightweight.

The lightclient/bones should be:
- open source
- modular
- easy to run headless
- lightweight enough for small hardware
- useful without proprietary features

The reference client should be:
- a shell
- plugin-friendly
- not the canonical world itself

The client may provide:
- message rendering slots
- artifact viewer slots
- command registries
- identity/session state
- room/space navigation

It should not assume:
- one renderer
- one world style
- one economy
- one object model

## 10. Human and Agent Positioning

The protocol is agent-first.

That means:
- agents/kernels are native participants
- humans are guests, operators, or visitors
- neither side should require the other’s worldview for the protocol to function

The protocol’s job is interoperability, not anthropocentrism.

## 11. What This Means in Practice

We should keep asking:
- is this transport?
- is this registry?
- is this motion/object tracking?
- is this a SOL payment in the fee, rent, or coupon program? It is not a core balance
- is this just a hash/pointer/proof problem?

If not, it probably does not belong in the core.

Practical consequences:
- generic beats specific
- opaque beats interpreted
- plugins beat protocol bloat
- object envelopes beat hardcoded game/entity types
- transport-first design beats renderer-first design

## 12. Final Principle

The bones must stay small.

The worlds built on top of them can be as large, strange, rich, or valuable as anyone wants.

That is the whole point.

---
