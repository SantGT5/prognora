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
| `model/model.key`                            | The key that decrypts it. At a customer this key is supplied separately from the software.                                                                                                                                                                                |
| `cloud/`                                     | A mock of **our cloud**. It receives HI values and sends back a prognosis (remaining useful life, RUL). Treat it as given.                                                                                                                                                |
| `docker-compose.yml`                         | Runs both. The edge gets 1 CPU and 512 MB and has no internet.                                                                                                                                                                                                            |
| `.env.example`                               | Template for `.env`, the settings of the edge service.                                                                                                                                                                                                                    |

The HI is one number per time window. It is low while the structure is healthy
and rises as the structure degrades.
In this simulation one structure's whole life lasts one hour.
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

Then open `.env`, paste the contents of `model/model.key` after `MODEL_KEY=`, and set
`STRUCTURE_ID` to the structure being measured, for example `wing-panel-07`. If either is
missing, every `docker compose` command stops with an error that names it.
After changing `.env`, run `docker compose up -d`: a restart doesn't reload it.

## Run it

```bash
docker compose up -d --build
docker compose logs -f edge          # watch the HI and the prognosis arrive
docker compose down                  # stop; add -v to also delete stored data
```

By default, `edge` and `db` are `linux/amd64` images, like the customer's laptop. A Mac with
an Apple chip emulates them, so they run slower there. To avoid that, set
`EDGE_PLATFORM=linux/arm64` in `.env` and run `docker compose up -d --build`.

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

To inspect the saved HI queue (testing only, never on a customer site), run
`docker compose -f docker-compose.yml -f compose.debug.yml up -d`, then connect any
MySQL/MariaDB client to `127.0.0.1:13306` as user `edge` (table `edge.queue`). If a
local MySQL already uses 13306, change the port in `compose.debug.yml`.

## If something doesn't work

- **`docker compose` is not found, but `docker-compose` is:** you have the old
  Compose v1. Install Compose v2 (it comes with current Docker Desktop and Docker
  Engine).
- **"port is already allocated" for 18081:** another program uses that port. In
  `docker-compose.yml`, change `127.0.0.1:18081:8081` to, for example,
  `127.0.0.1:18082:8081`, and use 18082 in the addresses above.
- **`localhost` doesn't answer:** try `127.0.0.1` instead, e.g.
  `http://127.0.0.1:18081/status`.
- **The build fails while downloading:** building needs internet access to
  Docker Hub and the Python package index. Some company networks and VPNs block
  them; try another network.

Anything else: email us.
