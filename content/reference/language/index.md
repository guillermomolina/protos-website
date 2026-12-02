---
title: Language reference
description: Canonical Protos Core v0.1 grammar and modular language specification.
---

# Language reference

This section links to the canonical Protos language specification from the
current **HEAD of `main`**. Each live view is bound to one exact commit.

The website does not become a second specification authority. Each live page identifies its canonical source and revision, and the
source document's own normative, informative, draft, or compatibility status
continues to apply.

## Entry points

- [Core Language Specification v0.1](/docs/document/spec/PROTOS_LANGUAGE_SPEC.md) —
  compatibility/navigation surface for Core v0.1.
- [Grammar](/docs/document/spec/PROTOS_GRAMMAR.md) — lexical rules, syntax, and mandatory
  lowering.

## Semantic specifications

- [Object model](/docs/document/spec/semantics/OBJECT_MODEL.md)
- [Callables](/docs/document/spec/semantics/CALLABLES.md)
- [Execution and control](/docs/document/spec/semantics/EXECUTION_AND_CONTROL.md)
- [Values and collections](/docs/document/spec/semantics/VALUES_AND_COLLECTIONS.md)
- [Modules](/docs/document/spec/semantics/MODULES.md)
- [Errors](/docs/document/spec/semantics/ERRORS.md)
- [Matching](/docs/document/spec/semantics/MATCHING.md)
- [Cryptography](/docs/document/spec/semantics/CRYPTO.md)
- [Passwords](/docs/document/spec/semantics/PASSWORD.md)
- [C interoperability](/docs/document/spec/semantics/FFI.md)
- [SQLite](/docs/document/spec/semantics/SQLITE.md)

## Concurrency

- [Futures and tasks](/docs/document/spec/concurrency/FUTURES_AND_TASKS.md)
- [Parallel execution](/docs/document/spec/concurrency/PARALLEL_EXECUTION.md)
- [Actors](/docs/document/spec/concurrency/ACTORS.md)
- [Distributed runtime](/docs/document/spec/concurrency/DISTRIBUTED_RUNTIME.md)

## I/O and authority

- [I/O core](/docs/document/spec/io/IO_CORE.md)
- [Process I/O](/docs/document/spec/io/PROCESS_IO.md)
- [Byte I/O](/docs/document/spec/io/BYTE_IO.md)
- [Text I/O](/docs/document/spec/io/TEXT_IO.md)
- [Filesystem](/docs/document/spec/io/FILESYSTEM.md)
- [Network](/docs/document/spec/io/NETWORK.md)
- [Clock](/docs/document/spec/io/CLOCK.md)
- [Entropy](/docs/document/spec/io/ENTROPY.md)
- [External processes](/docs/document/spec/io/EXTERNAL_PROCESS.md)
- [HTTP](/docs/document/spec/io/HTTP.md)
- [TLS](/docs/document/spec/io/TLS.md)

## Runtime model

- [Abstract runtime](/docs/document/spec/runtime/ABSTRACT_RUNTIME.md) — informative
  execution model; it does not independently redefine observable language
  behavior.

The canonical specification changelog remains available in the source
repository as historical material; it is intentionally not rendered as a
primary reference page. Contributor/agent instructions under `spec/AGENTS.md`
are likewise not language-reference content.

For a progressive explanation instead of normative reference material, use the
[Programming Guide](/docs/live/?family=guide).
