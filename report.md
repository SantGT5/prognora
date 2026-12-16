# My Prognora notes

## What it does

The edge service runs on a laptop at the customer's site. It reads sensors 50 times per second. Every 100 samples (2 seconds) it runs our model and gets one number, the Health Indicator (HI). The HI is low when the structure is healthy and rises as it wears out.

Each HI is sent to our cloud, which answers with the remaining useful life (RUL) in hours.

```text
sensors -> transform -> model -> HI -> saved in MariaDB -> sent to cloud -> RUL in the log
```

## What I changed

| Problem                                                            | Fix                                                                            | PR  |
| ------------------------------------------------------------------ | ------------------------------------------------------------------------------ | --- |
| Every message also contained `features`, made from raw sensor data | Only five fields can leave: `structure_id`, `seq`, `ts`, `hi`, `model_version` | #12 |
| Waiting HIs were only in memory, so a power cut lost them          | Each HI is saved in MariaDB first and deleted only after the cloud confirms it | #13 |
| A slow cloud stopped the measuring                                 | A separate thread does the sending, with a 5 second timeout                    | #13 |
| The cloud changes its reply format after 150 messages              | The service reads both formats                                                 | #14 |
| Nothing restarted after a crash, and logs grew without limit       | Restart policy, and log files with a maximum size                              | #15 |
| The container ran as root and versions weren't fixed               | Non-root user, fixed versions, always `linux/amd64`                            | #16 |
| The model key was in the compose file                              | The key is in `.env`, and we send it separately                                | #17 |
| Installing needed internet                                         | `export.sh` makes a folder with the images and a checksum                      | #18 |

## Install

The customer gets a folder from `export.sh`. The service never builds or pulls images when it starts, so the only thing the laptop needs internet for is reaching our `cloud`.

1. IT installs Docker Desktop and sets Windows to sign in automatically (Docker Desktop doesn't start until someone is signed in).
2. Copy the folder to the laptop, check the checksum, load the images.
3. Put the model key, structure id and cloud address in `.env`. The key is sent separately.
4. `docker compose up -d`. After a reboot, Docker Desktop and the service start on their own.

## Update and rollback

For an update, we test a new folder from `export.sh` and send it the same way as the first install. The customer already has the model key.

Keep the old folder on the laptop. Don't run `docker compose down -v`. It wipes any HIs still waiting to be sent.

**Update:** copy the new folder, check the checksum, load the images, copy `.env` into it, then `docker compose up -d` from the new folder. The database volume stays, so `seq` continues.

**Rollback:** `docker compose up -d` from the old folder. If the old images were overwritten, load them from the old tar.gz first.

## Assumptions

- The cloud in this kit is a mock for our tests. What we run and ship to the customer is `edge` and `db`. That's why `export.sh` leaves the mock out of their folder. The script also writes a testing-only file next to the folder, which we never send.
- The sensors, transform and model were given, and I didn't change them.
- One laptop measures one structure. The laptop is Windows 11, `linux/amd64`, with Docker Desktop already installed before it goes offline. I don't have a Windows machine, so I didn't test the install there.
- The laptop stays on, signs in by itself, and their firewall lets it reach only our real cloud.

## How no HI gets lost

1. The main loop saves the HI in the database. The database gives it a number, `seq`.
2. The sender thread takes the oldest row and sends it.
3. If the cloud answers with a 2xx code, the row is deleted.
4. If not, the sender waits 2 seconds and tries the same row again.

After a power cut the rows are still there, so sending continues where it stopped.

The cloud can get the same HI twice if the connection breaks just after it accepted one. The second copy has the same `seq`, so the cloud can recognise it.

## How the model is protected

The model file is encrypted, and the key isn't in the images or the customer folder. Without the key, the files are useless.

An admin on the laptop can still get the model. They can read the key in `.env` or with `docker inspect`, then decrypt the file. They can also read the model from memory while it runs. Sending the key separately makes this harder, but it can't stop an admin.

## Weak points

- HIs made while the database is down are lost. The log shows `HI not saved`.
- `docker compose down -v` deletes HIs that weren't sent yet, and `seq` starts at 1 again.
- Any 2xx reply counts as confirmed, even if it isn't from our cloud.
- The checksum finds a damaged copy. It doesn't stop someone who changes both the file and the checksum.
- Docker can't limit the service to one internet address. The customer's firewall has to do that.
- The old model key is still in the git history.

## Speed

Measured on an M1 Mac, so these aren't the laptop's numbers. The normal rate is 50 samples per second.

| Image                          | Still on time      | Too slow           |
| ------------------------------ | ------------------ | ------------------ |
| amd64 (what we ship, emulated) | 140,000 per second | 150,000 per second |
| arm64 (native)                 | 262,000 per second | 280,000 per second |

The limit is one full CPU core, because the main loop runs in one Python thread. A second core hardly helps. Memory and the database weren't the problem.

## How AI was used

Tools: Maestri (several agents on one canvas), Claude Code, GitHub issues. Skills: Ponytail (smallest change that works) and Superpowers (tests first, then review).

I split the brief into one issue per problem. For each issue a Maestri team ran a fixed flow: Developer implements → Trimmer cuts extra code → Tester runs the stack → Reviewer checks against the issue. Role prompts and skills kept each agent in that order so they didn't all edit at once.

I looked for a place where the agents made a mess and didn't find one. Reviews still found small cuts and test gaps, but nothing that broke the work.

## Time spent

About 2 hours of work in total.

Finding the sensor rate where the service can't keep up took longer. For that I needed a small table of rate, CPU, memory, and whether HIs stay on time. The numbers are in `SENSOR_RATE.md`.

## Questions I should be able to answer

Why a database and not a file? MariaDB handles power cuts safely and gives each HI a number that isn't used again.

Why a second thread? So a slow or dead cloud can't stop the measuring.

Why delete the row when the reply can't be read? A 2xx code means the cloud accepted the HI. Sending it again would only make a duplicate.

Why does `docker compose` check the key? If only the Python code checked it, the restart policy would restart the service forever.

Why does the laptop sign in by itself? Docker Desktop starts only after someone signs in to Windows.
