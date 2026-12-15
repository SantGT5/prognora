#----
##@ Test
#----

# The key and the other required settings are dummies: the tests never see the real .env.
# fix-logs-owner uses the edge image; asking for edge would also list the images it depends on.
test: ## Run the unit tests in the edge image (needs make build first)
	@image=$$($(call compose,override,config --images fix-logs-owner)) && \
	docker run --rm --pull never -v "$(CURDIR)/edge:/edge:ro,z" -w /edge \
		-e MODEL_KEY=test -e STRUCTURE_ID=test -e DB_PASSWORD=test \
		"$$image" python -m unittest discover -s tests
.PHONY: test
