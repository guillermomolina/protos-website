#!/usr/bin/env python3
"""Prepare the confined runtime data directory for the Protos website.

Preparation tooling only. Produces (default `.prepared/data/`, ignored):

    public/...     fixed public assets (exact registry below; nothing else)
    shell/...      trusted static shell segments (never served)
    content/...    website-owned editorial Markdown (never served raw)
    trust/*.der    explicit DER trust anchors from a selected CA bundle
    inventory.json deterministic inventory (path, bytes, sha256), trust list
                   and listen configuration

The Protos service receives a Filesystem grant restricted to this directory.

Usage:
    python3 scripts/prepare-assets.py --ca-bundle /etc/ssl/certs/ca-certificates.crt
    python3 scripts/prepare-assets.py --ca-bundle bundle.pem --listen-address 10.0.0.5 --listen-port 8080
"""

import argparse
import base64
import hashlib
import ipaddress
import json
import os
import shutil
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_OUTPUT = ROOT / ".prepared" / "data"

# Exact public asset registry (must match Site/Assets.protos).
PUBLIC_ASSETS = [
    "apple-touch-icon.png",
    "favicon-16x16.png",
    "favicon-32x32.png",
    "favicon.ico",
    "icon-192x192.png",
    "icon-512x512.png",
    "site.webmanifest",
    "protos-branding/protos-banner.png",
    "protos-branding/protos-logo-blue.png",
    "protos-branding/protos-logo.png",
    "protos-branding/protos-symbol.png",
    "assets/site.css",
    "assets/highlight.css",
    "assets/site.js",
]

SHELL = ["head-start.html", "head-end.html", "body-start.html", "body-end.html"]

CONTENT = [
    "learn/index.md",
    "learn/getting-started/index.md",
    "learn/guide/index.md",
    "learn/tutorials/index.md",
    "learn/examples/index.md",
    "reference/index.md",
    "reference/language/index.md",
    "reference/standard-library/index.md",
    "design/index.md",
    "community/index.md",
    "reference/language/changelog/protos-spec-changelog-0.1.041-0.1.099/index.md",
    "reference/language/changelog/protos-spec-changelog-0.1.100-0.1.199/index.md",
    "reference/language/changelog/protos-spec-changelog-0.1.200-0.1.299/index.md",
    "reference/language/changelog/protos-spec-changelog-0.1.300-0.1.399/index.md",
]

LIMITS = {"asset": 4194304, "shell": 65536, "content": 262144}
MAX_CERTIFICATES = 256
MAX_CERTIFICATE_BYTES = 65536
MAX_AGGREGATE_BYTES = 4194304


class PreparationError(Exception):
    pass


def regular_file(path):
    if path.is_symlink() or not path.is_file():
        raise PreparationError("not a regular repository file: %s" % path)
    return path.read_bytes()


def der_length(data, offset):
    first = data[offset]
    if first < 0x80:
        return first, offset + 1
    count = first & 0x7F
    if count == 0 or count > 4 or offset + 1 + count > len(data):
        raise PreparationError("malformed DER length")
    value = int.from_bytes(data[offset + 1:offset + 1 + count], "big")
    return value, offset + 1 + count


def check_der_certificate(der):
    """Structural check: one complete DER SEQUENCE containing a SEQUENCE."""
    if len(der) < 64 or len(der) > MAX_CERTIFICATE_BYTES or der[0] != 0x30:
        raise PreparationError("malformed certificate")
    length, offset = der_length(der, 1)
    if offset + length != len(der) or der[offset] != 0x30:
        raise PreparationError("malformed certificate")


def read_ca_bundle(path):
    text = Path(path).read_bytes()
    begin, end = b"-----BEGIN CERTIFICATE-----", b"-----END CERTIFICATE-----"
    certificates, seen = [], set()
    position = 0
    while True:
        start = text.find(begin, position)
        if start < 0:
            break
        stop = text.find(end, start)
        if stop < 0:
            raise PreparationError("unterminated PEM certificate")
        body = b"".join(text[start + len(begin):stop].split())
        try:
            der = base64.b64decode(body, validate=True)
        except ValueError:
            raise PreparationError("invalid PEM base64")
        check_der_certificate(der)
        digest = hashlib.sha256(der).hexdigest()
        if digest not in seen:
            seen.add(digest)
            certificates.append(der)
        position = stop + len(end)
    if not certificates:
        raise PreparationError("no usable certificates in the selected bundle")
    if len(certificates) > MAX_CERTIFICATES:
        raise PreparationError("bundle exceeds %d certificates" % MAX_CERTIFICATES)
    if sum(len(c) for c in certificates) > MAX_AGGREGATE_BYTES:
        raise PreparationError("bundle exceeds the aggregate trust limit")
    return certificates


def prepare(output, ca_bundle, address, port):
    ipaddress.IPv4Address(address)
    if not 1 <= port <= 65535:
        raise PreparationError("invalid listen port")
    output = Path(output).resolve()
    output.parent.mkdir(parents=True, exist_ok=True)
    staging = Path(tempfile.mkdtemp(prefix=".data.staging-", dir=str(output.parent)))
    try:
        files = []

        def put(relative, data, limit):
            if len(data) > limit:
                raise PreparationError("%s exceeds %d bytes" % (relative, limit))
            destination = staging / relative
            destination.parent.mkdir(parents=True, exist_ok=True)
            destination.write_bytes(data)
            files.append({"path": relative, "bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()})

        for name in PUBLIC_ASSETS:
            put("public/" + name, regular_file(ROOT / "public" / name), LIMITS["asset"])
        for name in SHELL:
            data = regular_file(ROOT / "assets" / "shell" / name)
            data.decode("utf-8")
            put("shell/" + name, data, LIMITS["shell"])
        for name in CONTENT:
            data = regular_file(ROOT / "content" / name)
            data.decode("utf-8")
            put("content/" + name, data, LIMITS["content"])
        trust = []
        for index, der in enumerate(read_ca_bundle(ca_bundle)):
            relative = "trust/anchor-%03d.der" % index
            put(relative, der, MAX_CERTIFICATE_BYTES)
            trust.append(relative)

        files.sort(key=lambda item: item["path"])
        inventory = {
            "schemaVersion": 1,
            "kind": "protos-website-prepared-data",
            "listen": {"address": address, "port": port},
            "trustAnchors": trust,
            "files": files,
        }
        (staging / "inventory.json").write_text(json.dumps(inventory, indent=2, sort_keys=True) + "\n", encoding="utf-8")

        if output.exists():
            previous = Path(tempfile.mkdtemp(prefix=".data.previous-", dir=str(output.parent)))
            previous.rmdir()
            os.rename(output, previous)
            os.rename(staging, output)
            shutil.rmtree(previous)
        else:
            os.rename(staging, output)
        return len(files), len(trust)
    finally:
        if staging.exists():
            shutil.rmtree(staging)


def verify(output):
    """Verify an already prepared data directory against its inventory."""
    output = Path(output).resolve()
    inventory = json.loads((output / "inventory.json").read_text(encoding="utf-8"))
    if inventory.get("kind") != "protos-website-prepared-data":
        raise PreparationError("unexpected inventory kind")
    listed = {}
    for item in inventory.get("files", []):
        listed[item["path"]] = item
    actual = set()
    for path in output.rglob("*"):
        if path.is_symlink():
            raise PreparationError("symlink in prepared data: %s" % path)
        if path.is_file() and path.name != "inventory.json":
            actual.add(str(path.relative_to(output)))
    if actual != set(listed):
        raise PreparationError("prepared files differ from the inventory")
    for name, item in listed.items():
        data = (output / name).read_bytes()
        if len(data) != item["bytes"] or hashlib.sha256(data).hexdigest() != item["sha256"]:
            raise PreparationError("prepared file differs from inventory: %s" % name)
    for anchor in inventory.get("trustAnchors", []):
        if anchor not in listed or not anchor.startswith("trust/"):
            raise PreparationError("trust anchor not inventoried: %s" % anchor)
        check_der_certificate((output / anchor).read_bytes())
    if not inventory.get("trustAnchors"):
        raise PreparationError("empty trust set")
    for name in PUBLIC_ASSETS:
        if "public/" + name not in listed:
            raise PreparationError("missing public asset: %s" % name)
    return len(listed)


def main(argv):
    parser = argparse.ArgumentParser(description="Prepare the Protos website data directory")
    parser.add_argument("--ca-bundle", help="explicitly selected PEM CA bundle (required to prepare)")
    parser.add_argument("--verify-only", action="store_true", help="verify an existing prepared directory")
    parser.add_argument("--output", default=str(DEFAULT_OUTPUT))
    parser.add_argument("--listen-address", default="127.0.0.1",
                        help="IPv4 backend address (loopback by default)")
    parser.add_argument("--listen-port", type=int, default=18080)
    args = parser.parse_args(argv)
    if args.verify_only:
        try:
            count = verify(args.output)
        except (PreparationError, OSError, ValueError, KeyError) as error:
            print("PROTOS_WEBSITE_DATA=FAIL %s" % error, file=sys.stderr)
            return 1
        print("PROTOS_WEBSITE_DATA=VERIFIED files=%d output=%s" % (count, args.output))
        return 0
    if not args.ca_bundle:
        print("PROTOS_WEBSITE_DATA=FAIL --ca-bundle is required", file=sys.stderr)
        return 1
    try:
        count, anchors = prepare(args.output, args.ca_bundle, args.listen_address, args.listen_port)
    except (PreparationError, OSError, UnicodeDecodeError, ValueError) as error:
        print("PROTOS_WEBSITE_DATA=FAIL %s" % error, file=sys.stderr)
        return 1
    print("PROTOS_WEBSITE_DATA=PREPARED files=%d trustAnchors=%d output=%s" % (count, anchors, args.output))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
