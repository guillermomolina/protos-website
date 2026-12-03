# Protos-native website: local development workflow.
#
#   make prepare CA_BUNDLE=/etc/ssl/certs/ca-certificates.crt
#   make run     [PROTOS=/home/user/.local/bin/protos]
#   make check   repository and preparation contract validation
#   make test    Protos application tests + repository acceptance checks
#   make smoke   integrated local validation against a running service
#   make clean   remove generated preparation outputs only
#
# No target rebuilds Protos, runs the Protos repository suite, or requires a
# published release.

PROTOS ?= protos
LOG ?= off
CA_BUNDLE ?= /etc/ssl/certs/ca-certificates.crt
DATA_DIR ?= .prepared/data
BIND_ADDR ?= 127.0.0.1
PORT ?= 18080
BASE_URL ?= http://$(BIND_ADDR):$(PORT)
PYTHON ?= python3

.PHONY: help prepare prepare-assets run check test test-native test-transport test-acceptance smoke smoke-fixture clean

help:
	@printf '%s\n' \
	  'make prepare   Prepare local website data' \
	  'make run       Run the Native website service on $(BASE_URL)' \
	  'make check     Validate manifest, lock, prepared data and fixtures' \
	  'make test      protos run WebsiteTests + repository acceptance checks' \
	  'make test-transport  Real UrlClient/Timing contract tests (loopback)' \
	  'make smoke     HTTP acceptance against a running local service' \
	  'make clean     Remove generated preparation outputs'

prepare: prepare-assets

prepare-assets:
	$(PYTHON) scripts/prepare-assets.py --ca-bundle "$(CA_BUNDLE)" --output "$(DATA_DIR)" \
	  --listen-address "$(BIND_ADDR)" --listen-port "$(PORT)"

run:
	PROTOS="$(PROTOS)" DATA_DIR="$(abspath $(DATA_DIR))" sh scripts/run-local.sh --log="$(LOG)"

# Verify prepared local inputs and the package manifest.
check:
	$(PROTOS) package manifest
	$(PYTHON) scripts/prepare-assets.py --verify-only --output "$(DATA_DIR)"
	$(PYTHON) -m unittest discover -s tests/acceptance -p 'test_*.py'
	git diff --check

test: test-native test-acceptance

# Pure unit suites: no capability is granted.
test-native:
	$(PROTOS) run WebsiteTests

# Real UrlClient/Timing contract tests against the loopback fixture server
# (test-only entry; minimal grants).
test-transport:
	$(PYTHON) tests/support/fixture_server.py --port 18181 & server=$$!; \
	  trap 'kill $$server' EXIT; sleep 1; \
	  $(PROTOS) run --allow-network --allow-resolver --allow-timing TransportTests

test-acceptance:
	$(PYTHON) -m unittest discover -s tests/acceptance -p 'test_*.py'

smoke:
	$(PYTHON) scripts/smoke-production.py --base-url '$(BASE_URL)' --mode public

smoke-fixture:
	$(PYTHON) scripts/smoke-production.py --base-url '$(BASE_URL)' --mode fixture

clean:
	rm -rf .prepared
