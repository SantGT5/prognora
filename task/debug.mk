#----
##@ Debug
#----

debug: ## Start everything and publish the queue database on 127.0.0.1:13306 (needs make build or make up first)
	$(call compose,override debug,up -d)
.PHONY: debug
