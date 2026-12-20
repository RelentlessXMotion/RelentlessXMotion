# Agent Fields

## Status

This document describes a conceptual model for agent context in Π. It is a
companion to the [Observer System Plan](./OBSERVER_SYSTEM_PLAN.md), not an
implementation specification. It introduces no new persistence or permission
mechanism.

## The Core Idea

An agent's behavior depends not only on what the system stores, but on which
identities, relationships, history, and state are available to that agent at a
given moment.

An **Agent Field** is the scoped, permission-aware, time-specific portion of
Π's world that an agent can perceive and, subject to separate authority, act
upon.

The field is not a memory database and not another container holding a copy of
the world. It is a way to describe an agent's situated perspective over
existing system state. Two agents may inhabit different fields over the same
underlying graph, and therefore form different context and behave differently.

```text
Shared Π world
  ├── Agent A's field: User, Project, Documents, Tasks, Goals
  └── Agent B's field: User, Project, Documents, Tasks, Goals, Financial Data
```

The difference is not necessarily a difference in reality. It may be a
difference in scope, permissions, time, or the observations requested so far.

## Why Relationships Matter

Facts alone rarely explain context. The connections among identities, events,
and state often determine what those facts mean.

For example, a relationship between two people may connect shared experiences,
conversations, expectations, and changes over time. That history can shape how
an agent interprets a new event. The relationship is therefore an important
organizing structure for context—but it is not a substitute for the underlying
entities, state, or event records.

In Π's terms:

- **Blocks** represent state and identities.
- **Wires** represent relationships.
- **Mesh** organizes graph structure and scope.
- **Flux** governs changes.
- **Annals** records history and lineage.
- **Observer** derives understandable, evidence-linked views of that structure.
- **An Agent Field** describes the portion of those views available to an agent.

Meaning can emerge from relationships and history, while the system keeps the
evidence explicit and traceable.

## Observer and Persistence

The Observer is not the mechanism that makes events persist. It is the
read-path through which people and agents can perceive and understand existing
state and history.

When an event occurs, the conceptual lifecycle is:

```text
event / requested action
        |
        v
Flux applies an authorized change
        |
        v
Annals records the resulting history and lineage
        |
        v
Observer exposes a scoped, evidence-linked view
        |
        v
the agent perceives and may request a further action
```

The exact write and history-recording responsibilities remain with the
existing systems. Observer must not create persistent history as a side effect
of reading, nor imply that a predicted or interpreted event actually occurred.
This preserves the existing separation: Flux and related write-path systems
change the world; Observer explains what can be observed about it.

## Fields as Boundaries of Perception

A field is defined by what an agent may observe, not by an assumption that the
agent receives the entire graph. Its effective boundary can depend on:

- The selected Mesh or snapshot scope
- The agent's observation permissions
- The time or snapshot being observed
- Query limits and the requested depth of exploration
- Which additional observations have been requested

An agent may have permission to influence something it cannot observe, or be
able to observe something it cannot change. Perception and authority are
related but distinct. A field must not silently expand an agent's permissions
or imply write or execution authority.

Likewise, an entity omitted from an agent's field is not necessarily absent
from Π. It may be outside the selected scope, unavailable in the snapshot, or
hidden by permissions. Agent-facing interfaces should preserve the distinction
between “not found” and “not observable.”

## Agent Interaction

Agents should receive enough stable identity, relationship, and evidence
information to navigate their field and request further observations without
being handed the entire Mesh by default.

An agent can move through its field by asking Observer to inspect an entity,
follow a relationship, review relevant history, or explain a change. Those
queries should remain scoped, permission-aware, bounded, and reproducible.
When an agent wants to change state, it should make a separate authorized
request through the appropriate write path.

This makes “the agent is walking through memory” a useful metaphor for the
experience, but not a literal claim about where data is stored. The agent
experiences a changing, navigable context; Π retains the state and history in
their owning systems.

## Design Principles

1. **One underlying world, multiple perspectives.** Fields describe views, not
   duplicated realities.
2. **Relationships provide context.** Preserve explicit entities, state, and
   provenance rather than hiding facts inside relationship records.
3. **Perception is scoped.** An agent receives only the field authorized and
   requested for that observation.
4. **Observation is read-only.** Queries do not create history or mutate Π.
5. **History has an owner.** Changes and their durable records belong to the
   write path and Annals, not to Observer.
6. **Visibility is not existence.** Restricted or out-of-scope information must
   not be presented as proof that something does not exist.
7. **Influence is not permission by implication.** Seeing, changing, and
   executing are distinct capabilities.
8. **Evidence precedes narrative.** Explanations identify recorded facts,
   reconstruction, inference, and unknowns distinctly.

## Working Definition

> **An Agent Field is the scoped, permission-aware, time-specific portion of
> Π's existing world that an agent can perceive and navigate, with any ability
> to influence that world governed separately by explicit authority.**

Schrödinger's Blocks describes the structure and history of the world.
Observer makes portions of that structure understandable. Agent Fields describe
which portions are available to a particular intelligence at a particular
moment.

## Open Questions

- Should an Agent Field be an explicit, named object, or only a conceptual
  description of an Observer context?
- How should the system represent a field that changes as new observations are
  requested, while keeping each individual analysis snapshot-consistent?
- Which parts of field scope should be chosen by the caller, inherited from an
  agent session, or constrained by policy?
- How should an agent communicate uncertainty when information is omitted for
  reasons it is not allowed to inspect?
