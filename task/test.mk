#----
##@ Test
#----

# The key and the other required settings are dummies: the tests never see the real .env.
# grep, because config --images edge would also list the images edge depends on.
test: ## Run the unit tests in the edge image (run make start/local first)
	@image=$$($(call compose,override,config --images) | grep '^prognora-task-edge:') && \
	docker run --rm --pull never -v "$(CURDIR)/edge:/edge:ro,z" -w /edge \
		-e MODEL_KEY=test -e STRUCTURE_ID=test -e DB_PASSWORD=test \
		"$$image" python -m unittest discover -s tests
.PHONY: test
