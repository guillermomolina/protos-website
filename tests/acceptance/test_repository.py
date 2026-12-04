"""Repository and preparation contract checks (no application execution)."""

import hashlib
import json
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]

RESOLUTION_INPUT = (
    "protos-resolution-input-v1\n"
    'language "0.1"\n'
    'manifest root "protos-website" "1.0.0" compatibility none\n'
)


class PackageContract(unittest.TestCase):
    def test_lock_digest_matches_resolution_input(self):
        digest = hashlib.sha256(RESOLUTION_INPUT.encode()).hexdigest()
        expected = (
            "lock-format 1\n"
            "resolver-version 1\n"
            "resolution-input protos-resolution-input-v1 sha256:" + digest + "\n"
            "\n"
            'root workspace "protos-website"\n'
        )
        self.assertEqual((ROOT / "protos.lock").read_text(), expected)
        manifest = (ROOT / "package.toml").read_text()
        self.assertTrue(manifest.endswith("\n"))
        self.assertIn('id = "protos-website"', manifest)
        self.assertIn('version = "1.0.0"', manifest)

    def test_runtime_lock(self):
        data = json.loads((ROOT / "protos-runtime.lock.json").read_text())
        self.assertEqual(data["sourceRevision"], "e7d6cb355f7a3b418f7aafb86e250ceb802cf6c8")
        self.assertEqual(data["runtimeVersion"], "0.4.266-SNAPSHOT")
        self.assertEqual(data["platform"], "linux/amd64")

    def test_application_modules_exist(self):
        for name in ["Main/module.protos", "Handler/module.protos"] + [
            "Site/%s.protos" % m for m in (
                "Config Service Http Upstreams Json Cache Catalog Documents Releases Announcements "
                "ProjectStatus D064 Routes LegacyRoutes Assets Render Markdown Highlighting Pages Sitemap").split()]:
            self.assertTrue((ROOT / name).is_file(), name)

    def test_highlighting_uses_standard_library(self):
        text = (ROOT / "Site/Highlighting.protos").read_text()
        self.assertIn('import("std:source/highlight")', text)
        self.assertIn('import("std:source/lexer")', text)
        for path in (ROOT / "Site").glob("*.protos"):
            self.assertNotIn("dep:source/", path.read_text(), path.name)
            self.assertNotIn('import("std:source/parser")', path.read_text(), path.name)

    def test_dockerignore_admits_prepared_data(self):
        ignore = (ROOT / ".dockerignore").read_text().splitlines()
        self.assertIn("!.prepared/data", ignore)

    def test_obsolete_paths_removed(self):
        for name in ["astro.config.mjs", "package.json", "package-lock.json", "tsconfig.json",
                     ".node-version", ".npmrc", "server", "src", "protos-vscode-source.lock.json"]:
            self.assertFalse((ROOT / name).exists(), name)


class ProtosSourceContracts(unittest.TestCase):
    """Static checks of the verified Core/Standard Library contracts."""

    def protos_files(self):
        for folder in ("Main", "Handler", "Site", "WebsiteTests", "TransportTests", "tests/native"):
            yield from sorted((ROOT / folder).rglob("*.protos"))

    def test_relative_source_imports_have_extension(self):
        pattern = re.compile(r'import\("(\.{1,2}/[^"]*)"\)')
        for path in self.protos_files():
            for target in pattern.findall(path.read_text(encoding="utf-8")):
                self.assertTrue(target.endswith(".protos"), "%s: %s" % (path, target))
                self.assertFalse(target.endswith("module.protos"), "%s: %s" % (path, target))

    def test_unsupported_assumptions_removed(self):
        forbidden = ["Bytes.fromArray", "SHA256.hex", "epochSeconds", "filesystem.path(",
                     "IpAddress.parse", "node.coefficient", ".expired", ".removeKey(", ".sortedBy(",
                     ".removeLast(", ".toString()", ".toLowerCase()", "error.message"]
        for path in self.protos_files():
            text = path.read_text(encoding="utf-8")
            for token in forbidden:
                self.assertNotIn(token, text, "%s uses %s" % (path, token))

    def test_imported_sources_do_not_use_ambient_print(self):
        for path in self.protos_files():
            if path.parent.name in ("Main", "WebsiteTests", "TransportTests"):
                continue
            code = "\n".join(line.split("//")[0] for line in path.read_text(encoding="utf-8").splitlines())
            self.assertIsNone(re.search(r"(^|[^.\w])print\(", code.replace('print(\\"Hello', "")), str(path))

    def test_zero_argument_bootstrap(self):
        self.assertIn("this.service: () => {", (ROOT / "Main/module.protos").read_text())

    def test_package_test_entry(self):
        manifest = (ROOT / "package.toml").read_text()
        self.assertIn('WebsiteTests = "WebsiteTests"', manifest)
        self.assertIn("$(PROTOS) run WebsiteTests", (ROOT / "Makefile").read_text())
        self.assertNotIn("run tests/native/RunAll.protos", (ROOT / "Makefile").read_text())

    def test_no_external_source_dependency(self):
        manifest = (ROOT / "package.toml").read_text()
        self.assertNotIn("[dependencies", manifest)
        self.assertNotIn("[workspace]", manifest)
        runtime = json.loads((ROOT / "protos-runtime.lock.json").read_text())
        self.assertNotIn("dependency", runtime)
        self.assertFalse((ROOT / "scripts/prepare-workspace.py").exists())
        self.assertNotIn("PROTOS_CHECKOUT", (ROOT / "Makefile").read_text())


class HistoricalRoutes(unittest.TestCase):
    def setUp(self):
        self.data = json.loads((ROOT / "tests/fixtures/historical-routes.json").read_text())
        self.routes = self.data["routes"]

    def test_counts(self):
        self.assertEqual(len(self.routes), 123)
        self.assertEqual(len({r["url"] for r in self.routes}), 123)
        counts = {}
        for route in self.routes:
            counts[route["originalClassification"]] = counts.get(route["originalClassification"], 0) + 1
        self.assertEqual(counts, {"not-found": 13, "crawled-not-indexed": 110})

    def test_explicit_dispositions(self):
        allowed = {"canonical-document", "fixed-page", "family-index", "tutorial-index",
                   "published-api-module", "published-api-index", "retired"}
        for route in self.routes:
            self.assertIn(route["disposition"], allowed, route["url"])
            if route["disposition"] != "retired":
                self.assertTrue(route["target"], route["url"])

    def test_registry_parity(self):
        registry = (ROOT / "Site/LegacyRoutes.protos").read_text()
        for route in self.routes:
            if route["disposition"] == "fixed-page":
                continue
            target = "null" if route["target"] is None else '"%s"' % route["target"]
            self.assertIn('"%s": ["%s", %s]' % (route["url"], route["disposition"], target), registry)


    def test_published_api_historical_contract(self):
        modules = [
            route for route in self.routes
            if route["disposition"] == "published-api-module"
        ]

        expected = {'/reference/standard-library/api/math/integer/': 'std:math/Integer', '/reference/standard-library/api/network/ipendpoints/': 'std:network/IpEndpoints', '/reference/standard-library/api/cli/commandline/': 'std:cli/CommandLine', '/reference/standard-library/api/text/latin1/': 'std:text/Latin1', '/reference/standard-library/api/network/ipaddresses/': 'std:network/IpAddresses', '/reference/standard-library/api/text/utf16be/': 'std:text/UTF16BE', '/reference/standard-library/api/io/processstreams/': 'std:io/ProcessStreams', '/reference/standard-library/api/collections/set/': 'std:collections/Set', '/reference/standard-library/api/io/files/': 'std:io/Files', '/reference/standard-library/api/collections/array/': 'std:collections/Array', '/reference/standard-library/api/collections/identityset/': 'std:collections/IdentitySet', '/reference/standard-library/api/csv/csv/': 'std:csv/CSV', '/reference/standard-library/api/crypto/sha256/': 'std:crypto/SHA256', '/reference/standard-library/api/uri/': 'std:uri'}

        self.assertEqual(len(modules), 14)

        self.assertEqual(
            {route["url"]: route["target"] for route in modules},
            expected
        )

        for route in modules:
            self.assertEqual(route["expectedStatus"], 200)
            self.assertEqual(
                route["url"],
                "/reference/standard-library/api/"
                + route["target"][4:].lower() + "/"
            )

    def test_retired_routes(self):
        retired = sorted(r["url"] for r in self.routes if r["disposition"] == "retired")
        self.assertEqual(len(retired), 9)
        self.assertIn("/community/news/2026-09-13-perf006-complete/", retired)
        integers = [u for u in retired if re.search(r"/core/u?int(8|16|32|64)/$", u)]
        self.assertEqual(len(integers), 8)


class BrowserSafety(unittest.TestCase):
    def test_mobile_navigation_is_progressive(self):
        css = (ROOT / "public/assets/site.css").read_text()
        script = (ROOT / "public/assets/site.js").read_text()
        shell = (ROOT / "assets/shell/body-start.html").read_text()

        self.assertNotIn("data-menu-ready", shell)
        self.assertNotIn("data-theme-ready", shell)

        self.assertNotRegex(
            css,
            r"(?m)^\s*\.primary-nav(?: a:not\(\.github-link\))?\s*\{\s*display:\s*none"
        )

        self.assertIn(
            ".site-header:not([data-menu-ready]) .primary-nav",
            css
        )
        self.assertIn(
            ".site-header[data-menu-ready] .primary-nav",
            css
        )
        self.assertIn(
            ".site-header[data-menu-ready][data-menu-open] .primary-nav",
            css
        )
        self.assertIn(
            "header.setAttribute('data-menu-ready', '')",
            script
        )
        self.assertIn(
            "toggle.setAttribute('data-theme-ready', '')",
            script
        )

        for path in ("/learn/", "/reference/", "/design/", "/community/"):
            self.assertIn('href="' + path + '"', shell)

    def test_no_unsafe_dom_sinks(self):
        script = (ROOT / "public/assets/site.js").read_text()
        for sink in ("innerHTML", "outerHTML", "insertAdjacentHTML", "eval(", "new Function"):
            self.assertNotIn(sink, script)

    def test_shell_keeps_analytics_identity(self):
        head = (ROOT / "assets/shell/head-start.html").read_text()
        self.assertIn('data-website-id="16bfc4d7-f72e-488e-b153-3466acf8d1c3"', head)
        self.assertIn('data-domains="www.protoslang.com"', head)

    def test_community_links(self):
        body = (ROOT / "assets/shell/body-end.html").read_text()
        for link in ("https://github.com/guillermomolina/protos", "https://www.reddit.com/r/Protos/", "https://x.com/ProtosLang"):
            self.assertIn(link, body)

    def test_canonical_origin(self):
        config = (ROOT / "Site/Config.protos").read_text()
        self.assertIn('publicOrigin: "https://www.protoslang.com"', config)


if __name__ == "__main__":
    unittest.main()
