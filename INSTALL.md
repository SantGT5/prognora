# Installing the edge service

For the customer's IT person, on Windows 11. Commands are for PowerShell.

The service calculates a Health Indicator (HI) from sensor data about every 2 seconds and
sends it to our cloud. Each message contains only five values: the name of the structure, a
message number (`seq`), the time, the HI and the model version. Raw sensor data is never sent.

This version uses simulated sensors: there is nothing to connect, and the HI and remaining
useful life (RUL) values don't describe a real structure.

The folder we gave you (`prognora-edge-1.0.0`) contains all our software, including the
database. Starting the service never builds or downloads anything, so after the setup the
laptop needs no internet, except to reach our cloud address.

## Before you start (customer's IT, needs admin rights)

Do this, and steps 1 and 2, while the laptop still has internet:

- Use a laptop with an Intel or AMD processor (not Arm) that meets the
  [system requirements of Docker Desktop](https://docs.docker.com/desktop/setup/install/windows-install/)
  and has at least 5 GB of free disk space left after Docker Desktop is installed.
- Check the licence: larger companies and government bodies must pay for Docker Desktop.
- Update WSL, the part of Windows that Docker Desktop runs on. Open PowerShell with **Run as
  administrator** and run `wsl --update`. If WSL isn't installed yet, run
  `wsl --install --no-distribution` instead. Restart if Windows asks for it.
- Install Docker Desktop **for all users**, not per user, because the service runs in its own
  Windows account. Use the installer from Docker's website, not the Microsoft Store, which
  installs it per user. Docker Desktop isn't in our folder.

## Set up the laptop

Docker Desktop only starts after someone signs in to Windows. Until then, nothing is
measured. Once Docker is running, the edge service (`edge`) and its database (`db`)
come back on their own. So the laptop must sign in by itself after a reboot.

### 1. Set up Windows (customer's IT, needs admin rights)

1. Create a Windows account used only for this service. Don't make it an
   administrator. Set its password to never expire, or the automatic sign-in stops working.
2. Make Windows sign in to this account automatically at startup, with the method your
   IT policy allows (for example Microsoft's Autologon tool).

   **Security trade-off:** anyone who can switch on the laptop gets into this account
   without a password. Keep the laptop in a locked room, and give the account no access
   to email, shared folders or other company systems. If you add it to the `docker-users`
   group (step 2), that is close to giving it admin rights on this laptop.

   After the setup, never sign out of this account: that stops the service. Locking the
   screen is fine.

3. Stop the laptop from sleeping on mains power. Open PowerShell with **Run as
   administrator**:

   ```powershell
   powercfg /change standby-timeout-ac 0
   powercfg /change hibernate-timeout-ac 0
   ```

   If the lid will be closed, also set "When I close the lid" to "Do nothing" (plugged
   in) in the Windows power options.

4. Do this last, after step 2, which still needs internet. In your firewall, allow outgoing
   traffic from this laptop only to our cloud address (the `CLOUD_URL` we give you, port 443
   unless the address shows another one), DNS and time sync. Docker can't limit traffic to one
   address itself. No incoming connections are needed.

### 2. Set up Docker Desktop (in the new account)

Sign in to the new account, start Docker Desktop once and wait until it's running. Accept the
terms. You don't need a Docker account, so skip the sign-in. Do all the next steps in this
Windows account too: with WSL 2, Docker Desktop keeps its containers and data separately for
each Windows account.

**Usually only if Docker Desktop uses Hyper-V** (customer's IT, needs admin rights): if another
account installed Docker Desktop, add the new account to the `docker-users` group, which
exists once Docker Desktop is installed. Then sign out of the new account and in again.
With the WSL 2 engine, skip this unless Docker Desktop shows "Access Denied" at startup.
**Settings** > **General** shows the engine (WSL 2 is the default). Open PowerShell with
**Run as administrator** and replace `<user>` with the account name:

```powershell
net localgroup docker-users "<user>" /add
```

In Docker Desktop, open **Settings** > **General**, turn on **Start Docker Desktop when
you sign in to your computer**, and apply the change.

### 3. Check and load the software

No admin rights needed. Docker Desktop must be running.

1. Copy the whole folder we gave you into the new account's user folder, for example
   `C:\Users\<user>\prognora-edge-1.0.0`. Don't keep it in OneDrive, on a USB
   stick or on a network drive, and don't move or delete it later: the service reads files
   from it.

2. Open PowerShell in the folder that contains `INSTALL.md` and check that the
   software file was copied without damage:

   ```powershell
   (Get-FileHash prognora-edge-1.0.0.tar.gz).Hash -eq (-split (Get-Content prognora-edge-1.0.0.tar.gz.sha256))[0]
   ```

   It must print `True`. If it prints `False`, don't load the file: copy the folder again
   and repeat the check. If it's still `False`, contact us.

3. Load the software into Docker. This can take a few minutes:

   ```powershell
   docker load -i prognora-edge-1.0.0.tar.gz
   ```

   It must print two `Loaded image` lines: `prognora-task-edge:1.0.0` and `mariadb:11.4.14`.

### 4. Fill in the settings and start the service

No admin rights needed. All settings of the edge service are in one file, `.env`.

1. In the same folder, create `.env` from the template. Do this only the first time, because
   it replaces an existing `.env`:

   ```powershell
   Copy-Item .env.example .env
   notepad .env
   ```

2. Paste the model key right after `MODEL_KEY=`, on the same line, without quotes or
   spaces. The key unlocks our model. It isn't part of the software: we send it to you
   separately.
3. Set `STRUCTURE_ID` to the name we gave you for the structure this laptop measures.
4. Set `CLOUD_URL` to the cloud address we gave you. Paste the full address, including
   `https://`: without it, nothing is sent.
5. Save the file and start the service:

   ```powershell
   docker compose up -d
   ```

6. Wait a minute or two, then run `docker compose logs --tail 5 edge`, so you see a wrong key
   before the reboot. Step 5 shows what the log should look like.

**Keep `.env` secret.** Never email it, share it or commit it to git. `docker compose config`
and `docker inspect` also show the key, so don't send us their output.

If the key is missing, nothing starts and you see a line that ends with:

```text
required variable MODEL_KEY is missing a value: set it in .env, see INSTALL.md
```

A missing `STRUCTURE_ID` or `CLOUD_URL` gives the same error with that name. Until all three
are filled in, all other `docker compose` commands (`ps`, `logs`, `down`) show the error too.

If you see `no configuration file provided`, PowerShell is in the wrong folder or there is no
`.env` yet.

If you see `No such image`, the software isn't loaded: do step 3 first.

If the key is wrong or only partly pasted, `edge` keeps restarting and the log shows a line
that ends with:

```text
can't unlock the model: MODEL_KEY in .env is wrong or incomplete, or the model file is damaged
```

Compare the key in `.env` with the one we sent, correct it, and run `docker compose up -d`
again. If the key is right and the error stays, contact us.

If you change `.env` later, run `docker compose up -d` again. `docker compose restart` or a
reboot doesn't load the new values.

### 5. Check that it works

Restart the laptop and don't touch it for 5 minutes. Then open PowerShell in the folder
that contains `INSTALL.md` and run:

```powershell
docker compose ps
docker compose logs --tail 5 edge
```

`edge` and `db` must both show `Up`, and the log lines must be from the last few seconds
(the times are in UTC). They should look like `INFO seq=... hi=... -> RUL ... h`, not like
warnings or errors such as `HI not saved` or `send seq=... failed`.

A new line comes about every 2 seconds, and `seq` goes up by one. `RUL` is the remaining useful
life in hours, calculated by our cloud. `nan` is normal at first and while the structure
shows no wear yet, as long as new lines keep coming.

If the laptop can't reach our cloud yet, you see this instead:

```text
WARNING send seq=... failed (...), 12 message(s) waiting
```

Run the `logs` command again after a minute. If the number of waiting messages has gone up,
measuring and saving work. The saved results are sent in order once our cloud can be reached.
If the laptop should already be online, check `CLOUD_URL` in `.env` and the firewall.

If you had to type a Windows password or start Docker Desktop yourself, go back to step 1
or 2.

Run these `ps` and `logs` commands once a week, and after Windows or Docker Desktop updates.

### If you stop the service by hand

After `docker compose stop` or `docker compose down`, the service stays stopped, even
after a reboot. Start it again with:

```powershell
docker compose up -d
```

### What deletes unsent results

Unsent results are stored inside Docker. `docker compose down -v`, deleting Docker volumes,
uninstalling Docker Desktop, and **Clean up data** (or **Clean / Purge data**) or **Reset to
factory defaults** in Docker Desktop can all delete them. Don't do any of these without asking us
first.

## Update

For a new version, we send you a new folder. In this example the old one is
`prognora-edge-1.0.0` and the new one is `prognora-edge-1.1.0`: use the names of your folders.
Don't stop the service first. Waiting results are kept.

1. In the account of the service, copy the new folder next to the old one. Keep the old
   folder: you need it to go back.
2. Open PowerShell in the new folder. Check and load the software as in step 3 of the new
   `INSTALL.md`.
3. Copy your settings, show the last `seq`, and start the new version. Measuring stops for a
   moment. If the new version needs other settings, we tell you before.

   ```powershell
   Copy-Item ..\prognora-edge-1.0.0\.env .env
   docker compose logs --tail 1 edge
   docker compose up -d
   ```

4. Run the two commands from step 5. `ps` must show `prognora-task-edge:1.1.0`, and `seq` must
   continue from the number you saw, not start at 1. If our cloud can't be reached, the log shows
   the oldest waiting `seq`, which stays the same: then the number of waiting messages must keep
   going up. From now on, work in the new folder.

## Rollback

Go back to the old version if `edge` keeps restarting, or if there are no new `INFO seq=` lines
after 5 minutes although our cloud can be reached.

Open PowerShell in the old folder and run `docker compose up -d`. Waiting results are kept. If you
see `No such image`, load the old software again (step 3). Then check it as after an update: `ps`
must show the old version. From now on, work in the old folder, and tell us what went wrong.

## Get help

Contact the person who sent you the folder. Send the version (the number in the folder name)
and the output of `docker compose ps` and `docker compose logs --tail 200 edge`. Never send
`.env`: it contains the key.
