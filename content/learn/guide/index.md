---
title: Programming guide
description: The conceptual path through Protos objects, state, control flow, concurrency, and authority.
---

# Programming guide

The Programming Guide follows the current **HEAD of Protos `main`** through
the live documentation reader. Each response is tied to one exact commit;
the website does not compile or maintain a second documentation copy.

The guide is non-normative: if guide prose and the applicable specification
disagree, the specification wins.

## Chapters

Start with the canonical [first-program walkthrough](/docs/document/docs/guide/first-program.md)
before working through the numbered chapters. It is generated from the same
locked Protos revision as the rest of the guide.

1. [Values and bindings](/docs/document/docs/guide/01-bindings-contexts-and-state.md)
2. [Objects](/docs/document/docs/guide/02-objects-delegation-and-composition.md)
3. [Functions and methods](/docs/document/docs/guide/03-closures-methods-and-receivers.md)
4. [Decisions and loops](/docs/document/docs/guide/04-control-flow-through-protocols.md)
5. [Collections](/docs/document/docs/guide/05-values-identity-equality-and-collections.md)
6. [Modules](/docs/document/docs/guide/06-modules-and-imports.md)
7. [Errors and cleanup](/docs/document/docs/guide/07-errors-handlers-ensure-and-resource-lifetime.md)
8. [Futures](/docs/document/docs/guide/08-futures-and-structured-concurrency.md)
9. [Parallel computation](/docs/document/docs/guide/09-isolated-parallel-execution.md)
10. [Actors](/docs/document/docs/guide/10-actors-actorrefs-and-groups.md)
11. [Files and I/O](/docs/document/docs/guide/11-process-io-filesystems-and-authority.md)
    — including what each launcher grants and Filesystem/Network examples
12. [Matching](/docs/document/docs/guide/12-matching-expressions.md)

To install and run Protos first, start with
[Try Protos](/docs/document/docs/guide/00-try-protos.md).

## Toolchain guides

- [Bundled Tools](/docs/document/docs/guide/tools/README.md)
- [The `protos` command line](/docs/document/docs/guide/tools/cli.md)
- [Language server](/docs/document/docs/guide/tools/language-server.md)
- [Package Tool](/docs/document/docs/guide/tools/package-tool.md)
- [Test Tool](/docs/document/docs/guide/tools/test-tool.md)

## Standard Library guides

- [Standard Library overview](/docs/document/docs/guide/library/README.md)
- [Regular expressions](/docs/document/docs/guide/library/regex.md)
- [Dates, times, and durations](/docs/document/docs/guide/library/datetime.md)
- [Structured logging](/docs/document/docs/guide/library/logging.md)
- [Text styling and encodings](/docs/document/docs/guide/library/text.md)
- [Semantic versions](/docs/document/docs/guide/library/semver.md)
- [HTTP/1.1](/docs/document/docs/guide/library/http.md) and
  [TLS client](/docs/document/docs/guide/library/tls.md)
- [Networking and name resolution](/docs/document/docs/guide/library/networking.md)
- [SQLite databases](/docs/document/docs/guide/library/sqlite.md)
- [C declarations and native libraries](/docs/document/docs/guide/library/ffi.md)
- [Cryptography](/docs/document/docs/guide/library/crypto.md)
- [Linear algebra](/docs/document/docs/guide/library/linear-algebra.md)
- [Runtime metadata](/docs/document/docs/guide/library/runtime.md) and
  [inspection](/docs/document/docs/guide/library/inspect.md)
- [Explicit foreign operations](/docs/document/docs/guide/library/interop.md)

## Java integration guides

- [Embedding Protos in a Java application](/docs/document/docs/guide/embedding/java.md)
- [Supplying application modules from Java](/docs/document/docs/guide/embedding/application-modules.md)
- [Foreign interoperability](/docs/document/docs/guide/interop/README.md)
- [Writing and registering an external provider](/docs/document/docs/guide/interop/custom-provider.md)
- [The `java:` provider fixture](/docs/document/docs/guide/interop/java-provider.md)
- [FFM provider: Portable JVM and Native Image](/docs/document/docs/guide/interop/ffm-provider.md)

The [source-style guide](/docs/document/docs/guide/SOURCE_STYLE.md)
and all canonical chapters are served from a resolved, immutable main-HEAD
snapshot. On GitHub publication or cache refresh, new chapters appear without
rebuilding the website.
