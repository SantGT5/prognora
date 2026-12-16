# Prognora starter kit

This kit is the starting point for the task described in the brief you received
with it. The brief says what to do; this file only explains how to run the kit.

## What's inside

| Path                                         | What it is                                                                                                                                                                                                                                                                |
| -------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `edge/`                                      | The **edge service**, which runs on the customer's machine. It reads sensor data, turns it into model input, runs our model and sends the result, the **Health Indicator (HI)**, to our cloud. It's a first working version: it runs, but it isn't ready for a real site. |
| `edge/app/sensor.py`                         | Simulated sensors (accelerometers, fibre-optic strain, temperature). Treat it as given.                                                                                                                                                                                   |
| `edge/app/transform.py`, `edge/app/model.py` | Stand-ins for our transformation code and our trained model. Treat them as given.                                                                                                                                                                                         |
| `model/model.enc`                            | The trained model, encrypted.                                                                                                                                                                                                                                             |
| `model/model.key`                            | The key that decrypts it. Git ignores it, so a clone doesn't have it: copy it from the original starter kit. At a customer this key is supplied separately from the software.                                                                                             |
| `cloud/`                                     | A mock of **our cloud**. It receives HI values and sends back a prognosis (remaining useful life, RUL). Treat it as given.                                                                                                                                                |
| `docker/compose.yaml`                        | What the customer runs: the edge service and its database. The edge gets 1 CPU and 512 MB.                                                                                                                                                                                |
| `docker/compose.override.yml`                | Testing only: adds the mock cloud and the builds, and cuts off the internet.                                                                                                                                                                                              |
| `docker/compose.debug.yml`                   | Testing only: publishes the queue database on this machine.                                                                                                                                                                                                               |
| `docker/stack/edge/Dockerfile`               | Builds the edge image.                                                                                                                                                                                                                                                    |
| `Makefile`, `task/`                          | Short `make` commands for most steps below.                                                                                                                                                                                                                               |
| `export.sh`                                  | Builds the images and exports them for an offline install.                                                                                                                                                                                                                |
| `INSTALL.md`                                 | Install steps for the customer.                                                                                                                                                                                                                                           |
| `.env.example`                               | Template for `.env`, the settings of the edge service.                                                                                                                                                                                                                    |

The HI is one number per time window. It is low while the structure is healthy
and rises as the structure degrades.
In this simulation one structure's whole life lasts one hour and starts at every full
hour (UTC), so the first HI can already be high.
The first prognoses show `RUL nan`: the cloud needs enough HI values to see a
trend before it can forecast. That is expected, and the first forecasts are rough.

## Requirements

A container engine with Compose v2, on any operating system: Docker Engine on
Linux, Docker Desktop on Windows or Mac, OrbStack or Colima on Mac. Podman also
works, but say so in your report. About 2 GB of free disk space and internet
access while building.

Check before you start:

```bash
docker compose version
```

If it doesn't work, email us before spending time on it.

## Set it up

All settings of the edge service are in `.env`, which is never committed. Create it once
from the template `.env.example`:

```bash
cp .env.example .env
```

Then open `.env` and fill in:

- `MODEL_KEY`: the contents of `model/model.key` (not in a git clone, see "What's inside")
- `STRUCTURE_ID`: the structure being measured, for example `wing-panel-07`
- `CLOUD_URL`: the mock cloud, `http://cloud:8080/v1/hi`

If one is missing, every `docker compose` command stops with an error that names it.
After changing `.env`, run `docker compose up -d`: a restart doesn't reload it.

The template is made for the customer, who doesn't get the mock cloud. To run it here, change
the `COMPOSE_FILE` line to:

```text
COMPOSE_FILE=docker/compose.yaml,docker/compose.override.yml
```

Run all commands from this folder.

## Run it

```bash
docker compose up -d --build
docker compose logs -f edge          # watch the HI and the prognosis arrive
docker compose down                  # stop; add -v to also delete stored data
```

By default, all images are `linux/amd64`, like the customer's laptop. A Mac with
an Apple chip emulates them, so they run slower there. To avoid that, set
`EDGE_PLATFORM=linux/arm64` in `.env` and run `docker compose up -d --build`.

## Short commands with make

On Mac and Linux, `make` lists the short commands, for example:

```bash
make start/local     # build and start everything, and show the logs
make test            # run the unit tests (after make start/local)
make cloud-slow ms=3000
```

`make start/local` keeps running: use a second terminal for other commands. Ctrl-C stops
everything.

`make` also needs `.env`, but ignores its `COMPOSE_FILE` line. Windows has no `make`: use the
`docker compose` commands.

## Export it for an offline install

On a machine with internet, after "Set it up":

```bash
./export.sh
```

It always exports `linux/amd64` images and needs Docker 28 or newer. `dist/` then contains:

- `prognora-edge-1.0.0/`: everything the customer gets. The model key isn't in it: send it
  separately.
- `prognora-mock-cloud-testing-only-1.0.0.tar.gz` and its checksum: the mock cloud. Never
  give it to a customer.

If your `.env` says `EDGE_PLATFORM=linux/arm64`, run `docker compose up -d --build`
afterwards, because the export replaces your local images.

## Run it offline with the mock cloud

This runs the exported images from this folder, without building or downloading.

1. Check both files. Each must say `OK`:

   ```bash
   (cd dist/prognora-edge-1.0.0 && shasum -a 256 -c prognora-edge-1.0.0.tar.gz.sha256)
   (cd dist && shasum -a 256 -c prognora-mock-cloud-testing-only-1.0.0.tar.gz.sha256)
   ```

   On Windows, use PowerShell. It must print `True` twice:

   ```powershell
   foreach ($f in "dist/prognora-edge-1.0.0/prognora-edge-1.0.0.tar.gz", "dist/prognora-mock-cloud-testing-only-1.0.0.tar.gz") {
       (Get-FileHash $f).Hash -eq (-split (Get-Content "$f.sha256"))[0]
   }
   ```

2. Load both files:

   ```bash
   docker load -i dist/prognora-edge-1.0.0/prognora-edge-1.0.0.tar.gz
   docker load -i dist/prognora-mock-cloud-testing-only-1.0.0.tar.gz
   ```

3. Create `.env` inside the exported folder, like the customer does. The `.env` of this folder
   isn't used here:

   ```bash
   cp dist/prognora-edge-1.0.0/.env.example dist/prognora-edge-1.0.0/.env
   ```

   Fill in `MODEL_KEY`, `STRUCTURE_ID` and `CLOUD_URL` as in "Set it up", and leave the other
   lines as they are.

4. Start the images you loaded (`make up-offline`). If you see `No such image`, do step 2 first:

   ```bash
   docker compose --env-file dist/prognora-edge-1.0.0/.env -f dist/prognora-edge-1.0.0/docker/compose.yaml -f docker/compose.override.yml up -d --no-build --pull never
   ```

This `.env` holds the model key: delete it before you give the folder to a customer.
`./export.sh` empties `dist/`, so it deletes this `.env` too.

## Test the cloud link

The mock cloud has a control panel at http://localhost:18081:

```bash
curl localhost:18081/status                    # mode and counters
curl "localhost:18081/mode?set=down"           # cloud refuses everything
curl "localhost:18081/mode?set=slow&ms=3000"   # cloud answers slowly
curl "localhost:18081/mode?set=up"             # back to normal
curl "localhost:18081/received?last=20"        # what the cloud actually received
```

The control panel works in a browser too: open those addresses directly. On
Windows PowerShell, type `curl.exe` instead of `curl`.

You can also switch it off completely with `docker compose stop cloud`, and
simulate a power cut on the edge with `docker compose kill -s SIGKILL edge`. Docker treats
this as a manual stop, so unlike after a real power cut, `edge` stays down until you run
`docker compose up -d`.

The edge service writes its log to `/app/logs/edge.log` inside its container. Each file is
at most 10 MB and 5 old files are kept, so this log never takes more than 60 MB.

To inspect the saved HI queue (testing only, never on a customer site), run:

```bash
docker compose --env-file .env -f docker/compose.yaml -f docker/compose.override.yml -f docker/compose.debug.yml up -d
```

Then connect any MySQL/MariaDB client to `127.0.0.1:13306` as user `edge` (table `edge.queue`),
with `DB_PASSWORD` from `.env`. If a local MySQL already uses 13306, change the port in
`docker/compose.debug.yml`. `docker compose up -d` closes the port again. Opening and closing it
both restart the database, and HIs made during those seconds are lost.

## If something doesn't work

- **`docker compose` is not found, but `docker-compose` is:** you have the old
  Compose v1. Install Compose v2 (it comes with current Docker Desktop and Docker
  Engine).
- **`no configuration file provided: not found`:** run the command from this folder, after
  you created `.env`. If it still fails, your `.env` is older than the `docker/` folder: add the
  two `COMPOSE_` lines from `.env.example`, with the override file as in "Set it up".
- **"port is already allocated" for 18081:** another program uses that port. In
  `docker/compose.override.yml`, change `127.0.0.1:18081:8081` to, for example,
  `127.0.0.1:18082:8081`, and use 18082 in the addresses above
  and in the `Makefile`.
- **`localhost` doesn't answer:** try `127.0.0.1` instead, e.g.
  `http://127.0.0.1:18081/status`.
- **The build fails while downloading:** building needs internet access to
  Docker Hub and the Python package index. Some company networks and VPNs block
  them; try another network.

Anything else: email us.
