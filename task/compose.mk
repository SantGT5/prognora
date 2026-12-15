#----
##@ Compose
#----

build: ## Build the edge and mock cloud images
	$(call compose,override,build)
.PHONY: build

up: ## Build and start everything, with the mock cloud
	$(call compose,override,up -d --build)
.PHONY: up

down: ## Stop and remove the containers (keeps the saved HIs)
	$(call compose,override,down)
.PHONY: down

stop: ## Stop the containers
	$(call compose,override,stop)
.PHONY: stop

restart: ## Restart the containers (doesn't reload .env: use make up for that)
	$(call compose,override,restart)
.PHONY: restart

ps: ## Show the containers
	$(call compose,override,ps)
.PHONY: ps

logs: ## Follow the edge log (Ctrl-C to stop)
	$(call compose,override,logs -f edge)
.PHONY: logs

# One shell command, so "down -v" can't run without a yes
clean: ## Delete the containers and all stored data, saved HIs too (asks first)
	@printf "This deletes all stored data, including the saved HIs that were not sent yet. Type yes to continue: "; \
	read answer; \
	if [ "$$answer" = yes ]; then \
		$(call compose,override,down -v); \
	else \
		echo "Stopped: nothing was deleted."; \
	fi
.PHONY: clean
