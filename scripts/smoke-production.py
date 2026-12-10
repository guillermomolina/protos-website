#!/usr/bin/env python3
"""Implementation-independent HTTP acceptance harness for the Protos website.

Uses only Python's standard library and an explicit base URL. Suitable for the
first local Native validation and for the WEB016-E protected-ingress gate.

Modes:
  --mode public   the service reads real public upstreams (GitHub/GHCR)
  --mode fixture  the service is expected to have NO upstream reachability
                  (e.g. started without outbound network): verifies static
                  availability and controlled 503 behavior

Optional:
  --ingress       check through the configured Traefik ingress rather than
                  directly against the backend
  --slow-client   bounded slow-client and disconnect scenario (records
                  behavior; HTTP Host is not assumed to evict slow clients)
  --concurrency N bounded concurrent request check (default 8)

Results are printed as PASS/FAIL lines; nothing is claimed beyond them.
"""

import argparse
import concurrent.futures
import json
import re
import sys
import time
from urllib.parse import urlsplit
import http.client
from html.parser import HTMLParser
from xml.etree import ElementTree

SHA = re.compile(r"^[0-9a-f]{40}$")
ORIGIN = "https://www.protoslang.com"
MAX_BODY = 8 * 1024 * 1024
FIXED_PAGES = ["/", "/learn/", "/learn/getting-started/", "/learn/guide/", "/learn/tutorials/",
               "/learn/examples/", "/reference/", "/reference/language/", "/reference/standard-library/",
               "/design/", "/community/", "/community/news/",
               "/reference/language/changelog/protos-spec-changelog-01041-01099/",
               "/reference/language/changelog/protos-spec-changelog-01100-01199/",
               "/reference/language/changelog/protos-spec-changelog-01200-01299/",
               "/reference/language/changelog/protos-spec-changelog-01300-01399/"]
ASSETS = {"/favicon.ico": "image/x-icon", "/apple-touch-icon.png": "image/png",
          "/site.webmanifest": "application/manifest+json", "/assets/site.css": "text/css",
          "/assets/site.js": "text/javascript", "/assets/highlight.css": "text/css",
          "/protos-branding/protos-logo.png": "image/png",
          "/icon-512x512.png": "image/png"}
APIS = ["/api/live/release", "/api/live/news", "/api/live/issues", "/api/live/actions",
        "/api/live/docs/d064", "/api/live/docs/catalog", "/api/live/docs/development"]


class PageHead(HTMLParser):
    def __init__(self, body):
        super().__init__(convert_charrefs=True)
        self.canonicals = []
        self.descriptions = []
        self.social = {}
        self.titles = []
        self.in_title = False
        self.feed(body.decode("utf-8"))

    def handle_starttag(self, tag, attrs):
        values = dict(attrs)
        if tag == "link" and values.get("rel") == "canonical":
            self.canonicals.append(values.get("href"))

        if tag == "title":
            self.in_title = True
            self.titles.append("")

        if tag == "meta":
            if values.get("name") == "description":
                self.descriptions.append(values.get("content"))

            for attribute in ("name", "property"):
                selector = values.get(attribute, "")
                if selector.startswith(("og:", "twitter:")):
                    key = (attribute, selector)
                    self.social.setdefault(key, []).append(
                        values.get("content")
                    )

    def handle_data(self, data):
        if self.in_title:
            self.titles[-1] += data

    def handle_endtag(self, tag):
        if tag == "title":
            self.in_title = False

    def valid_social(self, canonical):
        if len(self.titles) != 1 or len(self.descriptions) != 1:
            return False

        title = self.titles[0]
        description = self.descriptions[0]

        if not title or not description:
            return False

        image = ORIGIN + "/icon-512x512.png"
        alternative = "Protos programming language"

        expected = {
            ("property", "og:type"): ["website"],
            ("property", "og:site_name"): ["Protos"],
            ("property", "og:title"): [title],
            ("property", "og:description"): [description],
            ("property", "og:url"): [canonical],
            ("property", "og:image"): [image],
            ("property", "og:image:alt"): [alternative],
            ("property", "og:image:width"): ["512"],
            ("property", "og:image:height"): ["512"],
            ("name", "twitter:card"): ["summary"],
            ("name", "twitter:title"): [title],
            ("name", "twitter:description"): [description],
            ("name", "twitter:image"): [image],
            ("name", "twitter:image:alt"): [alternative],
        }

        return self.social == expected


class Harness:
    def __init__(self, base_url, mode, ingress=False):
        parts = urlsplit(base_url)
        if parts.scheme not in ("http", "https") or not parts.hostname:
            raise SystemExit("invalid --base-url")
        self.parts = parts
        self.mode = mode
        self.ingress = ingress
        self.failures = 0

    def connection(self):
        port = self.parts.port or (443 if self.parts.scheme == "https" else 80)
        if self.parts.scheme == "https":
            return http.client.HTTPSConnection(self.parts.hostname, port, timeout=45)
        return http.client.HTTPConnection(self.parts.hostname, port, timeout=45)

    def request(self, method, path, headers=None):
        connection = self.connection()
        try:
            connection.request(method, path, headers=headers or {})
            response = connection.getresponse()
            body = response.read(MAX_BODY + 1)
            return response.status, {k.lower(): v for k, v in response.getheaders()}, body
        finally:
            connection.close()

    def check(self, ok, label):
        print(("PASS " if ok else "FAIL ") + label)
        if not ok:
            self.failures += 1
        return ok

    # 1 readiness
    def readiness(self):
        status, _, body = self.request("GET", "/healthz")
        self.check(status == 200 and body.strip() == b"ready", "readiness /healthz")

    # 2, 11 landing pages, headers and HEAD semantics
    def pages(self):
        for path in FIXED_PAGES:
            status, headers, body = self.request("GET", path)
            ok = status == 200 and headers.get("content-type", "").startswith("text/html")
            self.check(ok, "page %s" % path)
            if ok:
                page = PageHead(body)
                self.check(page.canonicals == [ORIGIN + path],
                           "canonical %s" % path)
                self.check(page.valid_social(ORIGIN + path),
                           "social metadata %s" % path)
                head_status, head_headers, head_body = self.request("HEAD", path)
                # Live sections may change between the two requests; the
                # length must be a valid decimal and the wire body empty.
                length = head_headers.get("content-length", "")
                self.check(head_status == 200 and head_body == b"" and length.isdigit(),
                           "HEAD %s length, empty body" % path)
        status, headers, body = self.request("GET", "/", {"Host": "evil.example"})
        if self.ingress:
            self.check(status == 404, "ingress rejects unmatched Host")
        else:
            page = PageHead(body)
            self.check(
                status == 200 and page.canonicals == [ORIGIN + "/"]
                and page.valid_social(ORIGIN + "/"),
                "canonical and social origin independent of Host"
            )

    # 3 static assets, ETag and 304
    def assets(self):
        for path, kind in ASSETS.items():
            status, headers, body = self.request("GET", path)
            ok = status == 200 and headers.get("content-type", "").startswith(kind) and body
            self.check(ok, "asset %s" % path)
            if path == "/icon-512x512.png" and ok:
                self.check(
                    body[:8] == bytes.fromhex("89504e470d0a1a0a")
                    and body[12:16] == b"IHDR"
                    and int.from_bytes(body[16:20], "big") == 512
                    and int.from_bytes(body[20:24], "big") == 512,
                    "social image PNG dimensions 512x512"
                )
            etag = headers.get("etag")
            if ok and etag:
                again, _, again_body = self.request("GET", path, {"If-None-Match": etag})
                self.check(again == 304 and again_body == b"", "conditional 304 %s" % path)

    # 4 API contracts
    def apis(self):
        expected_kind = {"/api/live/docs/d064": "protos-d064-publication",
                         "/api/live/docs/catalog": "documentation-catalog",
                         "/api/live/docs/development": "documentation-snapshot",
                         "/api/live/issues": "issues", "/api/live/actions": "actions"}
        catalog = None
        for path in APIS:
            status, headers, body = self.request("GET", path)
            if self.mode == "fixture":
                self.check(status == 503, "controlled unavailable %s" % path)
                continue
            ok = status == 200 and headers.get("content-type", "").startswith("application/json")
            self.check(ok, "api %s" % path)
            if not ok:
                continue
            payload = json.loads(body)
            self.check(payload.get("schemaVersion") == 1 and payload.get("state") in ("fresh", "stale"), "envelope %s" % path)
            if path in expected_kind:
                self.check(payload.get("kind") == expected_kind[path], "kind %s" % path)
            if path == "/api/live/docs/catalog":
                catalog = payload
            status, headers, _ = self.request("POST", path)
            self.check(status == 405 and headers.get("allow") == "GET", "405 %s" % path)
        return catalog

    # 5-7, 14 canonical documents, provenance and native highlighting
    def documents(self, catalog):
        if catalog is None:
            return
        entries = catalog["catalog"]["entries"]
        revision = catalog["catalog"]["revision"]
        self.check(SHA.match(revision) is not None, "catalog revision identity")
        markdown = next((e for e in entries if e["path"] == "spec/PROTOS_LANGUAGE_SPEC.md"), None)
        source = next((e for e in entries if e["path"].endswith(".protos")), None)
        for entry in (markdown, source):
            if entry is None:
                self.check(False, "expected catalog entry present")
                continue
            status, _, body = self.request("GET", "/docs/document/" + entry["path"])
            self.check(status == 200, "document %s" % entry["path"])
            if status == 200:
                canonical = ORIGIN + "/docs/document/" + entry["path"]
                page = PageHead(body)
                self.check(
                    page.canonicals == [canonical]
                    and page.valid_social(canonical),
                    "document canonical and social metadata %s" % entry["path"]
                )
            self.check(revision.encode() in body and entry["blobSha"].encode() in body, "provenance %s" % entry["path"])
            if entry["path"].endswith(".protos"):
                self.check(b'class="hl-' in body, "native highlighting %s" % entry["path"])
        family = markdown["family"] if markdown else "spec"
        relative = markdown["path"][len("spec/"):] if markdown else "PROTOS_LANGUAGE_SPEC.md"
        status, headers, _ = self.request("GET", "/docs/live/?family=%s&path=%s" % (family, markdown["path"] if markdown else ""))
        self.check(status == 308 and headers.get("location", "").startswith(ORIGIN + "/docs/document/"), "legacy live selection redirect")
        status, _, body = self.request("GET", "/api/live/docs/document?family=%s&path=%s" % (family, relative))
        self.check(status == 200 and json.loads(body).get("document", {}).get("revision") == revision, "document API revision coherence")
        status, _, _ = self.request("GET", "/api/live/docs/document?family=guide&path=%s" % relative)
        self.check(status == 404, "wrong family/path combination")

    # 8 historical dispositions
    def historical(self, fixture_path, dispositions=None):
        with open(fixture_path, encoding="utf-8") as stream:
            routes = json.load(stream)["routes"]
        if dispositions is not None:
            routes = [
                route for route in routes
                if route["disposition"] in dispositions
            ]

        publication = None
        published_names = set()

        if self.mode == "public" and any(
            route["disposition"] == "published-api-module"
            for route in routes
        ):
            status, _, body = self.request("GET", "/api/live/docs/d064")

            if self.check(status == 200, "historical D064 available"):
                envelope = json.loads(body)
                publication = envelope["publication"]
                published_names = {
                    module["identity"]["name"]
                    for module in envelope["document"]["modules"]
                    if module["identity"]["kind"] == "std"
                }

                self.check(
                    envelope["document"]["provenance"]["revision"]
                    == publication["sourceRevision"],
                    "historical D064 provenance"
                )

        for route in routes:
            status, headers, body = self.request("GET", route["url"])
            disposition = route["disposition"]
            if self.mode == "fixture" and disposition in ("canonical-document", "family-index", "tutorial-index",
                                                           "published-api-module", "published-api-index"):
                ok = status == 503
            elif disposition == "retired":
                ok = status == 410
            elif disposition == "canonical-document":
                ok = status == 308 and headers.get("location") == ORIGIN + "/docs/document/" + route["target"]
            elif disposition == "published-api-module":
                ok = (
                    route["expectedStatus"] == 200
                    and status == 200
                    and publication is not None
                    and route["target"] in published_names
                    and headers.get("content-type", "").startswith("text/html")
                )

                if ok:
                    canonical = ORIGIN + route["url"]
                    page = PageHead(body)

                    ok = (
                        page.canonicals == [canonical]
                        and page.valid_social(canonical)
                        and page.titles == [route["target"] + " — Protos API"]
                        and publication["sourceRevision"].encode() in body
                    )
            else:
                ok = status == 200
            self.check(ok and status not in (301, 302), "historical %s -> %d" % (route["url"], status))

    # 9 robots and sitemaps
    def seo(self, catalog, fixture_path="tests/fixtures/historical-routes.json"):
        status, _, body = self.request("GET", "/robots.txt")
        self.check(status == 200 and b"Sitemap: https://www.protoslang.com/sitemap-index.xml" in body, "robots.txt")
        ns = "http://www.sitemaps.org/schemas/sitemap/0.9"
        api_prefix = "/reference/standard-library/api/"

        def locations(path, root_name, child_name):
            status, headers, body = self.request("GET", path)
            if self.mode == "fixture" and root_name == "urlset":
                self.check(status == 503, "controlled unavailable " + path)
                return None
            if not self.check(status == 200 and "xml" in headers.get("content-type", ""), "XML response " + path):
                return None
            root = ElementTree.fromstring(body)
            self.check(root.tag == "{" + ns + "}" + root_name, "XML root " + path)
            result = [node.text for node in root.findall("s:" + child_name + "/s:loc", {"s": ns})]
            self.check(len(result) == len(set(result)), "no duplicate URLs " + path)
            self.check(all(url and url.startswith(ORIGIN + "/") and not urlsplit(url).query
                           and not urlsplit(url).fragment and not urlsplit(url).path.startswith("/api/")
                           for url in result), "canonical public URLs " + path)
            self.check(b"lastmod" not in body, "no invented lastmod " + path)
            return set(result)

        def exact(actual, expected, label):
            if actual is None:
                self.check(False, label + " unavailable")
                return
            for url in sorted(expected - actual):
                print("MISSING " + label, url)
            for url in sorted(actual - expected, key=str):
                print("UNEXPECTED " + label, url)
            self.check(actual == expected, "%s (%d/%d)" % (label, len(actual), len(expected)))

        index = locations("/sitemap-index.xml", "sitemapindex", "sitemap")
        exact(index, {ORIGIN + "/sitemap-0.xml", ORIGIN + "/sitemap-api.xml"}, "sitemap index exact coverage")
        development = locations("/sitemap-0.xml", "urlset", "url")
        published = locations("/sitemap-api.xml", "urlset", "url")
        if self.mode == "fixture":
            return

        with open(fixture_path, encoding="utf-8") as stream:
            historical = {route["url"]: route for route in json.load(stream)["routes"]}
        self.check(catalog is not None, "catalog available for sitemap audit")
        if catalog is not None:
            entries = [entry for entry in catalog["catalog"]["entries"]
                       if not entry["path"].endswith("/AGENTS.md")
                       and entry["path"] != "spec/PROTOS_SPEC_CHANGELOG.md"]
            directories = set()

            def add_directory(path, disposition, target):
                record = historical.get(path)
                if record is None or (record["disposition"] == disposition and record["target"] == target):
                    directories.add(path)

            for entry in entries:
                parts = entry["path"].split("/")
                if entry["family"] == "library":
                    for length in range(3, len(parts)):
                        add_directory("/reference/standard-library/source/" + "/".join(parts[2:length]) + "/",
                                      "family-index", "/".join(parts[:length]))
                if entry["family"] == "tutorials" and len(parts) > 3:
                    add_directory("/learn/tutorials/" + parts[2] + "/", "tutorial-index", "/".join(parts[:3]))
            fixed = set(FIXED_PAGES) | {"/docs/live/", "/reference/standard-library/source/"}
            expected = {ORIGIN + path for path in fixed | directories} | {
                ORIGIN + "/docs/document/" + entry["path"] for entry in entries}
            exact(development, expected, "development sitemap exact coverage")
            print("PUBLIC_DOCUMENTS=" + str(len(entries)))
            print("PUBLIC_DIRECTORY_INDEXES=" + str(len(directories)))

        status, _, body = self.request("GET", "/api/live/docs/d064")
        if self.check(status == 200, "D064 available for sitemap audit"):
            envelope = json.loads(body)
            revision = envelope["publication"]["sourceRevision"]
            self.check(envelope["document"]["provenance"]["revision"] == revision, "D064 sitemap publication provenance")
            modules = {}
            for module in envelope["document"]["modules"]:
                identity = module["identity"]
                name = identity["name"]
                if identity["kind"] != "std" or not name.startswith("std:"):
                    continue
                logical = name[4:]
                if not logical or logical == "core" or logical.startswith("core/"):
                    continue
                path = api_prefix + logical.lower() + "/"
                self.check(path not in modules, "unique published route " + path)
                modules[path] = name
            exact(published, {ORIGIN + path for path in modules} | {ORIGIN + api_prefix}, "D064 sitemap exact coverage")
            print("PUBLISHED_API_MODULES=" + str(len(modules)))
            for path, identity in sorted(modules.items()):
                status, headers, body = self.request("GET", path)
                ok = status == 200 and headers.get("content-type", "").startswith("text/html")
                if ok:
                    page = PageHead(body)
                    canonical = ORIGIN + path
                    ok = (page.canonicals == [canonical] and page.valid_social(canonical)
                          and page.titles == [identity + " — Protos API"] and revision.encode() in body)
                self.check(ok, "published API " + path)
        if development is not None and published is not None:
            self.check(not development.intersection(published), "sitemap authorities are disjoint")

    def tracking(self):
        paths = ["/", "/community/", "/community/news/"]

        if self.mode == "public":
            paths.extend([
                "/learn/guide/",
                "/docs/live/",
                "/docs/document/spec/PROTOS_LANGUAGE_SPEC.md",
                "/reference/standard-library/source/core/",
                "/reference/standard-library/api/",
                "/reference/standard-library/api/uri/"
            ])

        for path in paths:
            tagged = path + "?utm_source=chatgpt.com&utm_medium=referral"
            status, headers, body = self.request("GET", tagged)

            ok = status == 200 and headers.get(
                "content-type", ""
            ).startswith("text/html")

            if ok:
                page = PageHead(body)
                ok = (
                    page.canonicals == [ORIGIN + path]
                    and page.valid_social(ORIGIN + path)
                    and b"utm_source=chatgpt.com" not in body
                )

            self.check(ok, "campaign page " + path)

        if self.mode == "public":
            path = "/docs/live/?family=spec&filter=values"
            status, _, original = self.request("GET", path)
            tagged, _, body = self.request(
                "GET", path + "&utm_source=reddit"
            )
            self.check(
                status == 200 and tagged == 200 and original == body,
                "campaign preserves catalog filter"
            )

        for path in [
            "/?branch=dev",
            "/?utm_source=x&branch=dev",
            "/?utm_source=x&utm_source=y",
            "/?utm_source=%00",
            "/api/live/release?utm_source=x",
            "/assets/site.css?utm_source=x",
            "/sitemap-index.xml?utm_source=x",
            "/docs/live/?family=spec&branch=dev&utm_source=x"
        ]:
            if self.mode == "fixture" and path.startswith("/docs/live/"):
                continue
            status, _, _ = self.request("GET", path)
            self.check(status == 400, "campaign rejection " + path)

        status, _, body = self.request("HEAD", "/?utm_source=chatgpt.com")
        self.check(status == 200 and body == b"", "campaign HEAD")

    # 10 status semantics
    def statuses(self):
        cases = [("/definitely-missing/", 404), ("/docs/document/spec/%2e%2e/x.md", 404 if self.ingress else 400),
                 ("/docs/live/?family=spec&family=guide", 400), ("/docs/live/?branch=dev", 400),
                 ("/docs/document/spec%2FX.md", 400)]
        for path, expected in cases:
            status, headers, _ = self.request("GET", path)
            self.check(status == expected and status not in (301, 302), "status %s -> %d" % (path, status))
        status, headers, _ = self.request("DELETE", "/")
        self.check(status == 405 and "GET" in headers.get("allow", ""), "405 page method")

    # 12 bounded concurrency
    def concurrency(self, count):
        with concurrent.futures.ThreadPoolExecutor(max_workers=count) as pool:
            statuses = list(pool.map(lambda _: self.request("GET", "/")[0], range(count)))
        self.check(all(s == 200 for s in statuses), "concurrent %d requests" % count)

    # Slow client / disconnect (recorded, not assumed to be evicted)
    def slow_client(self):
        started = time.monotonic()
        connection = self.connection()
        try:
            connection.connect()
            try:
                request = "GET / HTTP/1.1\r\nHost: %s\r\n" % self.parts.netloc
                connection.sock.sendall(request.encode("ascii"))
                time.sleep(5)
            except OSError as error:
                print("INFO slow client closed by server: %s" % error)
        finally:
            connection.close()
        status, _, _ = self.request("GET", "/healthz")
        print("INFO slow-client elapsed=%.1fs" % (time.monotonic() - started))
        self.check(status == 200, "service healthy after slow-client disconnect")


def main(argv):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--base-url", required=True)
    parser.add_argument("--mode", choices=("public", "fixture"), required=True)
    parser.add_argument("--historical", default="tests/fixtures/historical-routes.json")
    parser.add_argument("--concurrency", type=int, default=8)
    parser.add_argument("--ingress", action="store_true")
    parser.add_argument("--slow-client", action="store_true")
    args = parser.parse_args(argv)
    if args.concurrency < 1 or args.concurrency > 32:
        raise SystemExit("--concurrency must be within 1..32")
    harness = Harness(args.base_url.rstrip("/"), args.mode, ingress=args.ingress)
    harness.readiness()
    harness.pages()
    harness.assets()
    catalog = harness.apis()
    harness.documents(catalog)
    harness.historical(args.historical)
    harness.seo(catalog, args.historical)
    harness.statuses()
    harness.tracking()
    harness.concurrency(args.concurrency)
    if args.slow_client:
        harness.slow_client()
    print("WEBSITE_ACCEPTANCE failures=%d mode=%s" % (harness.failures, args.mode))
    return 1 if harness.failures else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
