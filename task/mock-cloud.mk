#----
##@ Mock cloud
#----

ms ?= 3000
last ?= 20

cloud-status: ## Show the mode and the counters
	@curl -sS "$(CONTROL_PANEL)/status"
.PHONY: cloud-status

cloud-up: ## Back to normal
	@curl -sS "$(CONTROL_PANEL)/mode?set=up"
.PHONY: cloud-up

cloud-down: ## The cloud refuses everything
	@curl -sS "$(CONTROL_PANEL)/mode?set=down"
.PHONY: cloud-down

cloud-slow: ## The cloud answers slowly | ms=3000
	@curl -sS "$(CONTROL_PANEL)/mode?set=slow&ms=$(ms)"
.PHONY: cloud-slow

cloud-received: ## Show what the cloud received | last=20
	@curl -sS "$(CONTROL_PANEL)/received?last=$(last)"
.PHONY: cloud-received

cloud-stop: ## Switch the mock cloud off (to start it again, repeat make start/local or make up-offline)
	$(call compose,override,stop cloud)
.PHONY: cloud-stop

edge-kill: ## Simulate a power cut on the edge (to start it again, repeat make start/local or make up-offline)
	$(call compose,override,kill -s SIGKILL edge)
.PHONY: edge-kill
