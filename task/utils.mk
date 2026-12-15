#----
##@ Getting started
#----

help: ## Show this command list (default)
	@awk -v sections='$(HELP_SECTIONS)' ' \
		BEGIN { FS = ":.*##"; n = split(sections, want, ","); for (i = 1; i <= n; i++) gsub(/^[ \t]+|[ \t]+$$/, "", want[i]) } \
		/^##@ / { group = substr($$0, 5); gsub(/^[ \t]+|[ \t]+$$/, "", group); next } \
		/^[a-zA-Z0-9][a-zA-Z0-9_\/.-]*:.*##/ { \
			desc = $$2; usage = ""; \
			if (match(desc, /\|/)) { usage = substr(desc, RSTART + 1); desc = substr(desc, 1, RSTART - 1) } \
			gsub(/^[ \t]+|[ \t]+$$/, "", desc); gsub(/^[ \t]+|[ \t]+$$/, "", usage); \
			g = (group == "" ? "Other" : group); \
			if (!(g in body)) order[++k] = g; \
			body[g] = body[g] sprintf("  \033[36m%-22s\033[0m %s\n", $$1, desc); \
			if (usage != "") body[g] = body[g] sprintf("  %-22s \033[2m↳ make %s %s\033[0m\n", "", $$1, usage); \
		} \
		END { \
			printf "\n\033[1mUsage:\033[0m make \033[36m<target>\033[0m\n"; \
			for (i = 1; i <= n; i++) if (want[i] in body) { printf "\n\033[1m%s\033[0m\n", want[i]; printf "%s", body[want[i]]; done[want[i]] = 1 } \
			for (i = 1; i <= k; i++) if (!(order[i] in done)) { printf "\n\033[1m%s\033[0m\n", order[i]; printf "%s", body[order[i]] } \
			printf "\n"; \
		}' $(filter %.mk Makefile,$(MAKEFILE_LIST))
.PHONY: help

# Check that given variables are set and all have non-empty values.
#
# Params:
#   1. Variable name(s) to test.
#   2. (optional) Error message to print.
#
# Usage:
# $(call check_defined, MY_FLAG)
# $(call check_defined, MY_FLAG1 MY_FLAG2)
#
# $(call check_defined, \
#             MY_FLAG1 \
#             MY_FLAG2, \
#         CUSTOM_ERROR_MESSAGE)
define check_defined
$(foreach var,$1, \
    $(if $(value $(var)),, \
        $(error Undefined variable `$(var)`$(if $2, ($(strip $(value 2)))))))
endef

# validate_enum: Check if a value is in a list of valid options.
# Params:
#   1. Value to check.
#   2. Space-separated list of valid values.
#   3. Variable name (for error message).
#
# Usage:
# 	pause_timeout ?= 120
#   VALID_TIMEOUTS := 120 180 240 300
#
#   $(call validate_enum,$(pause_timeout),$(VALID_TIMEOUTS),"pause_timeout")
define validate_enum
	@if ! echo "$(2)" | grep -qw "$(1)"; then \
		echo "❌ Error: Invalid value for $(3): '$(1)'. Must be one of: $(2)"; \
		exit 1; \
	fi
endef

# Usage examples:
#   Run the test setup (with the mock cloud) with build:
#     $(call compose,override,up -d --build)
#
#   Also publish the queue database:
#     $(call compose,override debug,up -d)
#
# This macro runs docker compose with the base file and zero or more extra files.
# Arguments:
#   1 - extra files, separated by spaces (override debug -> docker/compose.override.yml
#       and docker/compose.debug.yml)
#   2 - docker compose command (e.g., up -d --build, logs -f edge)
define compose
	docker compose --env-file .env -f docker/compose.yaml \
		$(foreach file,$(1),-f docker/compose.$(file).yml) $(2)
endef
