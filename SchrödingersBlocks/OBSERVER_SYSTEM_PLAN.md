# Π Observer System Plan

## Status

This document records the architectural plan for Π Observer. It defines
contracts, responsibilities, invariants, and implementation boundaries. It
does not describe or provide an implementation.

## Purpose

Observer is the primary read-path of Π. It provides perception, introspection,
analysis, explanation, search, traversal, and view-model generation for graphs
that already exist.

Blocks hold state. Wires express relationships. Mesh organizes graph structure.
Flux governs change. Annals records history. Runtime executes behavior.
Observer understands all of these systems.

Observer exists to answer:

- What exists?
- How is it connected?
- Why did this change?
- What depends on this?
- What can this affect?
- What happened?
- What is likely to happen if something changes?

Observer serves human operators, user interfaces, command-line tools, and
autonomous agents.

## Core Principle

Flux is the write-path of Π. Observer is the read-path of Π.

All graph mutation flows through Flux. All graph understanding flows through
Observer.

This separation ensures that introspection, search, traversal, and explanation
cannot directly mutate graph state.

The conceptual model is:

```text
Block      = State
Wire       = Relationship
Mesh       = Structure
Flux       = Change
Annals     = Memory
Runtime    = Action
Observer   = Understanding
```

Observer derives knowledge from existing state. It does not own state and does
not create reality within Π.

## Scope

### Observer Responsibilities

Observer is responsible for:

- Entity inspection
- Graph search
- Graph traversal
- Dependency analysis
- Impact analysis
- Historical analysis
- Relationship discovery
- Reference tracking
- System statistics
- Graph and history visualization support
- Runtime and job analysis
- Agent perception interfaces
- Human-readable explanation

### Explicitly Out of Scope

Observer is not responsible for:

- State mutation
- Flux transition application
- Fork creation or modification
- Payload serialization
- Operation registration
- Code or operation execution
- Permission grants or revocation
- Runtime job control
- Rendering pixels or terminal/UI layout
- Snapshot persistence

Any operation that changes graph, runtime, permission, or snapshot state must
remain owned by its existing subsystem.

## Architectural Position

```text
                Observer
                    ▲
                    │
      ┌─────────────┼─────────────┐
      │             │             │
   Annals         Mesh         Runtime
      │             │             │
      └─────── Flux ──────────────┘
                │
                │
             Pair
         (Block/Wire)
```

Observer may read from:

- Pair entities and payload state
- Mesh membership and structure
- Flux change records and causality
- Annals histories, lineage, and ancestry
- Runtime registries and bounded job records
- Payload summaries and registered reference types
- Existing permission metadata

Observer must not call mutating APIs, transaction APIs, setters, execution APIs,
or fork merge APIs as part of a read.

## Design Rules

1. **Read-only:** Observer must never mutate graph or runtime state.
2. **No execution:** Observer must not invoke code, transition outcomes,
   operations, Possibilities, or runtime jobs.
3. **Permission-aware:** Every result must respect entity and reference
   observation permissions.
4. **No fabrication:** Summaries and explanations must be derived from existing
   state or clearly identified as uncertainty or unknowns.
5. **Stable ordering:** Identical graph state and identical inputs must produce
   deterministic result ordering.
6. **Identity-preserving:** Results must identify entities by stable IDs and
   preserve typed entity references.
7. **Cycle-safe:** Traversal and closure algorithms must terminate for cycles
   and shared descendants.
8. **Snapshot-stable:** An analysis should describe one graph snapshot unless
   explicitly requested to follow separate time points.
9. **View-model separation:** Observer returns structured view models; CLI,
   UI, or agent presentation layers decide how to render or narrate them.
10. **Preferred perception interface:** UI and agent systems should query
    Observer instead of exposing or scanning the entire Mesh directly.

## Public Concept

Observer can be modeled as a read-only facade over a Mesh and its related
subsystems:

```text
observer.inspect(entity)
observer.find_blocks(criteria)
observer.find_wires(criteria)
observer.search(criteria)
observer.ancestors(entity)
observer.descendants(entity)
observer.path(source, destination)
observer.neighborhood(entity)
observer.dependencies(entity)
observer.impact(entity)
observer.history(entity)
observer.timeline(entity)
observer.explain_change(event)
observer.explain(entity)
observer.explain_mesh(mesh)
observer.explain_runtime(runtime)
observer.statistics(mesh)
observer.view_tree(root)
observer.view_graph(root)
observer.view_history(entity)
```

The exact API form is implementation-dependent. The contracts below define
required behavior, not a mandated Python signature or transport.

## Implementation-Oriented Contracts

This section closes the gap between architectural responsibilities and a
buildable plan. It does not prescribe a concrete language, module, or code.

### Observer Context

Every analysis should receive an immutable context containing:

- Mesh or snapshot scope
- Observation principal or capability context
- Snapshot identity
- Snapshot consistency mode
- Maximum traversal depth
- Maximum result count
- Maximum relationship count
- Maximum history event count
- Maximum explanation length
- Stable ordering mode
- Result format

If no explicit scope is supplied, implementation should use the caller's
current visible Mesh. It should not silently widen scope to all loaded Meshes.

A context is valid for one read operation or one explicitly grouped set of
read operations. It must not store mutable graph state or become a long-lived
cache of live values.

### Query Envelope

Every top-level query should return a common envelope:

```text
ObserverResult
  status
  scope
  snapshot
  data
  evidence
  omissions
  truncation
  warnings
  diagnostics
```

Recommended status values:

- `ok`: The complete requested operation finished within limits
- `partial`: Usable results were returned, but data was omitted or truncated
- `not_found`: No entity or evidence matched the requested scope
- `permission_denied`: The requested entity or scope is not observable
- `invalid_request`: Required inputs or limits are invalid
- `unsupported`: The query is outside a supported Observer domain
- `incomplete_snapshot`: The supplied snapshot lacks required graph evidence
- `analysis_limit`: The operation stopped due to a configured resource limit

The envelope must distinguish "not found" from "not observable." A caller must
not infer that a permission-denied entity does not exist.

### Stable Entity IDs

All graph, history, and runtime references should retain stable typed IDs.

```text
BlockRef:
  kind = "block"
  id

WireRef:
  kind = "wire"
  id

EventRef:
  kind = "event"
  id

PossibilityRef:
  kind = "possibility"
  name_or_id

OperationRef:
  kind = "operation"
  operation_id

JobRef:
  kind = "execution_job"
  id
```

IDs are opaque strings for clients. Clients must not construct graph semantics
by parsing ID prefixes or numeric suffixes.

### Entity Summary Shape

Block and Wire summaries should use explicit structures rather than free-form
dicts:

```text
BlockSummary
  reference
  payload
  history
  relationships
  ancestry
  possibilities
  influence
  mesh
  runtime

WireSummary
  reference
  source
  destination
  relationship_kind
  relationship_metadata
  endpoint_values
  history
  ancestry
  influence
  mesh
```

The nested structures should be optional, but their omission reason should be
explicit. A missing field must not be confused with an empty collection.

### Reference Resolution

Before resolving a typed reference, Observer should perform this sequence:

1. Validate the typed reference.
2. Verify that the reference belongs to the supplied scope.
3. Verify that it refers to a known entity or artifact.
4. Verify direct observation permission.
5. Return an observable entity summary or a permission-safe unresolved record.

Block references and Wire references must remain typed. Converting a reference
to a raw ID without kind information is invalid.

Reference resolution must not:

- Add missing entities to the Mesh
- Register aliases
- Activate payload adapters
- Deserialize content
- Invoke code

### Payload Observation

Payload summaries should be generated through existing registered summary
functions or adapters. Observer must not call arbitrary object methods, custom
string conversions, or renderers for untrusted objects.

If a registered summary is unavailable, Observer should use a bounded generic
summary:

- Kind
- Python or registered type name
- Memory/process locality status
- Redaction status
- Serialized representation availability

Object summaries must never require:

- Attribute enumeration from an arbitrary object
- `eval`
- `exec`
- Import resolution
- Network access
- Filesystem access
- Iteration over a potentially unbounded live collection

Large structured values should use explicit truncation metadata rather than
complete in-memory expansion.

## Inspection Implementation Plan

### Block Inspection Sequence

For a requested Block:

1. Resolve the Mesh member and verify observation permission.
2. Read an immutable payload summary or mark it unavailable.
3. Read direct incoming and outgoing Wires.
4. Read direct containment relationships.
5. Read history length and bounded event summaries.
6. Read ancestry and lineage summaries.
7. Read Possibility summaries without evaluating them.
8. Read Influence observation metadata only.
9. Attach runtime metadata only when an existing runtime scope is supplied.
10. Assemble direct relationships and navigation references.

The inspection result must not recursively include every payload reference,
contained descendant, or historical target unless separately requested.

### Wire Inspection Sequence

For a requested Wire:

1. Resolve the Mesh member and verify Wire observation permission.
2. Read source and destination typed references.
3. Verify direct endpoint observability.
4. Read relationship kind and relationship metadata.
5. Read the Wire's bounded value summary.
6. Read endpoint value summaries only if permitted.
7. Read bounded history information.
8. Read transmission direction and bidirectionality metadata.
9. Assemble navigation references.

Endpoint values are a derived view; Observer must not modify `source_value`
or `destination_value` fields.

## Search Implementation Plan

### Criterion Resolution

Search criteria should be normalized before graph traversal.

```text
SearchCriteria
  entity_kinds
  ids
  payload_kinds
  payload_type_names
  relationship_kinds
  relationship_metadata
  reference_targets
  ancestry_targets
  history_event_ids
  possibility_names
  operation_ids
  runtime_job_ids
  metadata
  text_terms
  scope
  limit
  cursor
```

Text terms should be search over bounded, explicitly indexed summaries. They
must not execute payload conversions or inspect arbitrary object internals.

### Candidate Selection

Candidate selection should proceed in bounded stages:

1. Restrict to the supplied scope.
2. Filter entity kind.
3. Filter exact IDs.
4. Filter relationship or reference criteria.
5. Filter payload kind and type.
6. Filter metadata and ancestry.
7. Filter history and runtime criteria.
8. Verify permissions.
9. Apply text criteria.
10. Sort and paginate.

No later stage should relax earlier scoping or permission restrictions.

### Match Ordering

Stable match ordering should use:

1. Entity kind
2. Stable entity ID
3. Relationship kind
4. Match field priority
5. Lexical field value

For cursor pagination, the cursor should be derived only from stable keys and
the original normalized query. Cursor contents must not depend on memory IDs,
live object state, or a mutable result set.

## Traversal Implementation Plan

### Traversal Record

Each traversed step should retain:

```text
TraversalStep
  source
  wire
  destination
  relationship_kind
  direction
  depth
  cycle
```

### Neighbor Contract

For a Block or Wire:

- `outgoing`: Wires whose source is the entity
- `incoming`: Wires whose destination is the entity
- `ancestors`: Source entities of incoming Wires
- `descendants`: Destination entities of outgoing Wires

For recursive Wire endpoints, the same identity-aware traversal applies.

### Path Search

Paths should:

- Require explicit source and destination membership
- Follow only permitted and relevant Wires
- Avoid revisiting entity identity within a path
- Return the shortest valid path by number of entities or hops
- Tie-break equal paths by stable Wire and entity IDs
- Return all bounded alternatives only if requested

The shortest-path limit must include at least:

- Maximum depth
- Maximum visited nodes
- Maximum edges
- Maximum number of paths

For an unrestricted impact or dependency closure, cycle-safe identity sets
replace path enumeration.

### Containment Traversal

Containment should follow only outgoing Wires with:

- `relationship_kind == "contains"`
- Observable Wire
- Observable destination

The result should include:

- Root
- Contained entities in stable traversal order
- Internal Wires
- Boundary Wires
- Shared descendants
- Cycle references

Internal Wires are Wires whose source and destination are both in the closure.
Boundary Wires have only one endpoint in the closure.

## Dependency Implementation Plan

### Dependency Edges

Dependencies should be represented as typed edges:

```text
DependencyEdge
  source
  target
  kind
  direct
  required
  evidence
  status
```

Dependency kinds should include:

- `payload_reference`
- `wire_endpoint`
- `containment`
- `operation_input`
- `operation_argument`
- `possibility_context`
- `lineage`
- `historical_causality`
- `runtime_snapshot`

Required status should be used only for a graph fact that explicitly establishes
the dependency. Optional status should be used for a possible context,
Possibility, or inferred historical relationship.

### Closure Algorithm

Dependency closure should:

1. Seed the requested entity.
2. Discover direct dependencies.
3. Sort direct dependencies deterministically.
4. Add one dependency at a time.
5. Track visited identities globally.
6. Revisit no entity except to record an alternative evidence edge.
7. Stop at depth, node, edge, or result limits.
8. Label unresolved and permission-blocked targets.

Graph edges and evidence edges are distinct. One target may have multiple
dependency paths or kinds.

## Impact Implementation Plan

### Impact Evidence Levels

Impact evidence should use explicit levels:

- `direct_structural`
- `direct_reference`
- `declared_operation`
- `declared_possibility`
- `historical_precedent`
- `transitive_structural`
- `transitive_reference`
- `unknown`
- `permission_blocked`

`historical_precedent` must never be converted to a claim that the same change
will occur again.

### Impact Expansion

Impact expansion should begin with:

- Incoming Wires
- Outgoing containment targets
- Payload references targeting the entity
- Operation descriptors declaring the entity as input
- Historical downstream effects
- Runtime snapshot membership

Transitive expansion follows incoming and containment relationships plus
explicit references, but does not follow operation outcomes or execute
Possibilities.

Every impact node should retain a first-order evidence path or a bounded set
of evidence paths. If multiple paths exist, they remain separate rather than
being collapsed into one vague "affected" result.

## Historical Implementation Plan

### Event Normalization

Each historical event should be normalized into:

```text
ObservedEvent
  id
  sequence
  timestamp_or_none
  source
  destination
  wire
  possibility
  cause
  effect
  before
  after
  influence
  participant_ids
  lineage
```

The normalized view must preserve unavailable data as `unknown`, not replace it
with fabricated zero values or an empty state.

### Timeline Merge

When timeline candidates exist across multiple entities:

1. Use explicit event order if present.
2. Use event numeric sequence as a tie-breaker.
3. Use stable event IDs as the final tie-breaker.
4. Deduplicate the same event ID.
5. Preserve source scope in evidence.

If event timestamps are not available or conflict with sequence evidence,
Observer should prefer sequence evidence and mark the timeline as sequence-
based.

### Narrative Reconstruction

Change explanation should use only this source priority:

1. Stored cause/effect record
2. Stored participant event data
3. Wire and endpoint evidence
4. Historical `before`/`after` snapshots
5. Explicit graph relationship
6. Clearly labeled inference

Observer must not derive a narrative from a Possibility unless that
Possibility was present in the event record or explicitly supplied as
historical evidence.

### Explanation Limits

An explanation should include bounded counts for:

- Cited evidence
- Omitted evidence
- Relationship hops
- Timeline events
- Dependency nodes
- Impact nodes

Longer context should be exposed through navigation IDs, not appended as
unbounded prose.

## Statistics Implementation Plan

### Metrics as Records

Each metric should be a typed record:

```text
Metric
  name
  value
  unit
  scope
  completeness
  excluded_count
  limit
```

Numeric metrics should not mix live and snapshot values. A statistics request
should identify whether each metric describes:

- The complete scope
- The visible scope
- A bounded sample
- A snapshot
- A permission-filtered view

### Graph Metric Definitions

- **Block count:** Observable members with Block kind
- **Wire count:** Observable members with Wire kind
- **Payload distribution:** Observable payload kind counts
- **Relationship distribution:** Observable Wire count by relationship kind
- **Average connectivity:** Directed direct Wires divided by observable members
- **Containment depth:** Maximum cycle-safe outgoing `contains` depth
- **Reference count:** Resolvable, unresolvable, external, and blocked counts
- **History event total:** Sum of observable event records with duplicate event
  IDs removed
- **Cycle presence:** Whether cycle-safe traversal detects an entity identity
  reachable through a nonempty relationship cycle

When a metric cannot be calculated completely, implementation should preserve
a numeric partial value plus an explicit completeness record rather than falsely
reporting a total.

## View Model Implementation Plan

View models should be normalized independent of layout library and terminal
width.

### Tree View Model

```text
TreeView
  root
  nodes
  edges
  depth
  cycle_nodes
  shared_nodes
  omissions
  truncation
```

### Graph View Model

```text
GraphView
  nodes
  edges
  relationship_kinds
  omitted
  truncation
  coordinate_hint
```

Coordinates are hints only. A presentation layer may ignore them.

### History View Model

```text
HistoryView
  entity_or_scope
  snapshot_nodes
  event_nodes
  causal_edges
  lineage_edges
  omissions
  ordering
```

All view-model edge endpoints must be typed references to nodes in the view
model or explicit navigation references.

## Runtime Observation Plan

Runtime observation should read bounded terminal records and in-memory job
metadata without exposing live process handles.

Runtime view records should include:

- Job ID
- Job state
- Start/completion timestamps
- Operation descriptor summary
- Snapshot scope summary
- Requested capability names
- Configured limits
- Output truncation
- Log truncation
- Error category
- Result payload summary

Observer must not expose:

- OS process IDs
- Raw process objects
- Working directory secrets
- Environment variables
- Host credentials
- Unbounded terminal logs
- Internal worker paths

Runtime analysis should be unsupported or return `incomplete_snapshot` if the
snapshot context cannot explain a result record.

## Common Result Requirements

Every entity-bearing result should be machine-readable and stable.

### Entity Reference

An observed entity reference should contain:

- Typed kind: `block` or `wire`
- Stable entity ID
- Mesh scope
- Observation status

If an entity cannot be observed, it should be omitted from a collection or
represented by a permission-safe unresolved reference. It must not be replaced
with guessed payload or relationship data.

### Payload Summary

A payload summary must distinguish:

- Payload kind
- Human-readable summary
- Stable reference information
- Whether source content is complete, summarized, opaque, or unavailable
- Media or code metadata when applicable

For arbitrary Python objects, unknown binary content, or non-serializable values,
Observer must report opacity rather than claiming a complete representation.

### Evidence

Explanations and historical narratives should retain evidence references:

- Source entity ID
- Destination entity ID
- Wire ID when relevant
- Event ID
- Possibility ID/name
- Cause ID
- Effect ID
- Ancestry or dependency edge
- Runtime job or snapshot ID when relevant

Evidence distinguishes interpretation from directly observed graph state.

## Inspection

Inspection answers: “What is this entity?”

### Block Inspection

Block inspection should report:

- Identity
- Payload kind and payload summary
- Current value summary
- History and event count
- Contained descendants
- Incoming and outgoing Wires
- Payload references
- Ancestry and lineage
- Inheritance
- Possibilities
- Influence and observation permissions
- Mesh membership
- Runtime metadata when the Block participates in runtime state

Example:

```text
Block B42

Payload:
CodeArtifact

History Events:
12

Contained Descendants:
3

Outgoing Relationships:
5

Incoming Relationships:
2
```

### Wire Inspection

Wire inspection should report:

- Identity
- Source and destination IDs
- Relationship kind
- Relationship metadata
- Wire value, where applicable
- Current endpoint value summaries
- History and event count
- Ancestry and lineage
- Influence and observation permissions
- Recursive neighbors
- Transmission direction and bidirectionality information

### Inspection Boundaries

Inspection must not expand references recursively unless requested. It should
provide direct relationships and bounded summaries, with navigation targets
for deeper queries.

Inspection must not return restricted payload content merely because it reports
a restricted entity's identity or relationship.

## Search

Search locates entities within a Mesh or bounded graph scope.

### Criteria

Search criteria may include:

- Entity kind
- Payload kind
- Payload summary or registered adapter type
- Relationship kind
- Relationship metadata
- Block or Wire ID
- Reference target
- Ancestry
- Containment
- History event ID
- Cause or effect data
- Possibility name or ID
- Operation ID
- Runtime job ID
- Metadata
- ID prefix or exact ID

### Search Contract

Search must:

- Restrict results to the supplied Mesh or subgraph scope
- Respect observation permissions before returning an entity or payload
- Match against stable, typed fields rather than rendered text alone
- Preserve stable entity-ID ordering within equal-match groups
- Return pagination or bounded collection metadata for potentially large graphs
- Provide result type, identity, summary, and navigation context
- Never execute payload code or operation descriptors to determine a match

Unknown criteria names or unsupported criterion types must be reported as
invalid search input, not silently ignored.

### Suggested Result Shape

```text
SearchResult
  query
  scope
  matches
  next_cursor
  omitted_for_permissions
  omitted_for_truncation
```

The omitted counts should not expose restricted identities or payload details.

## Traversal

Traversal follows graph relationships without modifying state.

### Supported Operations

- `ancestors(entity)`
- `descendants(entity)`
- `outgoing(entity)`
- `incoming(entity)`
- `path(source, destination)`
- `neighborhood(entity, depth)`
- `contained_subgraph(root)`
- `ancestry(entity)`
- `lineage(entity)`

### Traversal Rules

- Traversal requires membership in a supplied Mesh unless an approved cross-Mesh
  view is explicitly requested.
- Traversal follows explicit identities and relationships.
- Containment uses outgoing Wires with relationship kind `contains`.
- Wires may connect Blocks or other Wires.
- Traversal must be cycle-safe.
- Shared descendants must appear once in closure results.
- Traversal must distinguish structural direction from transmission direction.
- Traversal must preserve a path's ordered Wires and entities.
- Multiple paths should be deterministically ordered.
- If no path exists, the result should report no path rather than an empty
  traversal with ambiguous success.

### Observation Permission

An inaccessible entity or Wire must stop traversal for that branch. Observer
must not use inaccessible endpoint IDs or metadata to infer hidden relationships.

## Dependency Analysis

Dependency analysis identifies what an entity relies upon.

Dependencies may include:

- Block payload references
- Wire references
- Containment ancestors
- Operation input references
- Operation descriptor arguments
- Wire source/destination endpoints
- Possibility dependencies
- Historical causality inputs
- Runtime snapshot inputs

### Dependency Contract

Dependency results should classify each relationship:

- Direct or transitive
- Structural, payload, behavioral, historical, or runtime
- Required or optional
- Observed or unresolved
- Permission-blocked or outside the scope

Dependency analysis must never evaluate a Possibility or operation. It reports
declared or historical relationships only.

## Impact Analysis

Impact analysis identifies what may be affected by a change.

Potential impact traverses:

- Containment relationships
- References
- Operation input descriptors
- Execution dependencies
- Incoming Wires
- Possibilities that declare entity context
- Historical downstream effects
- Runtime snapshot membership

### Impact Contract

Impact results must separate:

- Direct structural impact
- Direct reference impact
- Transitive potential impact
- Historical precedent
- Unknown or permission-blocked impact

"Likely" or "potential" language is allowed only when based on declared graph
relationships or observed history. It must not imply that an operation executed
or that the predicted change occurred.

Impact analysis never executes operations or Possibilities and never applies a
proposed transition.

## Historical Analysis

Observer converts Annals history into understandable, evidence-linked records.

### History

Entity history should include:

- Ordered snapshots
- Ordered events
- Cause records
- Effect records
- Possibility names
- Influences
- Participating IDs
- Wire IDs
- Event IDs
- Lineage and ancestry links

### Timeline

A timeline should merge and order the relevant entity event records by stable
event identity or sequence position. It must not reorder events merely based
on unpredictable object identity or memory address.

### Change Explanation

An explanation of a change should report:

- Before summary
- After summary
- Destination entity
- Source entity
- Wire used, if any
- Cause explanation
- Effect record
- Possibility used, if one was selected
- Event ID
- Contributing lineage

Example:

```text
Block B42 changed from Integer(5) to Integer(8)

Cause:
Wire W7 transmission

Possibility:
add_three

Event:
B42:E12
```

Historical summaries must state whether an explanation is:

- Directly recorded
- Reconstructed from cause/effect fields
- Inferred from graph structure
- Incomplete due to unavailable history or permissions

The explanation must preserve the distinction between an observed event and an
interpretation.

## Explanation

Explanation converts graph structure into human-readable understanding.

### Priorities

Explanation should prioritize:

1. Selected entity or change
2. Direct relationships and evidence
3. Relevant history
4. Dependencies or impact
5. Longer-range context

The result should remain bounded and lead to deeper Observer queries rather
than dumping the entire graph.

### Explanation Domains

- Entity explanation
- Mesh explanation
- Runtime explanation
- Change explanation
- Dependency explanation
- Impact explanation

### Narrative Contract

Narratives must:

- Cite stable evidence IDs
- Avoid claims that exceed available state
- Distinguish certainty, possibility, and unknown
- Be deterministic for identical graph state
- Prefer direct evidence over speculative reconstruction

## Statistics

Statistics provide aggregate graph information.

### Mesh Metrics

Observer may report:

- Block count
- Wire count
- Payload distribution
- Relationship-kind distribution
- Average connectivity
- Containment depth
- Reference counts
- History event totals
- Incoming/outgoing degree distribution
- Cycle count or cycle-presence indicator
- Observability counts
- Member scope and completeness

### Runtime Metrics

For runtime scopes, Observer may report:

- Job state distribution
- Active, terminal, cancelled, failed, and timed-out counts
- Execution snapshot scope
- Operation allowlist usage, if observed
- Recorded output or log truncation
- Execution limits

### Statistics Contract

Statistics must expose:

- Scope
- Snapshot or graph identity
- Metric names
- Values
- Units where applicable
- Collection completeness
- Permission exclusions
- Truncation limits

Aggregate counts must not reveal restricted entity details. Permission-restricted
entities may be excluded or counted only as an opaque excluded count.

## Visualization Support

Observer does not render. It produces structured view models for CLI, UI, and
agent consumers.

### Tree View

A tree view should contain:

- Root
- Ordered nodes
- Ancestor/Descendant edges
- Containment-only or all-relation mode
- Depth
- Payload summary
- Permission/omission metadata
- Cycle markers
- Shared-node markers

### Graph View

A graph view should contain:

- Nodes
- Directed or undirected edge descriptors
- Relationship kind
- Edge labels
- Source/destination IDs
- Layout-neutral coordinates, if any
- Hidden, truncated, or permission-blocked element metadata

### History View

A history view should contain:

- Entity or scope reference
- Ordered snapshot nodes
- Event nodes
- Cause/effect edges
- Possibility labels
- Branching or lineage paths
- Evidence references

The existing ASCII tree renderer can remain a presentation adapter over these
view models. It must not become the source of truth for graph analysis.

## Runtime Analysis

Observer may interpret runtime metadata and job records but must not control
runtime.

It may report:

- Job state and timestamps
- Operation ID and descriptor summary
- Requested capabilities
- Execution limits
- Snapshot scope
- Result summary
- Terminal error summary
- Log truncation state
- Cancellation state
- Active or terminal status

It must not:

- Start or cancel a job
- Modify grants
- Change an allowlist
- Invoke an operation
- Expand a snapshot scope
- Merge job results
- Bypass an isolation boundary

## Agent Perception

Agents should perceive Π through Observer.

Conceptually:

```text
agent.observe(...)
agent.search(...)
agent.trace(...)
agent.explain(...)
```

Agent-facing operations should delegate to the same read-only contracts as
human-facing operations.

### Agent Contract

Agent queries should be:

- Explicitly scoped
- Permission-aware
- Bounded
- Typed
- Evidenced
- Reproducible
- Free of hidden mutation

An agent must receive enough identity and relationship information to navigate
or request further observations, but need not receive the entire Mesh.

## Permission Model

Observation uses the existing `Influence.can_observe` policy and Mesh reference
checks.

Observer must:

- Check direct entity observability
- Check reference resolution observability
- Check traversal branch observability
- Hide restricted payload details
- Avoid leaking restricted IDs in aggregate search results unless the ID itself
  is already part of the caller's visible scope
- Return a permission-safe unknown or omitted status

Permission policy is not created or changed by Observer.

`can_modify`, `can_replicate`, and `can_execute` must never be used by Observer
to imply that a read operation grants write or execution authority.

## Snapshot and Consistency

Observer queries need a consistency rule.

The implementation plan should support:

- Live read against the current graph
- A graph snapshot supplied explicitly
- A contained subgraph snapshot
- A whole-Mesh snapshot
- A historical point inferred from event records

Observer must document whether a result is live or snapshot-based.

Live reads may observe a graph at multiple moments if the underlying graph
changes concurrently. For stable answers, a caller should request or receive
an explicit snapshot context.

Observer must not create a snapshot, fork, or copy by itself. It may consume
an existing snapshot or bounded graph view that another subsystem supplied.

## Determinism

For identical graph state and inputs, Observer should produce stable:

- Entity ordering
- Search ordering
- Traversal ordering
- Path ordering
- Metric values
- Explanation structure
- View-model node and edge ordering

Deterministic ordering should use:

- Stable entity IDs
- Relationship sequence/ID
- Event ID or sequence
- Explicit criteria
- Lexical tie-breakers only for equal stable keys

Observer must not use Python object memory IDs or hash iteration order as
visible ordering unless they are not part of the semantic output.

Where arbitrary live values are unrepresentable or object-specific summaries
vary by process, Observer must mark the summary as process-local or opaque.

## Error and Omission Model

Observer should distinguish:

- Entity not found
- Entity not a member of the scope
- Entity or payload not observable
- Reference unresolved
- Reference outside scope
- Unsupported search criterion
- Invalid depth or traversal limit
- Ambiguous entity ID
- Incomplete snapshot
- Analysis unavailable
- Rendering or explanation resource limit

No error should mutate state or imply success after partial observation.

Omissions should include:

- Count of omitted entities
- Count of omitted references
- Count of omitted history events
- Count of omitted runtime records
- Reason category

Reason categories should remain permission-safe.

## Relationship to Existing Systems

The current prototype establishes relevant integration points:

- `Block` and `Wire`: `Primitive/pair.py`
- Mesh membership and containment traversal: `Primitive/Mesh/mesh.py`
- Payload kinds and summaries: `Primitive/Payload/`
- Flux events and cause/effect records: `Primitive/Flux/delta.py`
- History: `Primitive/Annals/history.py`
- Ancestry and identity: `Primitive/Annals/`
- Influence permissions: `Primitive/Legacy/influence.py`
- Cause/effect models: `Primitive/Legacy/causality.py`
- Runtime jobs and policy: `Primitive/Runtime/`
- ASCII view: `Primitive/Mesh/tree_render_0.py`

Observer should compose these APIs rather than duplicate or replace their
models.

The earlier Inspector architecture remains a conceptual predecessor: it defined
selection, the six-lens orbit, and recursive navigation. Observer is the broader
read-only subsystem that can provide the Inspector with data.

## Proposed Package Boundary

A future implementation should keep Observer separate from mutation and runtime
subsystems.

A package-level organization might include:

```text
Primitive/Observer/
  inspection
  search
  traversal
  dependencies
  impact
  history
  explanation
  statistics
  view_models
  runtime
  facade
```

This is an architectural grouping, not a proposed implementation or import
contract.

Each component should depend on existing data types and read-only queries.
Observer components must not introduce alternate mutable copies of graph state.

## Planned Implementation Phases

### Phase 1: Read-only Facade

- Establish Observer scope and snapshot context
- Implement entity reference and payload summary contracts
- Implement Block and Wire inspection
- Implement Mesh membership checks
- Implement permission filtering

### Phase 2: Search and Traversal

- Implement typed search criteria
- Implement outgoing, incoming, ancestors, and descendants
- Implement cycle-safe neighborhood and path traversal
- Implement contained subgraph observation
- Implement stable ordering

### Phase 3: Dependency and Impact

- Add Block and Wire payload reference discovery
- Add containment dependencies
- Add direct and transitive dependency closure
- Add direct and transitive impact closure
- Add explicit observed, unresolved, and permission-blocked classifications

### Phase 4: History and Explanation

- Normalize history snapshots and event records
- Add timeline queries
- Add change explanations from Cause and Effect
- Add Possibility and Wire evidence
- Add bounded entity, Mesh, runtime, and change explanations

### Phase 5: Statistics and View Models

- Implement Mesh statistics
- Implement graph density and containment metrics
- Implement runtime job statistics
- Implement tree, graph, and history view models
- Adapt existing CLI rendering to consume view models

### Phase 6: Agent and Runtime Integration

- Provide agent-facing observation operations
- Integrate bounded runtime/job summaries
- Add explicit snapshot and scope parameters
- Preserve strict separation from runtime control and mutation APIs

## Consistency and Concurrency

Observer reads should define their consistency boundary before starting.

### Live Graph Reads

A live read should:

- Take the scope and permission context once
- Resolve the top-level entities once
- Report if graph membership or values change during the operation
- Avoid mixing graph generations in one closure unless changes are isolated
- Return `partial` or include a consistency warning for incomplete reads

Observer must not lock Flux or block normal graph mutation merely to preserve
a read result, unless a future implementation explicitly chooses that design.

### Snapshot Reads

A snapshot read should verify:

- Snapshot format and version
- Snapshot scope
- Required entity type IDs
- Reference remapping table
- Available history and runtime metadata
- Permission context validity
- Manifest completeness

Snapshot reads must not use live entities as silent replacements for missing
snapshot entities.

### No Caching of Mutated State

Any implementation cache must:

- Be read-only
- Be invalidated or versioned at graph-state changes
- Include scope and permission context in the cache key
- Never cache unrestricted summaries under a restricted principal
- Never serve live values under a stale snapshot identity
- Have bounded size and a defined eviction policy

If cache invalidation cannot be guaranteed, the implementation should default
to direct read of source state.

## Performance and Resource Limits

All potentially broad operations require limits:

- Maximum traversal depth
- Maximum visited entities
- Maximum visited Wires
- Maximum paths
- Maximum search matches
- Maximum history events
- Maximum payload summary size
- Maximum result byte size
- Maximum explanation length
- Maximum view-model nodes
- Maximum view-model edges
- Maximum runtime records

Limits must be visible in the result envelope. Truncation must not be reported
as a complete result.

Implementation should avoid:

- Recursive calls without an explicit depth and cycle guard
- Iterating every graph entity for exact-ID lookup
- Deep copying arbitrary payload values for inspection
- Rendering raw payload strings before bounded inspection
- Serializing arbitrary Python objects
- Recomputing a full closure for every node in a large view

Performance tests should include large linear graphs, wide graphs, shared
descendants, cycles, deeply nested containment, many internal Wires, restricted
entities, and large opaque payload summaries.

## Validation Matrix

The planned implementation should add focused tests for:

### Inspection

- Block with scalar payload
- Block with structured payload
- Block with reference payload
- Block with opaque Python payload
- Block with restricted observation
- Wire with Block endpoints
- Wire with Wire endpoints
- Shell Wire with unresolved endpoints

### Search

- Exact ID
- Payload kind
- Relationship kind
- Metadata criterion
- Reference target
- Permission-filtered match
- Unsupported criterion
- Pagination determinism
- Empty scope

### Traversal

- Direct ancestors and descendants
- Incoming and outgoing Wires
- Shared descendant
- Two-node cycle
- Self-referencing Wire
- Recursive Wire endpoint
- Containment-only closure
- Internal-Wire inclusion
- Boundary-Wire exclusion
- Multiple equal paths
- Depth and node limits

### Dependencies

- Direct Block reference
- Direct Wire endpoint
- Containment dependency
- Operation input dependency
- Unresolved reference
- Permission-blocked reference
- Transitive closure

### Impact

- Incoming Wire impact
- Containment impact
- Payload reference impact
- Historical impact evidence
- Permission-blocked impact
- Explicit result that no operation was executed

### History

- Scalar before/after event
- Structured before/after event
- Wire transmission event
- Possibility event
- Missing possibility
- Missing cause
- Missing effect
- Duplicate event ID
- Conflicting timeline sequence

### Statistics

- Empty Mesh
- Zero Wires
- Cycle-containing Mesh
- Payload distribution
- Relationship distribution
- Permission exclusions
- Partial snapshot
- Truncated metric collection

### View Models

- Containment tree
- Shared descendant tree
- Cycle marker
- Graph view
- History view
- Permission omission
- Result truncation

### Runtime

- Queued, running, and terminal jobs
- Cancelled job
- Failed job
- Truncated log
- Truncated result
- Missing snapshot
- Permission-restricted job summary

## Explicit API Preconditions

Before any analysis, implementations should validate:

- Scope is supplied or resolved
- Scope contains a supported graph form
- Requested entity belongs to scope
- Requested depth is nonnegative
- Requested result limits are positive
- Search criteria are typed and recognized
- Snapshot identity is present for snapshot reads
- Runtime reference is valid for runtime reads
- Permission context is present

Invalid preconditions return an invalid or permission-safe result; they must
not be converted into an all-graph query.

## Extensibility Rules

New graph relations or payload kinds should integrate through:

- Registered relationship-kind metadata
- Registered payload summary adapters
- Typed reference classes
- Stable evidence models
- View-model node and edge descriptors

They must not require Observer to understand custom Python classes or arbitrary
object internals directly.

Any future Observer extension should add a test case for:

- Permission behavior
- Deterministic ordering
- Cycle behavior
- Result limitation
- Snapshot behavior
- Failure or omission classification

## Acceptance Criteria

The Observer plan is complete when future implementation satisfies all of:

- Entity inspection includes stable identity and direct relationships
- Search is typed, scoped, permission-aware, and deterministic
- Traversal is cycle-safe and respects observation permission
- Dependency and impact results distinguish direct evidence from inference
- History explanations link back to event, Cause, Effect, and Possibility records
- Statistics state scope, completeness, and exclusions
- View models contain no rendering policy or mutation behavior
- Runtime analysis is read-only
- Agent operations delegate to the same Observer contract
- No Observer operation can mutate graph state or invoke code
- Identical state and input produce stable, reproducible ordering
- Live, snapshot, cache, pagination, omission, and resource-limit behavior is
  covered by focused tests

## Summary

Observer is Π's read-path:

```text
Observe without changing.
Explain without inventing.
Trace without executing.
Summarize without hiding uncertainty.
Perceive without owning state.
```
