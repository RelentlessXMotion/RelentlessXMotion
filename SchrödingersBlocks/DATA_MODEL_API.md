# SchrodingersBlocks Data Model API Reference

This reference describes the Python data-model implementation currently in
`The_Quantum_Tunnel/Primitive/`. It documents executable APIs, not every
architectural capability proposed in the design. The prototype is synchronous
and in-memory.

## Run commands

Run the end-to-end data-model demonstration from the project root:

```bash
python main.py
```

The demo creates a Mesh, two Blocks, a Wire, and two history-dependent
Possibilities. It transmits twice and prints the resulting Cause, Effect,
reachability, and Annals feedback.

Run the Quantum Tunnel tests from the project root:

```bash
python -m unittest discover -s tests/quantum_tunnel/primitive -t . -p 'test_*.py'
```

There is no separate command-line interface or command parser for the data
model. Applications use the Python classes and methods below.

Additional source-level demonstrations can be run from the project root:

```bash
python -m The_Quantum_Tunnel.Primitive.pair
python -m The_Quantum_Tunnel.Primitive.Mesh.cell
python -m The_Quantum_Tunnel.Primitive.Flux.delta
python -m The_Quantum_Tunnel.Primitive.Flux.transition
```

These print a Pair/lineage debug view, a recursive Cell graph, a scalar
DeltaRuntime sequence, and an older scalar Transition sequence respectively.
They are module demonstrations, not CLI subcommands or production workflows.

## System architecture

This diagram maps the Quantum Tunnel implementation, its demonstration, and its
dedicated tests. Solid arrows show implemented data flow; the dashed arrow
shows the fork snapshot passed to isolated execution.

```mermaid
flowchart TB
  subgraph QT["The_Quantum_Tunnel"]
    subgraph Primitive["Primitive"]
      Pair["pair.py<br/>Block + Wire"]

      subgraph MeshPkg["Mesh"]
        Mesh["mesh.py<br/>membership + traversal"]
        Renderer["tree_render_0.py<br/>graph rendering"]
        Cell["cell.py<br/>composite-cell prototype"]
      end

      subgraph PayloadPkg["Payload"]
        PayloadTypes["types.py<br/>payload values + references"]
        PayloadValues["values.py<br/>validation + snapshots + summaries"]
        Adapters["adapters.py<br/>trusted adapters"]
        Blobs["blobs.py<br/>memory + disk stores"]
      end

      subgraph FluxPkg["Flux"]
        Delta["delta.py<br/>validated state transitions"]
        Change["change.py<br/>change record"]
        Transition["transition.py<br/>transition prototype"]
      end

      subgraph AnnalsPkg["Annals"]
        History["history.py"]
        Identity["identity.py"]
        Lineage["lineage.py"]
        Metadata["metadata.py"]
      end

      subgraph LegacyPkg["Legacy"]
        Influence["influence.py<br/>permissions + influence"]
        Causality["causality.py<br/>cause + effect"]
        Inheritance["inheritence.py"]
        Possibilities["possibility.py"]
      end

      Serialization["Mesh/serialization.py<br/>versioned graph JSON"]

      subgraph ForkPkg["Fork"]
        ForkModels["models.py"]
        ForkSnapshot["snapshot.py<br/>copy + reference remapping"]
        ForkBundle["bundle.py<br/>save + load"]
        ForkMerge["merge.py<br/>approved result application"]
      end

      subgraph RuntimePkg["Runtime"]
        Execution["execution.py<br/>trusted + isolated execution"]
        Jobs["jobs.py<br/>job lifecycle + retention"]
        Policy["policy.py<br/>workspace grants"]
        Registries["registries.py<br/>code + operation + dependency"]
      end
    end
  end

  Host["Host caller<br/>approval callback + capability grants"]
  Demo["test.py<br/>scalar-flow demonstration"]
  QTests["tests/quantum_tunnel/primitive<br/>payload, pair, Mesh, serialization, fork, runtime"]

  Pair -->|registers with| Mesh
  Pair -->|holds| PayloadTypes
  Pair -->|updates through| Delta
  Pair -->|records history + metadata| History
  Pair --> Metadata
  Pair -->|uses permissions + lineage| Influence
  Pair --> Inheritance
  Pair --> Possibilities
  Mesh --> Renderer
  Cell --> Pair
  Cell --> Renderer
  Renderer --> PayloadValues

  PayloadValues --> PayloadTypes
  PayloadValues --> Adapters
  Adapters --> PayloadTypes
  Blobs --> PayloadTypes
  Delta -->|validates + snapshots| PayloadValues
  Delta --> Change
  Delta --> History
  Delta --> Influence
  Transition --> Delta
  Identity --> History
  Lineage --> History
  Metadata --> Identity
  Causality --> Influence
  Influence --> Causality

  Serialization -->|encodes| PayloadTypes
  Serialization -->|validates observation| Influence
  Serialization --> Mesh
  Serialization --> Pair

  ForkSnapshot -->|copies graph| Mesh
  ForkSnapshot -->|serializes fork| Serialization
  ForkSnapshot -->|remaps| PayloadTypes
  ForkSnapshot --> ForkModels
  ForkSnapshot --> Pair
  ForkBundle -->|persists| ForkModels
  ForkBundle --> Serialization
  ForkMerge --> ForkModels
  ForkMerge -->|applies changes through| Delta
  ForkMerge --> Mesh
  ForkMerge --> Pair
  ForkMerge --> PayloadTypes

  Execution -->|checks execute permission| Influence
  Execution -->|validates values| PayloadValues
  Execution --> Jobs
  Execution --> Policy
  Execution --> Registries
  Host -->|approval + grants| Execution
  ForkSnapshot -.->|snapshot input| Execution

  Demo --> Pair
  Demo --> Mesh
  Demo --> Possibilities
  QTests -.-> Pair
  QTests -.-> PayloadValues
  QTests -.-> Mesh
  QTests -.-> Serialization
  QTests -.-> ForkSnapshot
  QTests -.-> Execution
```

## Import paths

```python
from The_Quantum_Tunnel.Primitive.pair import Block, Wire
from The_Quantum_Tunnel.Primitive.Mesh.mesh import Mesh
from The_Quantum_Tunnel.Primitive.Flux.delta import DeltaRuntime
from The_Quantum_Tunnel.Primitive.Legacy import (
    Cause,
    Causality,
    Effect,
    Influence,
    Inheritance,
    Possibility,
    PossibilitySet,
)
from The_Quantum_Tunnel.Primitive.Annals.history import History
from The_Quantum_Tunnel.Primitive.Annals.identity import Ancestry
from The_Quantum_Tunnel.Primitive.Annals.lineage import Lineage
from The_Quantum_Tunnel.Primitive.Annals.metadata import Metadata
from The_Quantum_Tunnel.Primitive.Payload import (
    BinaryPayload,
    BlobReference,
    BlobStore,
    DiskBlobStore,
    BlockReference,
    CodeArtifact,
    OperationDescriptor,
    PayloadKind,
    WireReference,
    snapshot_payload,
    summarize_payload,
    validate_payload,
)
from The_Quantum_Tunnel.Primitive.Runtime import (
    CodeRegistry,
    ExecutionRuntime,
    ExecutionLimits,
    ExecutionJob,
    ExecutionJobState,
    IsolatedLinuxRuntime,
    OperationRegistry,
    TrustedLocalRuntime,
)
from The_Quantum_Tunnel.Primitive.Payload import (
    PayloadAdapter,
    PayloadAdapterRegistry,
    payload_adapter_registry,
)
from The_Quantum_Tunnel.Primitive.Mesh.serialization import (
    serialize_mesh,
    deserialize_mesh,
)
from The_Quantum_Tunnel.Primitive.Fork import (
    apply_fork_block_results,
    apply_fork_wire_results,
    create_contained_fork,
    create_whole_mesh_fork,
    load_fork_snapshot,
    save_fork_snapshot,
)
```

`Legacy` is the package name for Influence, inheritance, causality, and
possibility. `Inheritence` (misspelled) remains available as a compatibility
alias of `Inheritance`.

Graph serialization lives in `Primitive.Mesh.serialization`. `Primitive.Fork`
groups fork snapshots, bundles, and approved merges. `Primitive.Runtime` groups
execution, jobs, workspace policy, and registries; its package exports the
public API.

## Payload contract

`The_Quantum_Tunnel.Primitive.Payload` defines the payload types and validation
rules: `types` defines payload descriptors,
`blobs` stores binary content, `adapters` manages trusted Python-object
adapters, and `values` validates and snapshots payload values. `PayloadKind`
classifies scalar, structured, binary/media,
Block reference, Wire reference, code, operation, and trusted Python-object
values. `BinaryPayload`, `BlockReference`, `WireReference`, `CodeArtifact`,
and `OperationDescriptor` are explicit descriptors; constructing a code
artifact does not execute it.

`validate_payload(value)` accepts portable built-ins: `None`, booleans,
integers, finite floats, strings, lists, string-keyed dictionaries, and the
explicit descriptors. Raw bytes must be wrapped in `BinaryPayload`. Cyclic
containers, non-finite floats, and unsupported values are rejected. Set
`allow_python_objects=True` only for trusted local values; those objects are
opaque and are not portable. `snapshot_payload(value)` copies mutable built-in
containers while preserving opaque object identity; `summarize_payload(value)`
returns a safe concise display string.

`BinaryPayload` may hold inline bytes or a `BlobReference`. `BlobStore` is an
in-memory, content-addressed store that deduplicates bytes by SHA-256:
`BinaryPayload.from_bytes(data, media_type, blob_store=store)` stores the bytes
and retains a small reference, and `payload.read(store)` resolves it. Omitting
the store keeps the payload inline. Blob references require the corresponding
store and are not persistent by themselves. `DiskBlobStore(root)` provides a
host-controlled durable implementation: it writes content to one file per
SHA-256 digest, verifies persisted bytes on reads and with `verify_all()`,
deduplicates across store instances, and uses the same `put/get/len` API.

`Block.value` now accepts these payloads and trusted local Python objects.
Structured values are copied on construction, read, and assignment, and value
changes still use Flux. Opaque objects are held by identity and do not have
guaranteed copy, history, or persistence semantics. Trusted Python objects need
a `PayloadAdapter` for portable serialization and fork snapshots.

### Graph serialization

`serialize_mesh(mesh, *, blob_store=None, adapter_registry=...)` produces a
versioned JSON graph for current Blocks, Wires, relationships, and built-in
payloads. `deserialize_mesh(serialized, *, blob_store=None,
adapter_registry=...)` reconstructs a new Mesh. Stable IDs preserve shared
entities and cycles. Permissions and execution policy are not reconstructed;
the loader creates default local permissions and does not execute code.

Unadapted Python objects fail serialization. Registered
`PayloadAdapter(type_id, version, python_type, encode, decode, snapshot,
summarize)` instances can encode typed state for portable graph payloads.
The same adapter registry must be supplied for loading. Adapter IDs and
versions are included in the payload envelope.

### Fork snapshots

`create_contained_fork(mesh, root, include_history=True, ...)` copies the
root's outgoing-`contains` closure, including shared/cyclic contained entities
and every internal Wire. `create_whole_mesh_fork(mesh, ...)` explicitly copies
all Blocks and Wires in the Mesh. Both APIs require remappable references and
registered adapters for Python objects; external/current Block/Wire references
and unadapted objects fail instead of leaking source entities.

Each returned `MeshForkSnapshot` contains an isolated fork Mesh, its portable
graph JSON, and a host-only manifest. The manifest maps origin IDs to fork IDs
and fork IDs back to origin IDs. Historical IDs remain opaque provenance and
are stored in the manifest as safe history summaries. The manifest is not
exposed as live graph state and is required to validate any later result apply
step. `IsolatedLinuxRuntime` can execute approved inline Python code against a
`MeshForkSnapshot` on Linux hosts with Bubblewrap. It receives only the portable
fork graph JSON; the host manifest and origin IDs are not copied into the
worker. The worker uses a sanitized environment, an isolated PID/network
namespace, temporary writable `/work`, CPU/AS/NPROC limits, wall-time limits,
and bounded stdout/stderr. It does not expose the host workspace or user
environment.

Execution jobs expose `queued`, `starting`, `running`, `cancelling`,
`succeeded`, `failed`, `timed_out`, and `cancelled` states. `ExecutionLimits`
configures CPU, memory, wall time, process count, and output size. Declared
dependencies are fail-closed until dependency setup is implemented; oversized
worker output fails explicitly rather than returning truncated JSON.

`JobStore(root, max_log_bytes=65536, max_result_bytes=65536, max_records=100)`
persists versioned host-only terminal records. `save(job)` writes one
atomic JSON file per terminal job; `load(job_id)`, `list()`, and `delete(job_id)`
provide bounded retention access. Logs and oversized results are truncated with
explicit markers. Records contain state, result/error, timing, and bounded logs;
they do not contain fork graphs or host ID manifests. `IsolatedLinuxRuntime`
can accept `job_store` and automatically retains terminal code and operation jobs.

Isolated operation implementations are not yet transferable into the worker;
host callables without isolated source fail explicitly rather than silently
executing in the host process. Host registrations may provide
`isolated_source`, `entry_point`, and `dependencies`:

```python
registry.register(
    "demo.double@1",
    lambda value: value * 2,
    isolated_source="def run(value):\n    return value * 2\n",
    entry_point="run",
)
```

`IsolatedLinuxRuntime.invoke_operation()` checks the allowlist and execution
permission, resolves operation inputs through the source Mesh and then through
the fork manifest, and sends only portable arguments and the fork graph to the
worker. `DependencyRegistry.register(name, import_name=..., root=...)` declares
only host-preinstalled, importable dependency roots. It never installs or
downloads packages. Approved roots are mounted read-only under `/deps/<n>` and
added to the worker's sanitized `PYTHONPATH`; unregistered names fail before
execution. Fork result application remains a separate,
host-authorized Flux step.

`apply_fork_block_results(snapshot, changes, approve=callback)` is the explicit
merge API. `changes` maps fork-local Block IDs to proposed payload values.
The function validates the host manifest, rejects unknown or Wire IDs, remaps
fork-local Block/Wire references back to origin IDs, asks the approval callback,
and applies accepted values through `DeltaRuntime.interact`. Rejected results
do not mutate the source Mesh. The callback is mandatory and receives the
snapshot, fork Block ID, and remapped origin payload.

`apply_fork_wire_results(snapshot, changes={}, removals=(), additions=(),
approve=callback)` is the explicit Wire graph merge API. It can update existing
fork Wires, remove origin Wires, or add origin Wires from `ForkWireChange`
values. It validates every endpoint through the host manifest and asks for one
approval covering the graph summary before mutation.

`save_fork_snapshot(snapshot, path, blob_store=None)` writes an atomic,
versioned host-side JSON bundle containing the portable fork graph and host
manifest. `load_fork_snapshot(path, source_mesh=..., adapter_registry=...)`
reconstructs the fork and validates entity/manifest consistency. The manifest
is never written into the worker-visible graph. Disk blob references require
`DiskBlobStore` to be reopened at the bundle's recorded root.

## Typical interaction

```python
from The_Quantum_Tunnel.Primitive.Legacy import Possibility
from The_Quantum_Tunnel.Primitive.Mesh.mesh import Mesh
from The_Quantum_Tunnel.Primitive.pair import Block, Wire

mesh = Mesh()
source = Block(value=2, mesh=mesh)
destination = Block(value=0, mesh=mesh)
wire = Wire(source, destination)

wire.add_possibility(
    Possibility(
        name="add three",
        condition=lambda context: context["event_count"] == 0,
        outcome=lambda value: value + 3,
    )
)
event = wire.transmit()

assert destination.value == 5
print(event["cause"].explanation)
print(event["effect"].before, event["effect"].after)
```

## Entity model

### `Block`

Defined in `The_Quantum_Tunnel/Primitive/pair.py`.

```python
Block(
    value: Any = 0,
    *,
    mesh: Mesh | None = None,
    influence: Influence | None = None,
    ancestor: Any | None = None,
)
```

Construction assigns a generated `B<n>` ID, registers the Block with its Mesh,
and creates its Influence, PossibilitySet, History, Metadata, and ancestry
reference. Without an explicit Mesh, Blocks share a module-level default Mesh.
Without an explicit Influence, a Block is observable and modifiable.

| Member | Description |
|---|---|
| `value` | Current payload. Built-in mutable containers are copied on read and write; assigning a different value records a self-interaction through Flux. |
| `mesh`, `ancestry` | Mesh and the Mesh's shared Ancestry graph. |
| `influence` | Rules/capabilities used by Flux and inherited from a parent when supplied. |
| `possibilities` | The Block's `PossibilitySet`. |
| `history` | Annals `History`, initially containing `ID`, `Value`, and `events`. |
| `metadata` | A `Metadata` view of the Block's ancestry. |
| `inheritance` | Inheritance records attached through `inherit_from`. |
| `set_value(new_value)` | Sets `value`; it uses the same Flux path as direct assignment. |
| `inherit_from(ancestor) -> Inheritance` | Merges ancestor Influence, records an Inheritance object, and adds an ancestry edge. The ancestor must expose an `Influence`. |
| `add_possibility(possibility) -> None` | Adds a Possibility to the Block's set. |
| `link(ancestor, descendant, metadata=None)` | Adds an ancestry edge and returns its `Lineage`. |
| `repr(block)`, `str(block)` | Display the ID, and ID/safe payload summary respectively. |

### `Wire`

Defined in `The_Quantum_Tunnel/Primitive/pair.py`.

```python
Wire(
    source: Any,
    destination: Any,
    *,
    mesh: Mesh | None = None,
    influence: Influence | None = None,
    relationship_kind: str | None = None,
    relationship_metadata: Mapping[str, Any] | None = None,
)
```

Construction assigns a generated `W<n>` ID, merges endpoint Influences for its
default Influence, adds the Wire and endpoints to the Mesh, and records the
relationship. Both endpoints must expose `value` and `Influence` instances.
Endpoints must belong to the same Mesh; otherwise construction raises
`ValueError`. `relationship_kind=None` represents a generic relationship;
`"contains"` makes the source the container and the destination the contained
entity. Relationship metadata is separate from the Ancestry `metadata` view.

| Member | Description |
|---|---|
| `source`, `destination` | Connected endpoint entities. Blocks and Wires can both be endpoints. |
| `source_value`, `destination_value` | Endpoint value snapshots refreshed during transmission. |
| `value` | Wire-local scalar value; assigning a different value uses Flux self-interaction. |
| `relationship_kind`, `relationship_metadata` | Optional graph semantics and descriptive edge data, independent of transmission direction and permissions. |
| `mesh`, `ancestry`, `influence`, `possibilities`, `history`, `metadata` | Mesh, lineage, rules, possible actions, event history, and metadata. |
| `inheritance` | Initial Inheritance records from both endpoints to the Wire. |
| `add_possibility(possibility) -> None` | Adds a Possibility to the Wire's set. |
| `transmit(transition=None, *, possibility=None, explanation=None) -> dict` | Interacts from source to destination through this Wire; returns the event result described under Flux. |
| `reverse_values() -> Wire` | Requests two Flux interactions to exchange endpoint values. Both directions must be permitted; returns this Wire on success. |
| `repr(wire)`, `str(wire)` | Display the Wire ID, and the endpoints connected through it. |

## Legacy: Influence, inheritance, causality, possibility

### `Influence`

Defined in `The_Quantum_Tunnel/Primitive/Legacy/influence.py`.

Constructor fields:

```python
Influence(
    name="influence",
    visibility="internal",
    mutability="controlled",
    replication="conditional",
    can_observe=True,
    can_modify=False,
    can_replicate=False,
    affinity={},
    resistance={},
    propagation_rules=("lineage", "local"),
    connection_rules=("adjacent", "inherited"),
    observation_rules=("recorded",),
    lineage=(),
    metadata={},
    can_execute=False,
)
```

The empty mapping/list defaults shown in these reference signatures are created
per instance in the implementation.

| Call or field | Description |
|---|---|
| `merge(*others) -> Influence` | Returns a new Influence. Dict fields merge in order (later keys win), rule and lineage tuples are deduplicated in encounter order, and capability booleans combine with OR. |
| `applies_to(entity) -> bool` | Currently returns `entity is not None`; it does not inspect entity traits. |
| `create_cause(explanation, *, id=None, lineage=(), metadata=None) -> Cause` | Creates a Cause whose Influence is derived from this Influence. |
| `create_effect(before, after, *, cause=None, id=None, lineage=(), metadata=None) -> Effect` | Creates an Effect; when a Cause with Influence is supplied, the Effect inherits from it. |
| `as_dict() -> dict` | Returns a serializable-shaped dictionary; tuples become lists and dict fields are shallow-copied. |
| `bool(influence)`, `str(influence)` | Truth test and readable summary. |

Flux currently enforces `can_observe` and `can_modify`. Connection direction is
read from `connection_rules`: connections are treated as bidirectional unless
`directional` is present without `bidirectional`. Fields such as `visibility`,
`mutability`, `replication`, `can_replicate`, `affinity`, `resistance`,
`propagation_rules`, and `observation_rules` are stored but do not currently
change Flux execution. `can_execute` defaults to false and is checked by the
trusted local runtime; merging Influences combines this flag with OR like the
other capability flags.

### `Inheritance`

Defined in `The_Quantum_Tunnel/Primitive/Legacy/inheritence.py`.

```python
Inheritance(parent=None, child=None, lineage=(), metadata={})
```

- `chain`: read-only alias for `lineage`.
- `record() -> dict`: returns parent/child IDs when available, lineage IDs, and
  a shallow copy of metadata.
- `parent`, `child`, `lineage`, `metadata`: stored inheritance data.
- `str(inheritance)`: readable record representation.
- `Inheritence`: compatibility spelling that refers to the same class.

### `Possibility` and `PossibilitySet`

Defined in `The_Quantum_Tunnel/Primitive/Legacy/possibility.py`.

```python
Possibility(name, condition=None, outcome=None, metadata={})
PossibilitySet(possibilities=[])
```

| Call | Description |
|---|---|
| `possibility.evaluate(context=None) -> bool` | Runs the optional predicate with a context dictionary; no predicate means valid. |
| `possibility.apply(context=None) -> Any` | Validates the possibility, raising `ValueError` if invalid, then returns `outcome` as-is. It does not call a callable outcome. |
| `bool(possibility)`, `str(possibility)` | A Possibility is always truthy and has a readable name representation. |
| `set.add(possibility) -> None` | Appends a Possibility; duplicates are not filtered. |
| `set.valid(context=None) -> list[Possibility]` | Returns all entries whose conditions pass. |
| `set.choose(context=None, *, index=0) -> Possibility` | Returns a valid entry using `index % len(candidates)`; raises `ValueError` if none are valid. |
| `bool(set)` | True when the set contains at least one entry. |

During `DeltaRuntime.interact`, valid possibilities are gathered in participant
order: source, destination, then Wire. Flux selects the first valid one. If any
participant has registered possibilities but none are valid, the interaction
raises `ValueError` before changing state. A selected callable `outcome` is
called with the source value by Flux; a non-callable outcome becomes the
destination value.

### `Cause`, `Effect`, and `Causality`

Defined in `The_Quantum_Tunnel/Primitive/Legacy/causality.py`.

```python
Cause(explanation, lineage=(), metadata={}, id=None, influence=None)
Effect(before, after, lineage=(), metadata={}, id=None, influence=None)
Causality(cause=None, effect=None, explanation=None, lineage=(), metadata={})
```

- `Cause.record() -> dict`: returns kind, ID, explanation, lineage, metadata,
  and Influence as a dictionary.
- `Effect.record() -> dict`: returns kind, ID, before/after, lineage, metadata,
  and Influence as a dictionary.
- `Causality.record() -> dict`: returns nested Cause and Effect records plus
  lineage and metadata. If initialized with `explanation` and no Cause, it
  creates a Cause.
- `str(causality)`: readable record representation.
- If Cause or Effect is constructed without an Influence, `__post_init__`
  supplies one using its lineage.

## Mesh: graph membership and traversal

Defined in `The_Quantum_Tunnel/Primitive/Mesh/mesh.py`.

```python
Mesh()
mesh.add_block(block) -> None
mesh.add_wire(wire) -> None
mesh.resolve_reference(reference) -> Block | Wire
mesh.outgoing_wires(entity, *, relationship_kind=None) -> tuple[Wire, ...]
mesh.contained_subgraph(root) -> tuple[tuple[Entity, ...], tuple[Wire, ...]]
mesh.render(root, *, show_values=True) -> None
```

Blocks register with their selected Mesh at construction; Blocks without an
explicit Mesh share a module-level default. Wires inherit the common endpoint
Mesh or accept one explicitly, and cross-Mesh endpoints are rejected.
`resolve_reference` resolves a typed Block/Wire reference only within that
Mesh and checks the target's `can_observe` permission.

`outgoing_wires` filters by source and optional relationship kind.
`contained_subgraph` follows outgoing `"contains"` Wires cycle-safely from the
root, then includes every Wire whose endpoints are both in the discovered
subgraph; boundary Wires are excluded. `Mesh.render` remains a separate
renderer and prints an ASCII view rooted at a Block or Wire.

## Flux: state change and interaction

Defined in `The_Quantum_Tunnel/Primitive/Flux/delta.py`.

### Entity interaction: `DeltaRuntime.interact`

```python
DeltaRuntime.interact(
    source,
    destination,
    transition=None,
    *,
    wire=None,
    possibility=None,
    explanation=None,
) -> dict
```

This static method is the Flux path used by `Block.value`, `Block.set_value`,
`Wire.value`, and `Wire.transmit`.

1. Requires endpoint Influences and Annals Histories, and checks observation,
   modification, Wire propagation permission, and Mesh connectivity.
2. Builds the possibility context with `source`, `destination`, `wire`,
   `source_value`, `destination_value`, merged `influence`, `event_count`, and
   prior `history`.
3. Chooses an applicable Possibility or uses the supplied `transition`.
   Transition callbacks receive `source.value`; their return value becomes the
   destination value.
4. Creates Cause, Effect, and Causality records from merged Influence.
5. Updates the destination and the Wire endpoint snapshots, records the event
   and ancestry, and merges Annals feedback Influence into each unique
   participant.

The returned dictionary has these keys:

| Key | Value |
|---|---|
| `id` | Destination-local event ID, formatted `<destination-id>:E<n>`. |
| `change` | `Change(before, after)`. |
| `cause`, `effect`, `causality` | The generated historical artifacts. |
| `possibility` | Selected Possibility, or `None`. |
| `influence` | Effective merged Influence used by the interaction. |

When no Possibility or transition is supplied, Flux preserves the source value.
When a Wire is supplied, it must connect the requested endpoints in the
permitted direction. Without a Wire, distinct endpoints must be reachable over
directed Mesh adjacency.

### Scalar sequence: `DeltaRuntime`

```python
DeltaRuntime(state, transition)
```

This separate callback-driven mode is not the Block/Wire interaction path.

- `step() -> dict`: calls `transition(state)`, increments `phase_count`,
  records a `Change`, appends the phase to `history`, updates `annals`, and
  returns the phase dictionary (`number`, `events`, `change`).
- `run(phases) -> list[dict]`: calls `step` the requested number of times;
  negative `phases` raises `ValueError`.

## Annals: history, ancestry, metadata

### `History`

Defined in `The_Quantum_Tunnel/Primitive/Annals/history.py`.

```python
History(initial_state: dict[str, Any])
```

- `current_state -> dict`: returns a shallow copy of the current state.
- `transition(**changes) -> dict`: updates state, appends a state snapshot to
  `record`, and returns a shallow copy of that snapshot.
- `record_event(event) -> dict`: appends a shallow copy of the event to the
  state's `events` list through `transition`.
- `record`: public list of snapshots; History is also iterable, has `len()`,
  supports integer indexing, and has a readable `str()`.

Snapshots copy the outer state dictionary, not arbitrary nested values.

### `Ancestry` and `Lineage`

Defined in `The_Quantum_Tunnel/Primitive/Annals/identity.py` and
`The_Quantum_Tunnel/Primitive/Annals/lineage.py`.

```python
Ancestry()
Lineage(ancestor, descendant, metadata)
```

| Call or property | Description |
|---|---|
| `ancestry.add_ancestry(ancestor, descendant, metadata=None) -> Lineage` | Creates and stores an edge; updates ancestry History; returns the edge. |
| `ancestry.ancestors_of(obj) -> list` | Traverses edges backward to collect all ancestor objects. |
| `ancestry.descendants_of(obj) -> list` | Traverses edges forward to collect all descendant objects. |
| `ancestry.edges` | Stored `Lineage` edge list. |
| `ancestry.history` | History snapshots of edge IDs. |
| `lineage.record -> dict` | Property returning edge ID, ancestor/descendant IDs, and metadata. |
| `lineage.link` | Tuple `(ancestor, descendant)`. |
| `lineage.history` | History created with the edge. |
| `str(lineage)`, `repr(lineage)` | Readable edge representations. |

Traversal follows object identity, and visited tracking prevents an ancestry
cycle from looping indefinitely.

### `Metadata`

Defined in `The_Quantum_Tunnel/Primitive/Annals/metadata.py`.

```python
Metadata(obj, ancestry=None)
```

- `record -> dict`: property containing the object's ID and current ancestor
  and descendant IDs.
- `str(metadata)`: readable summary of `record`.

Unless supplied, Metadata uses the object's `ancestry` when available, or
creates a new Ancestry graph.

## Supporting and prototype APIs

These are present in the data-model tree but are not the central interaction
path.

### Trusted local runtime

Defined in `The_Quantum_Tunnel/Primitive/runtime.py`.

```python
TrustedLocalRuntime.execute_code(block, *, approve) -> Any
```

Execution requires `block.influence.can_execute` and an approval callback
returning exactly `True`. The callback receives the Block, its `CodeArtifact`,
and an explicit unsandboxed-execution warning; the caller must present this
information and obtain a deliberate user decision. The runtime executes only
inline Python source, in the host process with its current privileges. It
supports a `result` variable or a named no-argument entry point, validates the
returned payload, and never modifies the Block automatically. Registered
`code_id` lookup is available through a separate `CodeRegistry` allowlisted
by `allowed_code_ids`; dependency setup remains unimplemented. Sandbox
execution is provided only by `IsolatedLinuxRuntime`.

`OperationRegistry.register(operation_id, implementation, *,
isolated_source=None, entry_point="run", dependencies=())` registers trusted
application callables under IDs of the form `namespace.operation@major`.
`isolated_source` is the trusted source text used for a future/sandbox worker;
the host callable remains used by `TrustedLocalRuntime`. Duplicate or
unversioned IDs are rejected. `TrustedLocalRuntime` receives an
explicit `allowed_operation_ids` allowlist, empty by default;
`invoke_operation(block, *, approve)` requires both that allowlist and
`block.influence.can_execute`, then asks the approval callback before invoking
the registered callable with the descriptor's arguments and resolved input values
as keyword arguments. Inputs are resolved within the operation Block's Mesh
and require `can_observe` on each referenced entity. Argument/input name
collisions fail explicitly. Operation implementations also run unsandboxed.
Payloads cannot register or supply implementations.

`CodeRegistry.register(code_id, *, source, language="python",
runtime="python", entry_point=None, dependencies=())` registers trusted
Python source by ID. `TrustedLocalRuntime` and `IsolatedLinuxRuntime` accept
separate `code_registry` and `allowed_code_ids` settings. Code IDs are
default-deny and must be allowlisted before resolution. Registered code with
declared dependencies fails explicitly until dependency setup is implemented.

`WorkspacePolicy(workspace_id, allowed_operations=(), allowed_codes=(),
capability_ceiling=())` is the host-owned workspace policy object.
`allow_operation()`, `revoke_operation()`, `allow_code()`, and `revoke_code()`
manage host allowlists. `grant(grant_id, capabilities,
operation_id=None, code_id=None)` creates a per-run capability grant bounded by
the workspace ceiling. Requested capabilities outside the ceiling are rejected;
payloads and manifests cannot grant capabilities.

`require_grant()` validates an active grant and `revoke_grant()` revokes future
use and cancels registered isolated jobs associated with the grant.
`IsolatedLinuxRuntime` accepts `workspace_policy` and
`capability_grant_id`, and its code/operation methods accept an optional run
override. Workspace revocation and grant revocation are default-deny controls,
not UI behavior.

### `Change`

Defined in `The_Quantum_Tunnel/Primitive/Flux/change.py`.

```python
Change(before, after)
```

Stores `before` and `after` values. Flux returns it in each interaction result.

### `Cell`

Defined in `The_Quantum_Tunnel/Primitive/Mesh/cell.py`.

```python
Cell()
```

Creates a fixed sample recursive graph from six Blocks and several Wires.
`str(cell)` identifies the Cell and its final Wire. It has no general-purpose
builder methods or configurable constructor in the current implementation.

### `render_tree`

Defined by `TreeRenderer` in
`The_Quantum_Tunnel/Primitive/Mesh/tree_render_0.py`.

```python
render_tree(root, show_values=True) -> None
```

Prints an ASCII tree by following `source` and `destination` attributes. Wires
are labeled by ID and, when `show_values=True`, value within their horizontal
connectors. Blocks include their IDs and values in their labels when
`show_values=True`. The renderer accounts for label widths when spacing
endpoints, writes to standard output, and returns no rendered string. The
`render_tree` function remains as a compatibility wrapper.

### `Transition`

Defined in `The_Quantum_Tunnel/Primitive/Flux/transition.py`.

```python
Transition(initial_state)
```

This older example class increments numeric state; it is separate from the
data-model Flux interaction.

- `step()` increments and returns `state`.
- `run(phases)` returns the list of states produced by repeated `step()` calls.

### Internal implementation helpers

The following are used internally and are not intended as application entry
points:

- `Block._apply_flux_value(new_value)` and
  `Wire._apply_flux_value(new_value)` perform the low-level value write after
  Flux has validated and computed an interaction.
- `Ancestry._traverse(obj, *, reverse)` implements ancestor/descendant walks.
- `_record_value(value)` in `Legacy/causality.py` converts nested record values
  for Cause, Effect, and Causality output.

## Important behavior and limits

- Events are in-memory dictionaries. IDs are local to each destination
  (`<destination-id>:E<n>`), not globally allocated.
- Causes and Effects carry Influence and lineage, but do not own separate
  History instances.
- Annals feedback updates participant Influence metadata; it does not
  automatically create new Possibilities.
- `can_replicate` and other descriptive Influence fields are not yet enforced.
  `can_execute` is checked only by `TrustedLocalRuntime`, not by Flux.
- Persistence, concurrency control, removal operations, and a deny-overrides
  permission model are not implemented.
