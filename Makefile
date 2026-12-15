#----
# Imports
#----

include $(wildcard task/*.mk)

#----
# Variables
#----

.DEFAULT_GOAL := help

CONTROL_PANEL := http://localhost:18081

# Order of the groups in make help
HELP_SECTIONS := Getting started, Run, Test, Mock cloud, Debug, Offline install

#----
##@ Getting started
#----

env: ## Create .env from the template (never overwrites it)
	@if [ -e .env ]; then \
		echo ".env already exists: not changed"; \
	else \
		cp .env.example .env && echo "Created .env: now fill in MODEL_KEY, STRUCTURE_ID and CLOUD_URL"; \
	fi
.PHONY: env

urls: ## Show the urls to the running applications
	@echo "*------"
	@echo "* Prognora Task"
	@echo "*"
	@echo "* Mock cloud: $(CONTROL_PANEL)/status"
	@echo "* Queue database: 127.0.0.1:13306 (only after make debug)"
	@echo "*------"
.PHONY: urls
