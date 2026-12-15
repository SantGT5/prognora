#----
##@ Compose
#----

start/local: ## Build and start everything, with the mock cloud
	$(call compose,override,up --build)
.PHONY: start/local
