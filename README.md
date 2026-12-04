# Protos website

Source of [www.protoslang.com](https://www.protoslang.com), implemented as a
Protos Native application. Canonical Protos documentation is owned by
[`guillermomolina/protos`](https://github.com/guillermomolina/protos); this
repository renders, navigates and serves it without maintaining a content fork.

> Status: WEB016-C/D implementation. Core and Standard Library
> contracts were reviewed at `90daaf45391ab6104561d5f2dc4c57b212fec688`.
> The local Native runtime baseline is `0.4.272-SNAPSHOT`
> at `6c4f3070b1f5ff17867de276f534bf032d51a221`, including I191 Standard Library source analysis.
> Local Native application acceptance passed: 90 application tests,
> 22 repository tests and five real transport contract checks.
> The acceptance runtime was built from a clean source revision.
> Production readiness, complete browser visual parity and search-engine
> indexing outcomes are not claimed.
> Publication, deployment, ingress validation and cutover belong
> to the separate WEB016-E gate.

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

- `Site/*.protos` and `tests/native/*.protos` are SOURCE helpers with bare
  top-level bindings, imported with exact relative paths such as
  `import("./Http.protos")`. Only package MODULE initializers (`Main`,
  `Handler`, `WebsiteTests`, `TransportTests`) publish with `this.name:`.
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
  exporting `Main`, `Handler`, `WebsiteTests` and `TransportTests`.
- `protos-runtime.lock.json`: Native runtime `0.4.272-SNAPSHOT`,
  revision `6c4f3070b1f5ff17867de276f534bf032d51a221`, Linux amd64.
- Lexer and highlighting are provided by the installed Standard Library:
  `std:source/lexer` and `std:source/highlight`.
- No Protos source checkout or vendored package is required.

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
the external acceptance and test fixtures, not to prepare, build or
run the production image.

```sh
make prepare CA_BUNDLE=/etc/ssl/certs/ca-certificates.crt
make check
make test PROTOS=/home/guille/.local/bin/protos   # protos run WebsiteTests + repository checks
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

## WebsiteTests and acceptance

Three distinct layers:

1. **Deterministic unit and normalization tests** — `make test-native`
   (`protos run WebsiteTests`, no grants). Upstream-shaped fixtures
   (`tests/native/Fixtures.protos`: commit, tree, raw source, releases, Atom,
   issues, actions, D064 index/manifest/layer with matching digests) feed the
   real normalization and admission functions; outbound coordination uses
   test-created fake exchanges and a fake Timing that answers the response or
   signals `DeadlineExceeded`, as the real `observeUntil` does.
2. **Real transport contract tests** — `make test-transport` runs the
   test-only `TransportTests` entry (`--allow-network --allow-resolver
   --allow-timing`) against `tests/support/fixture_server.py` on loopback:
   success, delayed response past the deadline, cancellation and the
   original Future's terminal outcome, connection closure, late response.
   The website itself never contacts this server.
3. **Website smoke tests against real upstreams** — `make smoke` (and
   `make smoke-fixture` for a service started without upstream reachability).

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

### Local acceptance evidence

The Native development runtime recorded in `protos-runtime.lock.json`
was used for the following checks:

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
base images and a verified Native release distribution (no SNAPSHOT); the
manual `publish-image` workflow is gated by WEB016-E approval and never
deploys. Selecting the production artifact identity, publication and cutover
are WEB016-E.
