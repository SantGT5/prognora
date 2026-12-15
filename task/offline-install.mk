#----
##@ Offline install
#----

export: ## Build and export everything for an offline install to dist/
	./export.sh
.PHONY: export

verify: ## Check the checksums of both files in dist/
	cd dist && shasum -a 256 -c prognora-mock-cloud-*.sha256
	cd dist/prognora-edge-* && shasum -a 256 -c *.sha256
.PHONY: verify

load: ## Load both files in dist/ into Docker
	docker load -i dist/prognora-edge-*/prognora-edge-*.tar.gz
	docker load -i dist/prognora-mock-cloud-*.tar.gz
.PHONY: load

up-offline: ## Start the loaded images, without building or downloading
	EDGE_PLATFORM=linux/amd64 $(call compose,override,up -d --no-build --pull never)
.PHONY: up-offline
