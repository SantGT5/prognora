# Results: issue #11

**Neither table is the target laptop's number.** Both were measured on an Apple M1 Mac in Docker Desktop. amd64 (the shipped image) runs emulated by Rosetta, arm64 runs natively. Measured 2026-12-15, edge at 1 CPU and 512 MB, WINDOW_SIZE = rate x 2, cloud `up`.

| Image                           | Highest rate on time | First late rate | Times 50 Hz |
| ------------------------------- | -------------------- | --------------- | ----------- |
| linux/amd64 (shipped, emulated) | 140,000 Hz           | 150,000 Hz      | 2,800x      |
| linux/arm64 (native)            | 262,000 Hz           | 280,000 Hz      | 5,240x      |

Right at the limit a HI can be late for a moment and then catch up: by up to 0.7 s on amd64 and 1.0 s on arm64. On arm64, 246,000 Hz held cleanly in both 120 s runs.

## linux/amd64 (emulated)

| Rate (Hz)               | CPU          | Peak memory   | Mean gap        | On time                      |
| ----------------------- | ------------ | ------------- | --------------- | ---------------------------- |
| 50                      | 1.5%         | 48 MiB        | 2.000 s         | yes                          |
| 500                     | 5.8%         | 46 MiB        | 2.000 s         | yes                          |
| 2,000                   | 13.2%        | 51 MiB        | 2.000 s         | yes                          |
| 5,000                   | 9.9%         | 54 MiB        | 2.000 s         | yes                          |
| 10,000                  | 13.6%        | 63 MiB        | 1.998 s         | yes                          |
| 20,000                  | 21.4%        | 69 MiB        | 2.003 s         | yes                          |
| 40,000                  | 33.7%        | 89 MiB        | 2.003 s         | yes                          |
| 80,000                  | 58.3%        | 126 MiB       | 1.984 s         | yes                          |
| 120,000                 | 82.4%        | 167 MiB       | 2.003 s         | yes                          |
| **140,000** (2 x 120 s) | 92.6 / 92.4% | 190 / 189 MiB | 2.003 / 2.003 s | **yes**                      |
| **150,000** (2 x 120 s) | 98.9 / 99.7% | 199 / 207 MiB | 2.081 / 2.017 s | **LATE**, 4.5 / 0.9 s behind |
| 160,000 (2 x 120 s)     | 99.7 / 99.6% | 209 / 209 MiB | 2.130 / 2.176 s | LATE, 8.1 / 10.4 s behind    |

## linux/arm64 (native)

| Rate (Hz)               | CPU          | Peak memory   | Mean gap        | On time                       |
| ----------------------- | ------------ | ------------- | --------------- | ----------------------------- |
| 50                      | 0.9%         | 29 MiB        | 2.000 s         | yes                           |
| 500                     | 2.8%         | 29 MiB        | 2.000 s         | yes                           |
| 2,000                   | 7.7%         | 32 MiB        | 2.000 s         | yes                           |
| 5,000                   | 7.8%         | 36 MiB        | 2.000 s         | yes                           |
| 10,000                  | 10.3%        | 40 MiB        | 1.998 s         | yes                           |
| 20,000                  | 14.9%        | 49 MiB        | 2.003 s         | yes                           |
| 40,000                  | 24.5%        | 68 MiB        | 2.003 s         | yes                           |
| 80,000                  | 38.3%        | 107 MiB       | 1.984 s         | yes                           |
| 160,000                 | 64.0%        | 192 MiB       | 1.984 s         | yes                           |
| 220,000 (2 x 120 s)     | 83.4 / 83.5% | 259 / 257 MiB | 1.997 / 1.992 s | yes                           |
| 246,000 (2 x 120 s)     | 89.5 / 88.9% | 289 / 291 MiB | 1.994 / 1.994 s | yes                           |
| **262,000** (2 x 120 s) | 94.4 / 97.2% | 303 / 309 MiB | 2.001 / 1.999 s | **yes**, but tight            |
| **280,000** (2 x 120 s) | 99.1 / 98.9% | 328 / 322 MiB | 2.029 / 2.037 s | **LATE**, 1.5 / 2.0 s behind  |
| 320,000                 | 99.6%        | 362 MiB       | 2.393 s         | LATE, 9.8 s behind after 60 s |

Where nothing else is noted, a row is one 60 s run. Rates marked 2 x 120 s also had one 60 s run first (160,000 amd64 included). Near the limit those were less clear: amd64 150,000 Hz still held for 60 s, and arm64 246,000 and 262,000 Hz ended 0.3 s behind. The 120 s runs decide. amd64 150,000 Hz run 2 is inside the 1% rule, but counts as LATE because its lag was growing at the end. CPU = `usage_usec` from the container's cgroup `cpu.stat` over the measured time (100% = the 1 CPU allowed). Memory = cgroup `memory.peak` since the container started, which includes a little for the `docker exec` that reads it.

## What broke first: one Python core is full

The main loop (make a sample, add it to the window, compute features) runs in one Python thread, and that thread can use only one core. Proof:

- **CPU is at 99-100% at every late rate**, and the lag keeps growing.
- **A second CPU doesn't help.** Top speed of the same loop in a throwaway container with 1 and 2 CPUs: amd64 about 151,600 and 152,000 samples/s, arm64 about 268,000 and 275,000. So raising `cpus: 1.0` would not move the limit much.
- **The 1 CPU limit hardly slowed it:** throttled for 0.2-1.3 s of each late 120 s run, about 1% or less.
- **Not memory:** highest peak 362 of 512 MiB, no OOM kill, no restart, 0 hits on the memory limit.
- **Not the database:** it stays at 3-4% of a CPU at every rate, because it still stores one HI per 2 s.
- **Not sending:** no seq missing in any run, no warnings in the edge log, queue empty afterwards.

## CPU per sample (microseconds)

| Part                                          | amd64, at 140,000 Hz | arm64, at 220,000 Hz |
| --------------------------------------------- | -------------------- | -------------------- |
| Simulated sensor (`sample_at`)                | 4.77 (72%)           | 2.29 (62%)           |
| `transform.features`                          | 1.10 (17%)           | 0.76 (21%)           |
| Window handling                               | 0.06 (1%)            | 0.04 (1%)            |
| Rest: the `stream()` loop and its clock calls | 0.65 (10%)           | 0.58 (16%)           |
| Whole loop                                    | 6.58                 | 3.68                 |

Most of the load is the simulated sensor, which a real sensor wouldn't cost. Reading a real sensor has its own cost, which was not measured.

## How "on time" was judged

Two rules in the Plan don't fit as written, so the verdicts above use a corrected version:

1. **"Drift not growing" from 2.000 s.** `sensor.stream()` adds 1/rate to the clock time, and a float that large only has steps of 0.24 microseconds. At high rates each step is rounded, so a window is really 1.984-2.003 s long. This is exact: predicted and measured gap agree within 0.1 ms. It isn't a service falling behind (some gaps are too short). Lag was therefore counted from that rounded schedule. With the rule as written, 10,000 Hz and up would look LATE while CPU is at 14%. At 50 Hz the effect is nil.
2. **"received_at - ts under 2 s".** The sender sleeps RETRY_PAUSE (2 s) when the queue is empty, so a HI that just misses a check waits 2 s or a bit more. That also happens at the normal 50 Hz (3 of 430 HIs, highest 2.05 s). The highest at any rate was 2.6 s and it didn't build up.

## Steps to repeat

1. From the repo root, build arm64 under its own tag: `docker build --platform linux/arm64 -f docker/stack/edge/Dockerfile -t prognora-task-edge:rate-test-arm64 .`
2. Write `/tmp/rate.yml` (for amd64 use image `prognora-task-edge:1.0.0` and platform `linux/amd64`):

```
services:
  edge:
    image: prognora-task-edge:rate-test-arm64
    platform: linux/arm64
    environment:
      SENSOR_RATE_HZ: "262000"
      WINDOW_SIZE: "524000"
      STRUCTURE_ID: rate-test-arm64-262000
```

3. `docker compose --env-file .env -f docker/compose.yaml -f docker/compose.override.yml -f /tmp/rate.yml up -d --no-build --no-deps --force-recreate edge`
4. Wait 20 s, run `docker exec prognora-task-edge-1 cat /sys/fs/cgroup/cpu.stat /sys/fs/cgroup/memory.peak`, wait 120 s, run it again. CPU % = difference in `usage_usec` / 1,200,000.
5. `curl -s 'http://localhost:18081/received?last=70'`: take the gaps between the `ts` values of that structure_id.
6. Back to normal: the command of step 3 without `-f /tmp/rate.yml`, then `docker image rm prognora-task-edge:rate-test-arm64`.
