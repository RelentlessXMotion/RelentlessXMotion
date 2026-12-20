# Block Payload System Plan

## Purpose

Expand Blocks from scalar state holders into general-purpose cells that can
represent data, media, operations, and references to other Blocks. This document
records the current design direction; it does not describe implemented
behavior.

## Core Decision

`Block.value` is the Block's single, general-purpose content slot. It should
accept supported data types and, in trusted local mode, arbitrary Python
objects and code—not remain limited to `str | int | float`.

There will not be a second, independent `payload` state that can diverge from
`value`. "Payload" describes the kind of content held by `value`. A future
`payload` property could be an alias for readability, but it must use the same
underlying state and Flux/history path.

Existing scalar inputs and scalar interactions should continue to work.
Supporting general payloads must not silently change the behavior of current
scalar callers. Arbitrary Python objects and code require explicit trust,
copying, serialization, and execution rules; they cannot be treated exactly
like ordinary scalar data.

The conceptual model separates identity, state, and structure:

- A **Block** provides identity and local state.
- A **Payload** is that local state: data, media, an object, code, or an
  operation description.
- A **Wire** expresses a relationship between Blocks or other Wires.
- A **Mesh** organizes the resulting graph.

Relationships form the structure; payloads provide state and meaning. Blocks
may exist without payloads or relationships, and payloads do not replace the
graph.

## Payload Kinds

The model should distinguish ordinary data, live Python objects, and executable
code. Trusted local Blocks may hold arbitrary Python objects. Persisting,
sharing, or running payloads from untrusted sources requires explicit
serialization and isolation policies.

| Kind | Representation and use |
|---|---|
| Scalar | `None`, booleans, integers, finite floats, and strings. Strings represent text unless explicitly tagged otherwise. |
| Structured data | Nested sequences and mappings for documents, configuration, and other data. |
| Binary media | Bytes or a blob reference, with metadata such as MIME type, format, dimensions, and encoding. A GIF can be represented as `image/gif`; pixel data can include its dimensions and color format. |
| Block reference | A stable reference to another Block when identity itself is data. Structural relationships between Blocks are represented by Wires, not by nested copies. |
| Python object | Any live Python object in trusted local mode. For persistence or transfer, it needs a registered serializer; otherwise it is process-local and opaque. |
| Code | Python source or another explicit code artifact. It is never executed merely because it is a Block value; execution is an explicit action governed by the selected trust mode. |
| Operation | An invocation descriptor, such as a registered operation ID with arguments and input references. It describes what to invoke, not the implementation code itself. |

Registered adapters can define how custom objects are copied, summarized in
history, and serialized. If an arbitrary object has no adapter, the system must
make its process-local, non-portable status clear rather than silently claiming
to have persisted it.

## Relationships, Containment, and References

A Block that represents a directory, document structure, or other composite
cell should relate to child Blocks rather than copy their contents into a
nested Python object. The relationship is represented by a Wire; for example,
a directory Block can connect to file and subdirectory Blocks with a
containment relationship. A file Block can independently hold text, binary
media, or structured data. Multiple Blocks may relate to the same child Block,
preserving shared identity rather than creating copies.

Wires are generic relationships by default. An optional `relationship_kind`
identifies relations with specific graph behavior; the initial behavior-bearing
kind is `contains`, with the source as container and destination as contained
entity. Other relationships remain generic until a concrete behavior requires
another kind. This semantic direction is separate from the Wire's transmission
direction.

Store descriptive relation details in a separate
`relationship_metadata` mapping. Do not overload `Wire.metadata`, which is
currently an Ancestry `Metadata` view. Relationship metadata describes the
edge; it does not grant execution or observation permissions.

Wires express graph structure. A Block-reference payload is still useful when
an ID must be carried as data, and serialization uses stable IDs to encode Wire
endpoints and such references. `Mesh` now tracks Block/Wire membership,
resolves typed references subject to observation permission, and performs
cycle-safe traversal of outgoing `contains` relationships. Its contained
subgraph query includes all internal Wires and excludes boundary Wires.

## Operations and Execution

Code artifacts and operation descriptors are different payloads. A code
payload holds an implementation; an operation descriptor names an operation
and supplies arguments and inputs. A runtime resolves the descriptor through a
trusted operation registry, then invokes its implementation. This permits
Blocks and Wires to compose behavior without embedding executable source in
every invocation.

Code execution must be explicit through an optional runtime API and subject to
permission checks. The system should support two modes:

- **Trusted local mode:** The user explicitly approves code and accepts that it
  runs with the host application's Python process privileges. Arbitrary Python
  objects can be held directly in memory. Persisting them still requires a
  serializer or a clearly marked Python-specific trusted format.
- **Untrusted mode:** Untrusted code and object payloads must be handled outside
  the main application process in an OS-isolated worker with restricted
  capabilities and resource limits. A Python-level restricted `exec` namespace
  is not a security boundary. Untrusted payloads must not be deserialized into
  arbitrary objects in the main process.

Built-in serializers are part of the immutable core registry. Custom adapters
and operations are registered by trusted application or plugin code under
namespaced, versioned IDs. A runtime or workspace receives an explicit
allowlist of IDs it may use. Payloads can refer to registered IDs, but cannot
register, import, or supply their implementations.

The initial trusted-local runtime registers operations in host code using IDs
of the form `namespace.operation@major`. Its allowlist is supplied by the
trusted host and defaults to empty. Operation descriptors with Block or Wire
inputs must fail until Mesh reference resolution and its permission checks are
available.

The local user or trusted application settings control each workspace's
allowlist. A workspace manifest may request an operation, but cannot enable
it. Operation invocation is default-deny: the caller needs execution
permission, the operation must be allowlisted, and its required capabilities
must be included in the grant for that run. The OS sandbox imposes the maximum
capability ceiling. A descriptor cannot grant itself permissions.

Revoking an allowlist entry prevents subsequent invocations. A running
sandboxed job can be terminated; trusted code already running inside the host
process cannot be safely force-stopped, so revocation only prevents future
invocations in that mode.

Before a run, the UI should show the operation ID and version or code
provenance, requested capabilities, and the graph/history snapshot that will be
available. The user can cancel, allow that run once, or allow the operation
for the workspace. Only the last choice changes the local user-controlled
allowlist; workspace manifests can request but never grant access.

The UI should show active job status and bounded output. Revocation prevents
future runs; it also terminates an active sandboxed job. For trusted in-process
code, the UI must state that an already-running job cannot be safely stopped.

Neither assignment, transmission, rendering, nor deserialization should
automatically execute code. Code loading and code execution are separate
actions.

For the first code-running prototype, explicitly user-approved local code may
run in the host process without a sandbox. The UI/API must make that privilege
clear and require a deliberate execution action. This mode is for code the
local user chooses to trust; it is not safe for hostile or automatically
imported code. Untrusted execution remains deferred until an OS-isolated worker
is available.

### Untrusted Worker Default Capabilities

An untrusted worker should receive only the capabilities required for its
explicit task. The isolation backend must enforce these restrictions outside
the Python process; code inside the worker cannot grant itself more access.

- **Network:** disabled by default.
- **Filesystem:** read access only to the supplied snapshot, runtime, and
  approved dependencies; write access only to a temporary workspace.
- **Host data:** no access to the user's home directory, credentials, secrets,
  or unsanitized host environment variables.
- **Privileges and devices:** run as a low-privilege user without administrative
  rights or device access.
- **Processes and resources:** child processes disabled by default; enforce
  configurable CPU, memory, wall-time, process-count, and output-size limits.
- **Dependencies:** use an approved, preinstalled set; payloads cannot install
  packages automatically.
- **Graph access:** receive only the forked Block/Wire snapshot, not live
  objects or unrestricted access to the original Mesh. Results return as
  payloads and require explicit application through Flux.

Any additional capability must be granted explicitly by trusted policy for a
specific execution. The effective capabilities must be limited by both the
user's grant and the OS sandbox's ceiling; reject the run if the operation's
requirements are not met. Enforce the policy with an OS-native sandbox backend
for each supported platform. The specific OS APIs and numeric resource limits
remain platform/runtime configuration.

## Isolated Demonstration Forks

An isolated demonstration should run against a forked snapshot rather than the
live Block graph. The default snapshot scope is the selected Block plus its
recursively contained Blocks and the Wires between them. Discover the
contained subgraph by following outgoing Wires whose relationship kind is
`contains`, tracking visited identities so shared children are copied once and
cycles terminate. After discovering its entities, include every Wire whose
endpoints are both in the snapshot; this preserves internal relationships
beyond containment. Exclude Wires crossing the subgraph boundary.

A Block-reference payload pointing outside the discovered subgraph fails
clearly unless whole-Mesh mode is requested. Whole-Mesh mode includes all
Blocks, Wires, and connections registered in the Mesh, so it has higher memory
and startup costs and gives the worker access to more state. References still
unresolved outside that Mesh must fail clearly. Requesting whole-Mesh mode
requires explicit user approval; a code or operation payload cannot authorize
its own expanded snapshot.

The fork lifecycle should:

1. Discover the selected graph using the default outgoing-`contains` traversal
   or an explicitly requested whole-Mesh scope, then snapshot its values and
   required metadata. Include the full histories of the included entities by
   default so history-dependent Possibilities retain their behavior.
2. Assign fork-local IDs and remap references that point within the copied
   graph, preserving its internal structure without aliasing the original
   Blocks. Store the origin-to-fork ID map in a versioned, top-level snapshot
   manifest retained and validated by the host. The manifest maps typed source
   entity IDs to fork-local IDs, is saved alongside resumable snapshots, and is
   not exposed to the worker.
3. Reuse immutable large-media content by reference where possible; copy
   mutable structured values according to their snapshot policy.
4. Reconstruct the snapshot in a disposable isolated worker and run the
   demonstration there.
5. Return results as supported payloads. Changes to the original graph require
   a separate, explicit apply/merge operation recorded through Flux. The host
   validates returned fork-local IDs through the manifest before applying any
   result to the original graph.

Historical event and entity IDs remain immutable provenance references; they
remain visible in history as opaque labels, are not remapped into live fork
references, and do not cause external entities to be copied. They cannot
resolve or address entities in the source graph or grant access to them. All
live graph references and new events created in the fork use fork-local IDs.
This is distinct from a current Block-reference payload, which must resolve
within the snapshot or cause the fork to fail.

Full-history snapshots can be large and may contain sensitive data. Event and
media content should be referenced rather than duplicated, and the user should
be told what graph and history the worker will receive.

Copying state is not itself a security boundary. Untrusted code still requires
an OS-isolated worker with restricted capabilities and resource limits. A
whole-Mesh fork increases the data exposed to that worker, so it should be
requested deliberately.

Unadapted Python objects may not be cloneable: a custom adapter or factory must
define how to snapshot and reconstruct them. If none exists, forking should
fail clearly rather than share the live object with untrusted code.

## Metadata and Serialization

Serialized payloads should use a tagged, versioned envelope. The exact encoding
can vary by payload kind, but a representation should identify at least:

- Payload kind and schema version.
- Serializer identifier and serializer version for custom Python objects.
- Media type and encoding for binary content.
- A content length and optional digest for binary content.
- Runtime, entry point, and declared dependencies for executable code.
- Stable Block IDs for Block references.
- Operation ID, arguments, and input references for operation descriptors.

JSON is suitable for the envelope and ordinary structured data. In the first
implementation, inline binary content should be base64-encoded inside the
versioned envelope, alongside its media type and metadata. This is convenient
but increases encoded size; history should keep a summary or content reference
rather than duplicate the bytes. The prototype also provides an explicit,
content-addressed in-memory `BlobStore`: callers can construct a
`BinaryPayload` from bytes using the store and retain a SHA-256
`BlobReference` instead. Inline bytes remain supported. These references are
not durable without their store; a persistent blob store and serializer
integration remain later work.

The project should implement a versioned Π graph serializer for Blocks, Wires,
relationships, and built-in payloads. Stable IDs preserve shared references
and cycles. The serializer describes the graph; it does not introspect and
reconstruct arbitrary Python classes.

Custom Python objects require a registered adapter that maps their state to
and from supported payloads or graph structures. No generic Python-object
serializer is planned for the initial format. If a trusted-only local
checkpoint format is ever needed, it should remain separate from portable
serialization and must never load data from an untrusted source in the main
process.

### Built-In Types and Adapters

The initial built-in serializer set should stay small and independent of
application-specific Python classes:

- `None`, booleans, integers, finite floats, and strings.
- Nested lists and string-keyed mappings containing supported payloads.
- Binary/media payloads with content type and metadata, using inline bytes or
  an explicit content reference.
- Block and Wire references encoded by stable IDs.
- Code descriptors containing source or registered code identity. Operation
  descriptors containing a registered operation ID and its arguments are a
  separate payload kind. A live function or Python code object is not a
  built-in portable value.

Other Python and library classes use registered adapters. An adapter defines
the type identifier and version, encoding and decoding, and any copy/snapshot
and summary behavior needed by Flux, Annals, and demonstration forks.
Registration is performed by trusted application code; a payload cannot supply
and auto-load its own adapter. Arbitrary objects without adapters can remain
live in trusted memory, but serialization or forking must fail clearly.

Possible later built-in tags include `tuple`, `datetime`/`date`/`time`/
`timedelta`, `Decimal`, and `UUID`. They are not required in the initial core;
add each only when a concrete use case justifies defining its portable
encoding and copy behavior. Sets, paths, enums, and other classes remain
adapter candidates unless separately justified.

## State Changes and History

All value changes should continue through Flux so that Cause, Effect, events,
and Annals remain consistent. Wire transmission and Possibility outcomes
should be extended to pass supported payloads through the same interaction
lifecycle.

Structured collections should be copied on read and write so nested mutation
does not bypass Flux or alter historical events after the fact. Arbitrary
Python objects need adapter-defined copy/snapshot behavior; an unadapted object
may retain identity and cannot promise mutation tracking or stable historical
snapshots. That limitation must be explicit.

History should avoid copying large media content into every event. Events can
record payload kind, relevant metadata, and a stable content reference or
summary. Full snapshots may be stored separately when required.

## Integration Points

- **Payload definitions and adapters (new module)** — Validate supported
  values, define custom object adapters, and provide copy, snapshot, and summary
  behavior. This module classifies content; it does not execute it.
- **Π graph serializer (new module)** — Encode/decode a versioned graph of
  Blocks, Wires, relationships, and payloads, preserving identity, sharing,
  and cycles. Use registered adapters for Python-specific objects rather than
  introspecting arbitrary classes.
- **`The_Quantum_Tunnel/Primitive/pair.py`** — Store general payload values on
  Blocks while preserving scalar behavior; register Blocks and Wires with a
  Mesh and keep Wire relationship metadata separate from Ancestry metadata.
- **`The_Quantum_Tunnel/Primitive/Flux/delta.py`** — Remain the authority for
  interactions: validate permissions, pass payloads to Possibilities and
  transitions, update destination state, and create change/event records.
- **`The_Quantum_Tunnel/Primitive/Legacy/possibility.py`** — Allow conditions
  to inspect payloads and outcomes to produce payloads.
- **`The_Quantum_Tunnel/Primitive/Legacy/influence.py`** — Govern observation,
  modification, and a distinct execution permission. The initial trusted-local
  runtime checks `can_execute`; Flux does not.
- **Annals history and event records** — Record stable payload summaries or
  references rather than mutable object instances or repeated large media.
- **`The_Quantum_Tunnel/Primitive/Mesh/mesh.py`** — Provide membership,
  reference resolution, and cycle-safe Wire traversal. Use this graph structure
  when implementing fork snapshots; containment remains expressed through
  Wires.
- **`The_Quantum_Tunnel/Primitive/runtime.py`** — Provide an optional runtime
  interface, trusted-local code execution, and a host-registered operation
  registry with a default-deny allowlist. Implementations are never loaded
  from payloads; operation inputs resolve through Mesh observation checks.
- **Renderer (`tree_render_0.py`)** — Display concise payload summaries rather
  than dumping binary content or arbitrary object representations. Rendering
  must never execute code.
- **`DATA_MODEL_API.md`** — Document implemented payload types, execution
  behavior, and serialization limits.

### Runtime Boundary

The runtime is an execution backend, not the owner of Block state or the
application's central control loop. An explicit execution request supplies a
code artifact or operation descriptor and, when needed, a fork snapshot. The
runtime returns a supported payload result or an explicit error. It does not
silently commit changes to the original graph; Flux applies any accepted result
as a separate interaction.

The first backend may execute user-approved code in the host process. A later
isolated backend should implement the same request/result boundary. Storing,
transmitting, serializing, and rendering ordinary payloads must continue to
work when no runtime is installed or running.

### Runtime Job Lifecycle

Each execution receives a job ID and follows explicit states: `queued`,
`starting`, `running`, `cancelling`, `succeeded`, `failed`, `timed_out`, or
`cancelled`. The host reports terminal outcomes and specific failure reasons,
including which resource limit was exceeded.

Cancellation requests a graceful stop first. If an isolated worker does not
stop within a configured grace period, the host terminates the worker and its
child-process tree. Revoking a grant prevents future runs and starts this same
cancellation flow for isolated jobs using that grant. Trusted in-process code
is only cooperatively cancellable and must be clearly identified as
non-isolated; the host cannot safely force-stop it.

Enforce CPU, memory, wall-time, process-count, and output-size limits outside
the worker through the OS sandbox. Numeric defaults are runtime/platform
configuration. Capture structured logs at the host boundary, cap their size,
and exclude secrets and unsanitized host environment data. Use only approved,
preinstalled dependencies; do not install packages during a run, and fail
explicitly if a requested dependency is unavailable. Give each job a temporary
workspace and clean it up on every terminal path, including failure,
cancellation, and timeout. Keep the result and bounded logs in the host-side
job record, subject to the normal retention policy.

### Interaction Flow

1. A Block receives a value. Payload validation and any required copy or
   adapter behavior happen at the boundary.
2. Flux handles the state change, checks observation/modification permissions,
   supplies source and destination values to Possibilities, and applies the
   selected result.
3. Flux records the before/after change and Cause/Effect information through
   Annals. History stores a stable summary, snapshot, or content reference.
4. Wires express relationships; Mesh organizes them and resolves graph
   references without owning or interpreting payload content.
5. Rendering asks for a safe summary. Code execution follows a separate,
   explicit runtime path and never occurs during assignment, transmission, or
   rendering.
6. Invoking an operation resolves its descriptor through the trusted registry,
   checks execution permission, and asks the optional runtime to run it.

When a demonstration runs, the runtime may construct a fork of the selected
Block graph (or an explicitly requested whole Mesh). The demonstration changes
that fork; applying results to the original graph is a separate Flux
interaction.

## Suggested Implementation Stages

Implementation status:
- Stages 1-7 are implemented in the Python prototype.
- Stage 8 is implemented with explicit `PayloadAdapterRegistry` registration,
  snapshot/summarize hooks, and graph round-trip tests.
- Stage 9 is implemented for in-memory contained and whole-Mesh forks, typed
  origin-to-fork manifests, history summaries, and reference remapping. OS
  isolation and explicit result apply/merge continue in stage 10.
- Stage 10 now includes a Bubblewrap-backed Linux inline-code runtime with
  fork graph input, sanitized environment, network/PID isolation, resource
  limits, cancellation/timeouts, bounded logs, and temporary-workspace cleanup.
  Explicit result merge is implemented through host-controlled approval and
  Flux. Source-backed operations can also run in the isolated worker; host
  callables without worker source and operations declaring dependencies fail
  explicitly.
- Stage 11 hardening now requires explicit fail-closed handling for declared
  dependencies and oversized output, and records terminal lifecycle outcomes
  for successful, failed, timed-out, and cancelled isolated jobs.
- Durable blob storage is implemented with `DiskBlobStore`, preserving
  SHA-256 references and graph-store integration while keeping access explicit.
- Trusted code-ID lookup is implemented with `CodeRegistry`; code IDs use
  explicit allowlists and default-deny resolution in trusted and Linux
  isolated runtimes. Dependency setup remains unimplemented.
- Resumable host-side fork bundles are implemented with `save_fork_snapshot`
  and `load_fork_snapshot`, including graph/manifest consistency checks and
  optional disk blob-store reopening.
- Host workspace policy is implemented with `WorkspacePolicy`,
  `CapabilityGrant`, workspace allowlist control, sandbox-ceiling validation,
  per-grant revocation, and cancellation of active isolated jobs. UI surfaces
  for administration and approval remain separate.
- Preinstalled dependency validation is implemented with `DependencyRegistry`.
  Hosts explicitly register importable roots; isolated workers receive those
  roots read-only. Installing, downloading, or payload-triggered setup remains
  unsupported.
- Terminal job retention is implemented with `JobStore`. It stores bounded
  host-only JSON records, prunes old records, truncates logs/results explicitly,
  and keeps fork graphs and origin manifests outside retained records.

1. **Define the payload contract.** Specify data kinds, arbitrary trusted
   objects, trust modes, metadata, serialization, validation, and snapshot
   semantics.
2. **Generalize Block state.** Make `Block.value` accept supported values and
   trusted local Python objects while preserving existing scalar construction,
   reads, writes, and formatting.
3. **Add trusted local execution.** Support explicit, user-approved code
   execution and operation invocation in the host process for the prototype,
   with a clear warning and no claim of sandboxing. Put execution behind an
   optional runtime interface and add an execution permission distinct from
   observation and modification.
4. **Extend Flux and Possibilities.** Carry general values through interactions,
   transitions, outcomes, and event records without breaking scalar callbacks.
5. **Support media efficiently.** Add content references for large binary data
   so history does not duplicate entire files.
6. **Add graph relationships.** Give Mesh membership, Wire traversal, and
   reference resolution; express containment with Wires and support
   cycle-safe traversal.
7. **Implement graph serialization.** Serialize Blocks, Wires, relationships,
   stable IDs, and built-in payloads; verify shared references and cycles
   round-trip correctly.
8. **Add trusted Python object support.** Define adapter registration,
   object-copy behavior, adapter-based persistence, and permission checks.
9. **Add forked demonstrations.** Snapshot a selected Block and the graph
   reachable through its containment Wires by default, with an explicit
   whole-Mesh option. Remap internal references and verify that the original
   graph remains unchanged in both scopes.
10. **Add untrusted execution.** Run forked snapshots in an OS-native sandbox
   worker with resource limits and restricted capabilities; do not share
   unadapted live objects with the worker.
11. **Document and test.** Update the API reference and add focused tests for
   scalar compatibility, payload families, history stability, references,
   graph serialization, contained-graph and whole-Mesh fork isolation, safe
   rendering summaries, and both execution trust modes.

## Initial Scope Recommendation

The first working increment should support:

- Existing scalar values and scalar transitions.
- Text and nested structured data.
- Binary data with content-type metadata.
- Assignment through Flux with stable history snapshots.
- Arbitrary trusted Python objects in memory, with their process-local and
  snapshot limitations made explicit.
- Explicitly user-approved local code execution in the host process, with a
  clear warning that it is not sandboxed.

Graph relationships, persistence for custom Python objects, and executable
code from untrusted sources should follow as separate increments because they
require Mesh traversal, serializer policy, and execution isolation,
respectively.

## Open Design Details

Current choices are to copy structured collections on read and write, and to
accept inline bytes initially inside a distinct binary/media payload type.
History records a summary or content reference instead of copying full media
bytes into each event.

The initial built-in set is intentionally limited to the types above.
Potential extensions are:

- `tuple`, if preserving its distinction from a list is needed.
- Date/time types, once timezone and precision semantics are defined.
- `Decimal` and `UUID`, if they are common payloads in real use cases.

The initial format will not use a generic Python-object serializer. A separate
trusted-only checkpoint format can be reconsidered if a concrete need emerges.

The chosen direction is an OS-native sandbox backend; the particular APIs and
supported platforms remain open.

Other details that remain open:

- Supported sandbox APIs and platform-specific numeric resource-limit defaults.

