# Protos Website Agent Guidelines

## Repository purpose

`guillermomolina/protos-website` owns the public website implementation for
Protos. It is a companion repository, not the authority for Protos language
semantics or maintained canonical language documentation.

## Authority boundary

- `guillermomolina/protos` remains operational authority for formal Protos work
  and authoritative for language implementation, specification, maintained guide
  material, tutorials, examples, and design sources it owns.
- `guillermomolina/protos/spec` remains normative language and Standard Library
  authority.
- Canonical durable, non-normative Protos project records live in
  `guillermomolina/protos-project-docs:docs/project/**`.
- Website-local implementation, content presentation, deployment behavior, and
  website-local Issues remain owned by this repository.
- This repository may curate, render, index, style, navigate, and serve those
  sources. Canonical documentation is read at runtime, anonymously and
  read-only, from exact Git revisions of `guillermomolina/protos`; every served
  representation identifies the exact commit it was rendered from.
- Generated/materialized canonical Protos inputs must not be committed as a
  separately maintained content fork.
- Website work must not silently redefine Protos semantics.
- Formal Protos work coordinated from `guillermomolina/protos` must not be
  duplicated as an independent formal lifecycle here. When such work requires a
  durable project record, that record belongs in
  `guillermomolina/protos-project-docs`; website source, deployment evidence,
  and website-local documentation remain in this repository unless separately
  governed.

## Architecture

WEB016-B-C is the selected architecture. It supersedes the WEB001-B/F/G/H
Astro + Starlight static build, the Node-based build/production toolchain, the
NGINX/njs serving runtime, the website consumption of the VS Code TextMate
grammar, and the dual amd64/arm64 image publication. None of those remains a
supported or fallback production path.

- The website is one Protos Native Linux x86_64 process.
- The application is a Protos package (`package.toml`, `protos.lock`)
  with no external package dependencies. Source analysis is provided
  by the installed Protos Standard Library (I191).
- A RootActor owns application state and every resource capability: Network,
  Resolver, Timing, the confined Filesystem, an explicitly granted Clock used
  only for wall-clock requirements, TLS trust anchors, outbound request
  coordination, catalog snapshots, caches, D064 publications and fixed assets.
- HTTP is served by the Standard Library HTTP Host (`std:http/host`) with
  Workers created through the exported `Handler.makeHandler` factory. Routing
  and rendering are Worker-local; Workers never receive Network, Resolver,
  Filesystem, Timing or Clock.
- Actor communication uses ordinary transferable Protos data (Strings, Bytes,
  Arrays, Maps, ordinary records). Actor messages are never JSON-encoded, and no
  live resource, Closure, Future, TLS session, capability or resolved module
  reference is sent as message data.
- Source highlighting is native Protos highlighting through
  `std:source/highlight` from the installed Standard Library. The website
  maintains no Protos grammar and no TextMate/Shiki path.
- Standard Library API documentation (D064) is consumed from its independently
  published GHCR OCI artifact, selected by `protos-d064-publications.json` and
  verified by exact manifest and content SHA-256 digests. D064 provenance is
  never derived from the main documentation catalog revision.
- Strict revision and source provenance: documents are fetched only from exact
  admitted commit/tree/blob identities; no request can select a branch, tag,
  repository, URL or filesystem path.
- Production ingress is a private Traefik reverse proxy with external TLS
  termination. The application backend is never exposed as a public listener.
- The production image is Linux amd64 only, runs as a non-root user with
  read-only application files, contains no JVM and no Node process, and is
  built only from a verified Native distribution with explicit provenance
  (a locked development SNAPSHOT build or an explicit public prerelease).
- The registry workflow may publish a full commit-SHA tag for discovery, but a
  mutable tag is never deployment authority; deployment consumes an immutable
  manifest digest.
- Registry publication uses only the repository-scoped ephemeral
  `GITHUB_TOKEN` with `packages: write`; no personal access token is stored.
- The published container package must be anonymously readable before the
  publication workflow is considered successful.
- The public repository owns only portable build/serving/delivery behavior;
  routing, TLS, network names, host paths, credentials, and production
  orchestration remain private deployment concerns.
- No write authority from the website to `guillermomolina/protos`; upstream
  reads are anonymous and public.
- The runtime Filesystem grant is restricted to the prepared data directory.
- There is no playground or code execution of displayed source; any future
  code-executing playground is a separate security/deployment boundary.

## WEB016 implementation versus deployment

WEB016-C/D is the implementation slice: application code, tests, preparation
scripts and image/workflow contracts. WEB016-E remains the separate gate for
protected ingress acceptance, deployment and production cutover decisions.

Approved delivery contract:

- A verified Protos Native development SNAPSHOT distribution is an admitted
  website image input when its exact source revision and implementation
  version are selected by the committed `protos-runtime.lock.json`. Publishing
  a Protos language release is not a prerequisite for a runtime update.
- The `publish-image` workflow is authorized to build the Native distribution
  from that exact revision with the locked digest-pinned builder, construct
  the website image and publish it to GHCR automatically after pushes.
- Automatic registry publication is not authorization for deployment. The
  immutable manifest digest is the only deployment authority; production
  operations (including mafalda) remain manual and separately authorized.
- Exact source provenance, Linux amd64, non-root execution, read-only
  application files, no JVM or Node, the repository-scoped `GITHUB_TOKEN`,
  anonymous registry readability and no write authority to
  `guillermomolina/protos` remain mandatory.

## Working rules

- Keep the repository clean before applying generated bootstrap/patch launchers.
- Do not repair unrelated caller state.
- Stage files explicitly; do not use `git add -A` in automated publication.
- Do not force-push.
- Commit messages are a single line: no body and no AI attribution trailers
  (no `Co-Authored-By`, "Generated with", or similar).
- Pin third-party GitHub Actions to immutable full commit SHAs.
- Keep dependency locks committed (`protos.lock`, `protos-runtime.lock.json`).
- Do not commit prepared data; it is generated.
- Treat `tmp` as repository-local scratch; it may be a symlink and must remain
  ignored.
- If implementation exposes a substantive new architecture, security, identity,
  compatibility, or authority decision, stop that slice and return to the Protos
  WEBxxx governance/approval process.

Canonical live coordination for public website content is maintained in
`guillermomolina/protos-website` Issues. Cross-repository dependencies on
canonical Protos sources and architecture remain documented by the owning
repository's Issues and durable decision records.
