#!/bin/sh
# Builds the images and writes everything for an offline install to dist/.
# Needs internet and a filled-in .env (README.md, "Set it up"); .env itself is not exported.
set -eu
cd "$(dirname "$0")"

export EDGE_PLATFORM=linux/amd64 # the customer's laptop; wins over .env

# Image names and version come from the Compose files.
edge=$(docker compose config --images fix-logs-owner) # same image as edge
db=$(docker compose config --images db)
cloud=$(docker compose config --images cloud)
version=${edge##*:}

for doc in INSTALL.md README.md; do
    grep -qF "prognora-edge-$version.tar.gz" "$doc" || { echo "$doc: update the version to $version" >&2; exit 1; }
done

# save_images <folder> <name> <image>...: writes <name>.tar.gz and its checksum to <folder>
save_images() (
    cd "$1"
    name=$2
    shift 2
    # Not piped into gzip, because that would hide an error. Fails if an image isn't linux/amd64.
    docker save --platform "$EDGE_PLATFORM" -o "$name.tar" "$@"
    gzip "$name.tar"
    shasum -a 256 "$name.tar.gz" > "$name.tar.gz.sha256"
)

docker compose build
docker pull --platform "$EDGE_PLATFORM" "$db"

# For the customer
customer=dist/prognora-edge-$version
rm -rf dist
mkdir -p "$customer/model"
cp docker-compose.yml .env.example INSTALL.md "$customer/"
cp model/model.enc "$customer/model/"
save_images "$customer" "prognora-edge-$version" "$edge" "$db"

# Testing only, never for a customer
save_images dist "prognora-mock-cloud-testing-only-$version" "$cloud"

echo "Done. For the customer: $customer/"
