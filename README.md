# Protos website

Source of [www.protoslang.com](https://www.protoslang.com), implemented as a
Protos Native application. Canonical Protos documentation is owned by
[`guillermomolina/protos`](https://github.com/guillermomolina/protos); this
repository renders, navigates and serves it without maintaining a content fork.

> Status: WEB016-C/D implementation with WEB016-E automated image
> distribution. Core and Standard Library contracts were reviewed at
> `90daaf45391ab6104561d5f2dc4c57b212fec688`.
> The website runtime is the Protos Native development SNAPSHOT selected by
> `protos-runtime.lock.json`; the initial selection contains BUG054.
> CI builds that Native distribution directly from the exact locked Protos
> revision; publishing a Protos language release is no longer a prerequisite.
> Production readiness, complete browser visual parity and search-engine
> indexing outcomes are not claimed. Image publication is automatic;
> ingress validation, deployment and cutover remain manual WEB016-E
> decisions.

## Architecture

- **One Protos Native Linux x86_64 process** runs the whole website.
- **RootActor** (`Main` → `Site/Service.protos`) is started by the
  zero-argument bootstrap `this.service: () => { ... }`. The granted
  capabilities are private local slots of the initial `Main` module; the
  bootstrap gathers them into an Actor-local record and builds a line-output
  callable (`TextWriter(process.stdout(), process.stdoutEncoding())`), then
  schedules `start`. It owns all application state
  and capabilities: Network, Resolver, Timing, a Clock used only for absolute
  upstream rate-reset dates, a Filesystem confined to the prepared data
  directory, the DER trust anchors, outbound request coordination, the catalog
  generation, source/D064/release/news/activity caches and the fixed assets.
- **HTTP Workers** are created by the Standard Library HTTP Host
  (`std:http/host`, 2 Workers) through `Handler.makeHandler`. Each Worker owns
  its route dispatcher (`Site/Routes.protos`), rendered-page cache and copies
  of the catalog and D064 model. Workers never hold capabilities and never
  make outbound requests; they ask the RootActor with
  `ref.request("operation", ...).value()` and receive ordinary transferable
  data (never JSON-encoded messages, resources, Closures or Futures).
- **Rendered representations** reuse the existing bounded Worker-local cache.
  Home and news use the admitted generation of each contributing live reply
  and its availability/freshness state. A failed or superseded refresh does
  not give retained data a new identity. Editorial pages use the effective
  catalog revision (including absence); directory and source indexes also
  preserve the catalog state. Published API pages include the D064 manifest
  digest, publication state and the development revision used for provenance
  and links. Canonical documents, unfiltered catalog views and sitemaps keep
  their existing representation identities. Freshness checks run before
  representation lookup; a hit reuses the bytes and, for HTML and XML,
  their SHA-256 ETag without reconstructing the page model. The same bounded
  Worker cache retains successful JSON API bytes by admitted feed generation,
  catalog revision, source revision/path/blob or D064 manifest digest, and
  the effective freshness state. JSON responses remain `no-store`, have no
  ETag, and derive their response headers from the current service reply.
  The D064 API requests the authenticated document root only on a representation
  miss and encodes the envelope in the Worker. Canonical document envelopes use
  the snapshot revalidated by the RootActor after source retrieval. Arbitrary
  search filters and error responses are not admitted. HTML, XML and JSON share
  the existing entry and byte budgets; upstream limits are unchanged.
- **Demand-driven refresh** returns fresh data immediately. An admissible
  stale entry is returned without waiting for the refresh Future; the RootActor
  starts or joins the existing single refresh for that key. Home and news may
  initially omit live feeds, editorial pages may omit catalog-based links,
  and published API pages may omit the development-catalog comparison when
  unavailable. These optional inputs schedule refresh without waiting. APIs
  exposing upstream data, canonical documents, catalog views, directory
  indexes, published API models and sitemaps still require an admissible
  result; on a miss they await the existing refresh, subject to backoff and
  admission. Expired entries and unavailable Worker copies are never reused.
  Refresh completion, generation ownership, freshness durations, outbound
  budgets and deadlines retain their existing mechanisms. Local outbound
  saturation is a capacity refusal, not an upstream failure: its exact cause
  is preserved through every loader (including catalog and D064), and it does
  not install an endpoint failure backoff. The next demand may attempt a new
  refresh, subject to the same admission and budget checks. Actual upstream
  failures retain their existing backoff. There is no automatic retry loop,
  retry queue, periodic polling or extra refresh Actor.
- **Rendering** uses `std:markdown` (CommonMark 0.31.2 + GFM) and `std:html`.
  Raw HTML in sources stays inert text; images render as alternative text;
  links pass a strict destination policy. Constant shell markup lives in
  `assets/shell/` and is joined only at fixed structural boundaries.
- **Highlighting** is native: `std:source/highlight` from the installed
  Protos Standard Library (I191), with fixed CSS classes (`public/assets/highlight.css`).
  There is no TextMate grammar, Shiki or regex tokenizer.
- **Browser JavaScript** (`public/assets/site.js`) only enhances: menu, theme,
  copy button, list filtering and release link refresh. Pages are complete
  without JavaScript.

### Provenance

- Development documentation resolves `main` to one exact commit and root tree
  (`/repos/guillermomolina/protos/commits/main`), then reads one bounded
  recursive tree. Sources are fetched from
  `raw.githubusercontent.com/guillermomolina/protos/<revision>/<path>` only when
  the captured catalog admits exactly that regular blob. Every page shows the
  commit, tree and blob identities. A page never mixes catalog generations.
- The D064 Standard Library API publication is selected independently by
  `protos-d064-publications.json` and fetched anonymously from GHCR by exact
  manifest digest; manifest and content SHA-256 digests are verified over raw
  bytes. **The active D064 publication may lag main**, and API pages say so.
- Release discovery (latest published prerelease) is independent of the
  development SNAPSHOT runtime that runs the website.

## Protos source conventions

- `Site/*.protos` and `tests/**/*.protos` are SOURCE files with bare
  top-level bindings, imported with exact relative paths such as
  `import("./Http.protos")`. Only package MODULE initializers (`Main`,
  `Handler`) publish with `this.name:`.
- Arrays are fixed-size. Variable-size results are built with
  `Site/ArrayAccumulator.protos` (chunk merging, order preserving); small
  bounded copies use `std:collections/array` (`append`, `filter`, `map`,
  `sort` with a strict Boolean comparator, ...). Maps use `containsKey`,
  `atIfAbsent` and `remove`; a missing-key lookup signals.
- Strings are immutable Unicode-scalar Strings. All slicing, searching,
  splitting, ASCII case mapping, decimal/hexadecimal formatting and SHA-256
  text encoding go through `Site/Text.protos`. UTF-8 decoding handles
  `EncodingError` specifically; document sources are decoded preserving an
  initial U+FEFF.
- Imported SOURCE contexts have no ambient `print`; output is the callable
  supplied by the entry module.

## Application package

- `package.toml` / `protos.lock`: the dependency-free website package,
  exporting `Main` and `Handler`. Test Tool suites are
  registered in `tests.toml`, not exported. The dependency-free resolution
  input contains no exports, so `protos.lock` is unchanged by export edits.
- `protos-runtime.lock.json` (schema 2): the single CI authority for the
  website runtime: Protos repository, Native SNAPSHOT `runtimeVersion`,
  exact `sourceRevision`, Linux amd64 platform, and the digest-pinned
  builder, runtime base and unpack images. Initially `0.4.287-SNAPSHOT` at
  `1657516761332b97ad87fe8c9486daa511c7293f` (contains BUG054). This
  development runtime is distinct from the latest public Protos release the
  website displays (`protos-release.lock.json` / release discovery).
- Lexer and highlighting are provided by the installed Standard Library:
  `std:source/lexer` and `std:source/highlight`.
- Local execution requires no Protos source checkout or vendored
  package. CI uses a temporary checkout only to build the locked
  Native distribution.

## Local development

Optional brief application-level request logging:

    make run LOG=brief

The default is LOG=off. Brief logging records the method, bounded
admitted path without query parameters and application response status,
or ERROR when dispatch signals an Error. The RootActor owns the writer.
No visitor IPs, cookies, headers or request/response bodies are logged.
This is not a wire-level access log.


Order: prepare, check, test, run, smoke. Preparation uses Bash,
jq, OpenSSL and standard Linux utilities. Python is required only by
the production smoke checks, not to prepare, build, test or run the production image.

```sh
make prepare CA_BUNDLE=/etc/ssl/certs/ca-certificates.crt
make check
make test PROTOS=/home/guille/.local/bin/protos   # protos test: functional + repository + transport groups
make run PROTOS=/home/guille/.local/bin/protos    # http://127.0.0.1:18080/
```

`make prepare` runs `scripts/prepare-assets.sh`, which builds `.prepared/data/` with the
fixed public assets, shell segments, editorial content, DER trust anchors
extracted from the selected CA bundle (≤256 certificates, ≤64 KiB each,
≤4 MiB total) and `inventory.json`. The service verifies every file against
that inventory. `scripts/run-local.sh` invokes:

```sh
protos run --allow-network --allow-resolver --allow-timing --allow-clock \
    --allow-filesystem=<prepared-data-directory> --service=service Main
```

Readiness (`PROTOS_WEBSITE_READY` and `GET /healthz`) depends only on local
hosting and fixed assets, never on GitHub. Static pages stay available when
upstreams are unavailable; upstream-dependent pages answer 503.

## Tests

### Runtime prerequisite

The suites run on the standard Protos Test Tool, `protos test` (TOOL017,
decision D278-C1). They require a Protos runtime that contains TOOL017.
The transport group additionally requires I196 (D282-B1),
validated on Native 0.4.286-SNAPSHOT at
`4f340f8d22278587e12f03e24e03367f367e692d`.
At task allocation the latest published public prerelease was `v0.4.272`,
which does **not** include TOOL017 and cannot run project tests. TOOL017
is merged into Protos main; its availability in a published Native
distribution is a separate release concern. The runtime selected by
`protos-runtime.lock.json` (a development SNAPSHOT built from source by CI)
contains TOOL017 and I196. There is no fallback to the removed private runner or
to any other execution route on older runtimes.

Every Makefile test target first runs `make test-tool-check`, a
discovery-only capability probe:

```sh
protos test --project . \
    --group default \
    --file tests/native/UtilitiesTest.protos \
    --list-cases
```

Older Test Tools (including `v0.4.272`) silently ignore unknown options
such as `--project` and `--group`, so an unqualified invocation could run
the official Protos repository corpus instead of the website suites. The
website-local `--file` selector cannot match that corpus. The probe
captures the command result first, fails on a non-zero exit, and then
requires (with `jq`) a `protos.test.cases/v1` listing whose non-empty
`cases` Array contains only non-empty String `ref`s. CaseRefs stay opaque
and no Test body runs. Any other answer rejects the runtime with a clear
error. No version-number heuristic is used, so compatible SNAPSHOT
runtimes are accepted.

### Architecture

- **Registration.** The root `tests.toml` (`test-manifest-version = 1`)
  registers every test SOURCE in exactly one group: `default` (functional),
  `repository`, `performance` and `transport`. Registration and declaration order give
  the logical order. Support sources (`tests/native/Support.protos`,
  `tests/native/Fixtures.protos`, `tests/repository/RepositorySupport.protos`,
  `tests/performance/Fixtures.protos`, `tests/performance/Measurement.protos`)
  are imported, never registered.
- **Cases.** Every registered SOURCE exposes a frozen `tests` Array of
  named standard `Test` values (`std:test/test`). Assertions are the
  canonical `Assertions.require` and `Assertions.signals`
  (`std:test/assertions`); former assertion messages are kept as adjacent
  comments. There is no website-specific runner, assertion façade,
  discovery, aggregation or output formatting.
- **Isolation.** Discovery evaluates declarations without running Test
  bodies. Each Case runs in a fresh semantic Process; no Case depends on
  another Case or on execution order.
- **Explicit grants.** No ambient capability exists. A Case receives one
  `environment` argument: `stdout`/`stderr` always,
  `environment.filesystem` only with `--fixtures DIR` (read-only, confined
  to DIR) and `environment.timing` only with `--allow-timing`.
  The transport group alone receives explicit `environment.network`
  through `--allow-network`. Its fixtures use numeric loopback endpoints.
  Resolver, Clock, Entropy and process execution are never granted
  by the website test targets.
- **Parallelism, selection and sharding.** `--jobs N` runs Cases in
  parallel; `--file`, `--directory` and `--case CASE_REF` select exactly;
  `--list-cases` prints every CaseRef; `--shard-count N --shard-run K`
  partitions the logical order. Captured output of successful Cases is
  shown with `--show-output`.
- **Group-specific selection.** The Makefile forwards official selectors
  unchanged through `NATIVE_TEST_ARGS`, `REPOSITORY_TEST_ARGS`,
  `PERFORMANCE_TEST_ARGS` and `TRANSPORT_TEST_ARGS`, each applied only to its own group. `TEST_ARGS`
  is a convenience alias accepted only by an individual group target;
  aggregate `make test` and `make check` reject a non-empty `TEST_ARGS`, so
  a functional `--file` never reaches repository Cases and a CaseRef never
  reaches the wrong group. CaseRefs are never parsed and there is no
  website-specific sharding.
- **Listing.** `make test-list` prints one ordinary Test Tool JSON listing
  for the single group named by `LIST_GROUP` (default `default`); groups
  are listed independently, never concatenated.

```sh
make test                          # functional + repository + transport groups
make test-native TEST_JOBS=8       # functional group
make test-repository               # repository group, read-only checkout
make test-performance              # performance group, serial, timed
make test-list LIST_GROUP=default
make test-list LIST_GROUP=repository
make test-list LIST_GROUP=performance
make test-list LIST_GROUP=transport
make test-transport TRANSPORT_TEST_JOBS=5
make test-native TEST_ARGS='--file tests/native/MarkdownTest.protos'
make test NATIVE_TEST_ARGS='--shard-count 4 --shard-run 1' REPOSITORY_TEST_ARGS='--case CASE_REF'
```

```sh
protos test --project . --jobs 8

protos test --project . \
    --file tests/native/MarkdownTest.protos

protos test --project . --list-cases

protos test --project . \
    --group repository --fixtures .

protos test --project . \
    --group performance \
    --allow-timing \
    --fixtures tests/fixtures \
    --show-output \
    --jobs 1

protos test --project . \
    --shard-count 4 --shard-run 1 --jobs 2
```

### Functional group (`default`, no grants)

Ten suites under `tests/native/` with 91 Cases: Utilities (11), Http (7),
Catalog (10), Cache (6), Outbound (8), D064 (8), Markdown (11),
Highlighting (5), LiveData (9) and Routes (16). Upstream-shaped fixtures
(`tests/native/Fixtures.protos`: commit, tree, raw source, releases, Atom,
issues, actions, D064 index/manifest/layer with matching digests) feed the
real normalization and admission functions; outbound coordination uses
test-created fake exchanges and a fake Timing that answers the response or
signals `DeadlineExceeded`, as the real `observeUntil` does.

### Repository group (`--fixtures .`)

Four suites under `tests/repository/` replace the former Python acceptance
module. They read only named repository files and deliberately selected
SOURCE directories through the read-only Case filesystem:

- `PackageContractTest`: package identity, exact dependency-free
  `protos.lock` (recomputed SHA-256 of the resolution input), runtime lock,
  required application modules, Standard Library lexer/highlighter
  ownership, `.dockerignore` prepared-data admission, removed Node/Astro
  paths.
- `SourceContractTest`: relative SOURCE imports, forbidden unsupported API
  assumptions, no ambient `print` in imported SOURCE, zero-argument
  bootstrap, no external dependency or Protos checkout, and the Test Tool
  architecture: `tests.toml` is parsed structurally with the Standard
  Library TOML 1.0 parser (`std:toml/toml`) and its root fields, version,
  four groups and exact ordered inventory of 21 unique regular-file
  sources are compared; support sources stay unregistered;
  both obsolete private runners and their exports are removed;
  Makefile routes. Every `Files.glob` match must be a regular file.
- `HistoricalRoutesTest`: the 123 audited routes, classifications,
  dispositions, registry parity with `Site/LegacyRoutes.protos`, the exact
  14 published API mappings and the nine retired routes.
- `BrowserSafetyTest`: progressive navigation and theme controls, no
  hidden navigation without JavaScript (the former Python pattern compiled
  with `std:regex/regex`, using `(?:\A|\n)` and `[\s\u{1C}-\u{1F}]` for
  Python multiline and whitespace semantics), navigation destinations, no unsafe
  DOM sinks, analytics identity, community links, canonical origin.

### Performance group (`--allow-timing --fixtures tests/fixtures`)

Offline, deterministic workloads over synthetic repository-owned fixtures
(`tests/performance/Fixtures.protos`,
`tests/fixtures/performance/highlighting-sample.protos.txt`). Every
workload is a standard Test calling the real production function; each
Case verifies semantic results and prints `phase=<name> elapsed_ns=<n>` and
`<dimension>=<n>` lines. No expected timings or thresholds exist.

| Suite | Workload and dimensions | Measured phases | Correctness assertions |
|---|---|---|---|
| `JsonPerformance` | small (36 documents, 100 entries) and large (598 documents, 5,598 entries, about 1.6 MB) GitHub-shaped recursive trees; `input_bytes`, `tree_items` | `json_parse` (`Json.parseBytes`) | exact byte count, root identity, truncated flag, item count, first/middle/last entries with String and Integer fields |
| `CatalogPerformance` | same trees | `commit_normalize`, `catalog_parse_and_admit` (sync and async), `catalog_envelope`, `catalog_lookup_representative`, `catalog_lookup_all` | identities, exact count, sorted order, family/relative paths verified through one temporary path Map (no exhaustive linear lookups), production `entryFor` for first/middle/last, exclusion of symlink/oversized/extension/non-family/tree entries, sync/async parity, stable representation bytes, lookups |
| `MarkdownPerformance` | large front matter (CRLF, supplementary scalars); small and large (110–150 KB) CommonMark/GFM documents; `source_bytes`, `source_scalars`, `sections`, `headings`, `html_bytes` | `front_matter`, `markdown_parse`, `markdown_project`, `markdown_render` | exact metadata and body, heading identities and duplicate disambiguation, markers, tables, task lists, safe and inert links, inert raw HTML, Unicode, highlighted fences |
| `HighlightingPerformance` | representative Protos sample and a large valid block within the per-block limits; `source_scalars`, `utf16_units`, `runs`, `html_bytes` | `highlight_runs`, `highlight_code_block`, `highlight_runs_large`, `highlight_code_block_large` | colored result (a budget refusal fails), exact reconstruction, token roles/classes, escaping, Unicode, budget accounting |
| `RenderingPerformance` | large canonical Markdown document and the large catalog; `source_bytes`, `page_bytes` | `render_page`, `document_select`, `document_normalize`, `page_model_with_markdown`, `representation_sha256`, `catalog_page_model`, `catalog_render_page`, `document_pipeline` | canonical URL, revision provenance, source path, markers, escaping, page bound, identical SHA-256 content identity across renderings |
| `CachePerformance` | 2,000 × 1 KiB representation records whose keys and content identities are built before measurement; `operations`, `payload_bytes`, `cache_entries`, `retained_bytes` | `cache_insert`, `cache_fresh_hits`, `cache_insert_entry_pressure`, `cache_insert_byte_pressure` | exact hits, retained identities and payloads, LRU eviction, entry and byte bounds, logical freshness and expiry |

Interpretation:

- Fixture construction happens inside the Case but before its measured
  interval, so timings cover only the named production operation.
  Contiguous phases are timed back to back and reported afterwards.
- `Pages.document` includes Markdown parsing and projection, and
  `Catalog.admitTree` includes JSON parsing; their phases are labelled so.
- Performance runs are serial by default (`PERFORMANCE_TEST_JOBS=1`) to
  avoid contention between workloads, and are separate from the functional
  group so ordinary test runs stay fast and are never perturbed by timing
  workloads. `make test` and `make check` never run them.
- Each Case runs in a fresh Process: timings include cold-process effects
  and are not equivalent to warmed, long-running production throughput.
- Synthetic fixtures approximate the shape of the real workload; they do
  not establish production latency.
- No elapsed-time thresholds are introduced yet: thresholds need a
  recorded baseline on a published TOOL017 runtime and a stable reference
  machine, which do not exist at this point.

### Transport group (`--allow-network --allow-timing`)

Five standard Cases in `tests/transport/TransportTest.protos` exercise
real loopback HTTP with independent ephemeral TCP listeners and
the Standard Library HTTP server, UrlClient and Timing.
They cover successful responses, observation deadlines, explicit
cancellation and terminal settlement of the original Future,
connection closure without response, and late settlement.
No Python fixture, external runner, fixed port or Resolver is needed.
Network is an ordinary explicit TCP grant, not loopback confinement.
The website production service never contacts these fixtures.

### Production smoke checks

`make smoke` and `make smoke-fixture` remain separate integration
checks against a running website service.

```sh
make check
make test
make test-transport
make smoke
python3 scripts/smoke-production.py --base-url http://127.0.0.1:18080 --mode public --slow-client
```

The acceptance harness checks readiness, pages, assets, the eight APIs,
canonical documents and provenance, native highlighting, all 123 historical
routes (`tests/fixtures/historical-routes.json`), robots/sitemaps, status
semantics, HEAD/304 behavior, bounded concurrency and an optional
slow-client/disconnect scenario whose behavior is recorded, not assumed.

For acceptance through the configured Traefik ingress, add `--ingress`:

```sh
python3 scripts/smoke-production.py --base-url https://www2.protoslang.com --mode public --ingress --slow-client
```

Direct backend acceptance remains the default: alternate Host must preserve
canonical and social metadata (200), and a malformed request target must return
400. The Traefik ingress must reject an unmatched Host (404) and the tested
normalized missing-document route (404). Both checks remain independent gates;
all other acceptance checks are unchanged. The slow-client check establishes
TLS for HTTPS endpoints before sending a partial HTTP request.

### Local acceptance evidence

Historical evidence, recorded with the former private runner
(`protos run WebsiteTests`) and the former Python repository checks before
the Test Tool migration; it has not been re-recorded for the current suites.
The historical Native runtime `0.4.272-SNAPSHOT` at
`6c4f3070b1f5ff17867de276f534bf032d51a221` was used for
the following checks:

- 90 application tests, zero failures.
- 22 repository tests, zero failures.
- Five real HTTP transport contract checks, zero failures.
- Successful deadline observation, cancellation, terminal settlement,
  connection closure handling and late response handling.
- All 123 historical routes checked.
- Independent development and published API sitemaps: 736 and 22 URLs
  respectively at the audited catalog and publication revisions.
- All 758 sitemap pages checked for canonical and social metadata.
- All 580 canonical documents checked for source provenance.
- Internal-link audit covering 5,550 distinct destinations and fragments.
  Three broken documentation fragments were corrected upstream in
  `5b17d8c6f936c8c815deacb6abbd81a452c42483`
  and their destination anchors were subsequently verified.
- Campaign parameter HTTP acceptance completed without failures.
- Bash preparation and verification of 146 prepared files.
- Progressive mobile navigation repository checks and exact HTTP asset
  delivery checks passed. Complete browser visual acceptance remains
  separate.

These are local acceptance observations, not production capacity,
availability or search-engine indexing guarantees.

### BUG054 local acceptance evidence

Website revision `17a2fd5`, using clean Native
`0.4.287-SNAPSHOT` built from Protos revision
`1657516761332b97ad87fe8c9486daa511c7293f`:

- 115/115 functional Cases.
- 24/24 repository Cases.
- 5/5 transport Cases.
- 23/23 performance Cases.
- 167/167 total Cases.
- Native HTTP regression acceptance passed.
- 7,000 workload requests completed without errors.
- No sustained RSS growth during the cached-document workload.
- Integrated public smoke acceptance completed with zero failures.

These observations apply to the previously validated local
Native runtime and website revision. They do not establish
acceptance of the new CI workflow, its OCI image or production
deployment.

## Routes

- Canonical documents: `/docs/document/<exact repository path>`
  (e.g. `/docs/document/spec/PROTOS_LANGUAGE_SPEC.md`).
- Heading anchors: deterministic and collision-free (GitHub-style slugs that
  keep non-ASCII text). Exact parity with the previous site's anchors for
  every Unicode and punctuation case has not been validated.
- Fixed pages: `/`, `/learn/…`, `/reference/…`, `/design/`, `/community/`,
  `/community/news/`, `/docs/live/` (server-rendered catalog with
  `family`/`filter`), four changelog pages under
  `/reference/language/changelog/`, `/reference/standard-library/api/` and
  `/reference/standard-library/source/`.
- APIs (unchanged contracts): `/api/live/{release,news,issues,actions}`,
  `/api/live/docs/{d064,document,catalog,development}`.
- `robots.txt` and `sitemap-index.xml` expose two independent sitemaps:
  `sitemap-0.xml` for development documentation and public website pages,
  and `sitemap-api.xml` for the authenticated D064 publication.
  Each sitemap returns 503 when its own authority is unavailable.
- Public HTML pages accept the six supported UTM campaign parameters
  without changing representations, canonical URLs or functional catalog
  selections. API and static asset query policies remain strict.
- Historical URLs come from the explicit registry in `Site/LegacyRoutes.protos`:
  308 to verified canonical documents, real family/tutorial indexes, D064
  module pages, and 410 for the eight fixed-width integer source pages and the
  retired local news article. Legacy `/docs/live/?family=…&path=…` selections
  permanently redirect to canonical document URLs.

## Limits and coordination

Initial policy values in `Site/Config.protos` (not measured capacity): 2
Workers, 16 connections, 1024 catalog documents, 16384 tree entries / 4 MiB
tree, 512 KiB per source, 4 MiB per page, 16 MiB / 256 source cache entries,
8 MiB / 64 rendered pages per Worker, 15 minutes freshness, 24 hours maximum
stale age, one refresh per key, four concurrent external operations, 40 GitHub
REST requests per rolling hour, 5 s observation deadline. They require
validation.

**Deadline observation is not cancellation.** `timing.observeUntil(future,
deadline).value()` answers the exact response, signals the source Error, or
signals `DeadlineExceeded`; it never cancels the source. On a deadline (or an
observation failure, or cancellation of the waiting caller), the RootActor
explicitly cancels the owned exchange and keeps its
concurrency slot accounted until the original exchange actually settles, in a
separate RootActor turn. If cleanup stalls, the slot stays counted and
`/healthz` keeps reporting it; no hard resource-release guarantee is claimed.
A reproducible Standard Library cleanup defect is reported to the Protos
repository, not hidden here.

## Production

Production runs only behind a private Traefik reverse proxy with external TLS
termination; the backend listener is never published directly. The
`Dockerfile` is a `linux/amd64` contract that requires explicit digest-pinned
base images, a verified Native distribution and its exact source revision. It
admits either a development SNAPSHOT (`artifact_kind=development-native-distribution`,
`public_release=false`) or an explicit public prerelease
(`artifact_kind=public-prerelease`, `public_release=true`, matching release
tag), verifies the external archive checksum, the internal `SHA256SUMS`, and
the `SOURCE.txt`/`RUNTIME.txt` metadata, and labels the image with
`io.protoslang.native.{source-revision,version,sha256}`.

### Image publication (automatic)

`.github/workflows/publish-image.yml` runs on every push to `protos` and on
manual dispatch (no inputs):

1. Validates `protos-runtime.lock.json` (exact fields, schema 2, repository,
   canonical SNAPSHOT version, 40-hex revision, linux/amd64, digest-pinned
   images).
2. Checks out `guillermomolina/protos` at the exact locked revision into
   `.ci-protos`, verifying HEAD and a clean tree.
3. Pulls the locked `protos-ci` builder with the repository `GITHUB_TOKEN`
   (fails if unavailable) and runs `mvn -q clean`, `make build-native` and
   `python3 dist/build_native.py` inside it, mounting only `.ci-protos`.
4. Verifies the archive against its `.sha256` file and its SNAPSHOT
   metadata, then computes the archive SHA-256 (a build output, not a lock
   value).
5. Prepares website data, builds and pushes the image with a
   `sha-<commit>` discovery tag (no `latest`), pulls the manifest digest
   anonymously and verifies platform and Native provenance labels.

The step summary records the website commit, Protos revision and version,
archive SHA-256 and the immutable reference
`ghcr.io/guillermomolina/protos-website@sha256:...`. That digest, never a
mutable tag, identifies the deployable image. The workflow does not deploy.

Updating the runtime normally means editing `sourceRevision` in the lock and,
when necessary, `runtimeVersion` and a compatible `builderImage` digest.

### Manual validation and deployment

Validation on mafalda and any cutover are manual and separately authorized,
using only the immutable reference from the step summary:

```sh
docker pull --platform linux/amd64 ghcr.io/guillermomolina/protos-website@sha256:<digest>
docker image inspect --format '{{json .Config.Labels}}' \
    ghcr.io/guillermomolina/protos-website@sha256:<digest>
```

### Optional local compose build

`compose.yaml` builds from a locally supplied, verified Native archive at
`dist-input/protos-native.zip`; every input is explicit and must match the
runtime lock and the archive:

```sh
BASE_IMAGE=<lock baseImage> UNPACK_IMAGE=<lock unpackImage> \
NATIVE_DIST_VERSION=<lock runtimeVersion> \
NATIVE_DIST_SOURCE_REVISION=<lock sourceRevision> \
NATIVE_DIST_SHA256=<sha256 of dist-input/protos-native.zip> \
docker compose up --build
```
