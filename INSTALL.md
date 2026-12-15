# Installing the edge service

For the customer's IT person, on Windows 11. Commands are for PowerShell.

Before the laptop goes offline, the customer's IT must install Docker Desktop on it. It
isn't in our folder.

Copy the whole folder we gave you (`prognora-edge-1.0.0`) to the laptop. It contains all our
software, including the database. Starting the service never builds or downloads anything, so
from then on the laptop needs no internet, except to reach our cloud address.

## Set up the laptop

Docker Desktop only starts after someone signs in to Windows. Until then, nothing is
measured. Once Docker is running, the edge service (`edge`) and its database (`db`)
come back on their own. So the laptop must sign in by itself after a reboot.

### 1. Set up Windows (customer's IT, needs admin rights)

1. Create a Windows account used only for this service. Don't make it an
   administrator.
2. Make Windows sign in to this account automatically at startup, with the method your
   IT policy allows (for example Microsoft's Autologon tool).

   **Security trade-off:** anyone who can switch on the laptop gets into this account
   without a password. Keep the laptop in a locked room, and give the account no access
   to email, shared folders or other company systems. If you add it to the `docker-users`
   group (step 2), that is close to giving it admin rights on this laptop.
3. Stop the laptop from sleeping on mains power:

   ```powershell
   powercfg /change standby-timeout-ac 0
   powercfg /change hibernate-timeout-ac 0
   ```

   If the lid will be closed, also set "When I close the lid" to "Do nothing" (plugged
   in) in the Windows power options.
4. In your firewall, allow outgoing traffic from this laptop to our cloud address only (the
   `CLOUD_URL` we give you). Docker can't limit traffic to one address itself.

### 2. Set up Docker Desktop (in the new account)

Docker Desktop must already be installed (see the top of this page). Sign in to the new
account and install and start the service from there: Docker Desktop keeps its containers
and data separately for each Windows account.

**Usually only if Docker Desktop uses Hyper-V** (customer's IT, needs admin rights): if another
account installed Docker Desktop, add the new account to the `docker-users` group, which
exists once Docker Desktop is installed. Then sign out of the new account and in again.
With the WSL 2 engine this isn't normally needed, so skip it. But if Docker Desktop shows
"Access Denied" at startup, do this step anyway, also with WSL 2. Replace `<user>` with
the account name:

```powershell
net localgroup docker-users <user> /add
```

In Docker Desktop, open **Settings** > **General**, turn on **Start Docker Desktop when
you sign in to your computer**, and apply the change.

### 3. Check and load the software

No admin rights needed. Docker Desktop must be running.

1. Open PowerShell in the folder that contains `docker-compose.yml` and check that the
   software file was copied without damage:

   ```powershell
   (Get-FileHash prognora-edge-1.0.0.tar.gz).Hash -eq (-split (Get-Content prognora-edge-1.0.0.tar.gz.sha256))[0]
   ```

   It must print `True`. If it prints `False`, don't load the file: copy the folder again
   and repeat the check. If it's still `False`, contact us.
2. Load the software into Docker. This can take a few minutes:

   ```powershell
   docker load -i prognora-edge-1.0.0.tar.gz
   ```

   It must print two `Loaded image` lines: `prognora-task-edge:1.0.0` and `mariadb:11.4.14`.

### 4. Fill in the settings and start the service

No admin rights needed. All settings of the edge service are in one file, `.env`.

1. In the same folder, create `.env` from the template:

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

**Keep `.env` secret.** Never email it, share it or commit it to git. `docker compose config`
and `docker inspect` also show the key, so don't send us their output.

If the key is missing, nothing starts and you see:

```text
required variable MODEL_KEY is missing a value: set it in .env, see INSTALL.md
```

A missing `STRUCTURE_ID` or `CLOUD_URL` gives the same error with that name. Until all three
are filled in, all other `docker compose` commands (`ps`, `logs`, `down`) show the error too.

If you see `No such image`, the software isn't loaded: do step 3 first.

If the key is wrong or only partly pasted, `edge` keeps restarting and
`docker compose logs --tail 5 edge` shows:

```text
can't unlock the model: MODEL_KEY in .env is wrong or incomplete, or the model file is damaged
```

Compare the key in `.env` with the one we sent, correct it, and run `docker compose up -d`
again. If the key is right and the error stays, contact us.

If you change `.env` later, run `docker compose up -d` again. `docker compose restart` or a
reboot doesn't load the new values.

### 5. Check that it works

Restart the laptop and don't touch it for 5 minutes. Then open PowerShell in the folder
that contains `docker-compose.yml` and run:

```powershell
docker compose ps
docker compose logs --tail 5 edge
```

`edge` and `db` must both show `Up`, and the log lines must be from the last few seconds
(the times are in UTC). They should look like `INFO seq=... hi=... -> RUL ... h`, not like
warnings or errors such as `HI not saved` or `send seq=... failed` (`RUL nan` in the first
replies is normal).

If the laptop can't reach our cloud yet, you see this instead:

```text
WARNING send seq=... failed (...), 12 message(s) waiting
```

Run the `logs` command again after a minute. If the number of waiting messages has gone up,
measuring and saving work. The saved results are sent in order once our cloud can be reached.
If the laptop should already be online, check `CLOUD_URL` in `.env` and the firewall.

Docker Desktop also lists a container called `fix-logs-owner` as exited. That's normal:
it only prepares the log folder before `edge` starts, then stops with `Exited (0)`.

If you had to type a Windows password or start Docker Desktop yourself, go back to step 1
or 2.

### If you stop the service by hand

After `docker compose stop` or `docker compose down`, the service stays stopped, even
after a reboot. Start it again with:

```powershell
docker compose up -d
```
