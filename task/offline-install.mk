#----
##@ Offline install
#----

export: ## Build and export everything for an offline install to dist/
	./export.sh
.PHONY: export

verify: ## Check the checksums of both files in dist/
	@cd dist && shasum -a 256 -c prognora-mock-cloud-*.sha256
	@cd dist/prognora-edge-* && shasum -a 256 -c *.sha256
.PHONY: verify

load: ## Load both files in dist/ into Docker
	docker load -i dist/prognora-edge-*/prognora-edge-*.tar.gz
	docker load -i dist/prognora-mock-cloud-*.tar.gz
.PHONY: load

# Uses the exported package and the .env in it, like the customer, not the .env of this folder
up-offline: ## Start the loaded images with the .env in dist/prognora-edge-*/, plus the mock cloud
	@ls dist/prognora-edge-*/.env >/dev/null 2>&1 || { \
		echo "No .env in dist/prognora-edge-*/: copy .env.example to .env there and fill it in (README.md)" >&2; exit 1; }
	EDGE_PLATFORM=linux/amd64 docker compose --env-file dist/prognora-edge-*/.env \
		-f dist/prognora-edge-*/docker/compose.yaml -f docker/compose.override.yml \
		up -d --no-build --pull never
.PHONY: up-offline
