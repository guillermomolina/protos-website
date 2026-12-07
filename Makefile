# Protos-native website: local development workflow.
#
#   make prepare CA_BUNDLE=/etc/ssl/certs/ca-certificates.crt
#   make run     [PROTOS=/home/user/.local/bin/protos]
#   make check   repository and preparation contract validation
#   make test    functional + repository groups (standard Protos Test Tool)
#   make test-performance  offline performance workloads (serial, timed)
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
# Standard Test Tool (`protos test`, TOOL017 / D278-C1). Group-specific
# argument variables forward official focal selectors (--file, --directory,
# --case) and sharding (--shard-count, --shard-run) unchanged to one group.
# TEST_ARGS is a group-local alias accepted only by an individual group
# target; aggregate `make test` / `make check` reject a non-empty TEST_ARGS.
TEST_JOBS ?= 8
REPOSITORY_TEST_JOBS ?= 4
PERFORMANCE_TEST_JOBS ?= 1
NATIVE_TEST_ARGS ?=
REPOSITORY_TEST_ARGS ?=
PERFORMANCE_TEST_ARGS ?=
TEST_ARGS ?=
LIST_GROUP ?= default

.PHONY: help prepare prepare-assets run check test test-aggregate-guard test-tool-check test-native test-repository test-acceptance test-performance test-list test-transport smoke smoke-fixture clean

help:
	@printf '%s\n' \
	  'make prepare   Prepare local website data' \
	  'make run       Run the Native website service on $(BASE_URL)' \
	  'make check     Validate manifest, lock, prepared data and fixtures' \
	  'make test      Functional and repository groups (TEST_ARGS rejected)' \
	  'make test-tool-check  Discovery-only probe requiring project testing (TOOL017)' \
	  'make test-native      Functional group; NATIVE_TEST_ARGS or TEST_ARGS' \
	  'make test-repository  Repository group; REPOSITORY_TEST_ARGS or TEST_ARGS' \
	  'make test-performance Performance group; PERFORMANCE_TEST_ARGS or TEST_ARGS' \
	  'make test-list LIST_GROUP=default|repository|performance  One group listing' \
	  'make test-transport   Real UrlClient/Timing contract tests (loopback)' \
	  'make smoke     HTTP acceptance against a running local service' \
	  'make clean     Remove generated preparation outputs'

prepare: prepare-assets

prepare-assets:
	bash scripts/prepare-assets.sh --ca-bundle "$(CA_BUNDLE)" --output "$(DATA_DIR)" \
	  --listen-address "$(BIND_ADDR)" --listen-port "$(PORT)"

run:
	PROTOS="$(PROTOS)" DATA_DIR="$(abspath $(DATA_DIR))" sh scripts/run-local.sh --log="$(LOG)"

# Verify prepared local inputs and the package manifest.
check: test-aggregate-guard
	$(PROTOS) package manifest
	bash scripts/prepare-assets.sh --verify-only --output "$(DATA_DIR)"
	$(MAKE) test-repository
	git diff --check

test: test-aggregate-guard
	$(MAKE) test-native
	$(MAKE) test-repository

# A selector in TEST_ARGS would reach every group of an aggregate run (a
# functional --file to repository Cases, a CaseRef to the wrong group).
test-aggregate-guard:
	$(if $(strip $(TEST_ARGS)),$(error TEST_ARGS is ambiguous for aggregate targets; use NATIVE_TEST_ARGS, REPOSITORY_TEST_ARGS or PERFORMANCE_TEST_ARGS, or run one group target))
	@:

# Discovery-only capability probe. Older Test Tools (v0.4.272) silently
# ignore --project and --group and would select the Protos repository corpus;
# the website-local --file selector cannot match there. --list-cases never
# runs Test bodies. The Protos result is captured before jq runs, and CaseRefs
# are only required to be non-empty Strings (never decoded).
test-tool-check:
	@listing="$$($(PROTOS) test --project . \
	    --group default \
	    --file tests/native/UtilitiesTest.protos \
	    --list-cases)"; status=$$?; \
	if [ $$status -ne 0 ]; then \
	  echo "test-tool-check: '$(PROTOS) test --project .' failed (exit $$status); a Protos runtime with TOOL017 project testing is required" >&2; \
	  exit 1; \
	fi; \
	if ! printf '%s\n' "$$listing" | jq -e '.schema == "protos.test.cases/v1" and (.cases | type == "array" and length > 0) and all(.cases[]; (.ref | type == "string" and length > 0))' >/dev/null; then \
	  echo "test-tool-check: no website protos.test.cases/v1 listing; project testing (TOOL017) is unavailable in this runtime" >&2; \
	  exit 1; \
	fi

# Functional group (tests.toml `default`): no capability is granted.
test-native: test-tool-check
	$(PROTOS) test --project . \
	  --group default \
	  --jobs $(TEST_JOBS) $(NATIVE_TEST_ARGS) $(TEST_ARGS)

# Repository contract group: read-only filesystem confined to the checkout.
test-repository: test-tool-check
	$(PROTOS) test --project . \
	  --group repository --fixtures . \
	  --jobs $(REPOSITORY_TEST_JOBS) $(REPOSITORY_TEST_ARGS) $(TEST_ARGS)

# Former target name kept as an alias for existing callers.
test-acceptance: test-repository

# Offline performance workloads: never part of `test` or `check`; serial by
# default so workloads do not contend with each other.
test-performance: test-tool-check
	$(PROTOS) test --project . \
	  --group performance \
	  --allow-timing \
	  --fixtures tests/fixtures \
	  --show-output \
	  --jobs $(PERFORMANCE_TEST_JOBS) $(PERFORMANCE_TEST_ARGS) $(TEST_ARGS)

# One ordinary Test Tool JSON listing for exactly one group.
test-list: test-tool-check
	$(PROTOS) test --project . --group $(LIST_GROUP) --list-cases

# Real UrlClient/Timing contract tests against the loopback fixture server
# (test-only entry; minimal grants). Kept outside `protos test`: the Test
# Tool grants no Network or Resolver capability and Cases cannot start the
# external fixture server.
test-transport:
	$(PYTHON) tests/support/fixture_server.py --port 18181 & server=$$!; \
	  trap 'kill $$server' EXIT; sleep 1; \
	  $(PROTOS) run --allow-network --allow-resolver --allow-timing TransportTests

smoke:
	$(PYTHON) scripts/smoke-production.py --base-url '$(BASE_URL)' --mode public

smoke-fixture:
	$(PYTHON) scripts/smoke-production.py --base-url '$(BASE_URL)' --mode fixture

clean:
	rm -rf .prepared
