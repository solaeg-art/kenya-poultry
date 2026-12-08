# Deploying to the DigitalOcean test Droplet

How to deploy the hosted test copy to the test Droplet, and how to update
it later. Made-up people and numbers only (ADR-003). For the general setup
on any rented server, see [hosted-staging.md](hosted-staging.md).

No password, key or token belongs in this file, in the repository or in a
chat. They live only on the server, in `deploy/server/.env`,
`deploy/server/app.env` and (the private half of the read-only GitHub
deploy key) `/root/.ssh/github_deploy`, which only root can read.

## The server

| What | Value |
| --- | --- |
| Provider | DigitalOcean Droplet, London (`ubuntu-s-1vcpu-1gb-lon1`) |
| IP address | `139.59.189.18` |
| System | Ubuntu 24.04, 1 GB of memory and 2 GB of swap |
| Web address | `https://139-59-189-18.sslip.io` |
| Sign-in | `https://139-59-189-18.sslip.io/signin/` |
| Test phones | `https://139-59-189-18.sslip.io/test-phones/` |
| komy's test number | `+254799200000` (made up) |
| Code on the server | `/root/nakuru-poultry-platform` |
| Containers | `db`, `web`, `worker`, `caddy` (Compose project `nakuru-test`) |
| Firewall | ufw: SSH, 80 and 443 only; logging off |
| Logs | journal, at most 5 days (see the log limits sections) |

`sslip.io` is a public name service: `139-59-189-18.sslip.io` always points
at `139.59.189.18`, so no DNS record is needed. Caddy gets and renews the
Let's Encrypt certificate by itself.

## Updating from the browser (no PowerShell or SSH needed)

This is the easiest way. Everything happens in a web browser: the
DigitalOcean console runs commands on the server, and the server downloads
the newest `main` straight from GitHub with a **read-only deploy key**. The
key can read this repository and nothing else, and it cannot push.

The server deploys whatever is on `main` **on GitHub**, so merge the work
there first. The GitHub checks run the full test suite on every pull
request.

### Open the console

1. Log in at `https://cloud.digitalocean.com` and open the Droplet
   (`ubuntu-s-1vcpu-1gb-lon1`).
2. Click **Access**, then **Launch Droplet Console**. A terminal opens in the
   browser, already logged in as root. Paste each command below into it and
   press Enter.

### One-time setup: the deploy key

Already done for this Droplet (December 2026). Repeat it only for a new
Droplet, or if the key is removed from GitHub.

1. **Make the key on the server** and print its public half:

   ```
   ssh-keygen -t ed25519 -N "" -f /root/.ssh/github_deploy -C droplet-deploy && cat /root/.ssh/github_deploy.pub
   ```

   Copy the one line it prints, starting with `ssh-ed25519`. The public half
   is safe to show. The private half stays in `/root/.ssh/github_deploy` and
   never leaves the server.
2. **Add it to GitHub.** In the `solaeg-art/kenya-poultry` repository, go to
   **Settings**, then **Deploy keys**, then **Add deploy key**. Title:
   `Droplet`. Key: the line you copied. Leave **Allow write access
   unticked**. Click **Add key**.

### Update

Paste this into the console:

```
cd /root/nakuru-poultry-platform && GIT_SSH_COMMAND="ssh -i /root/.ssh/github_deploy -o StrictHostKeyChecking=accept-new" git pull --ff-only git@github.com:solaeg-art/kenya-poultry.git main && SKIP_PULL=1 bash deploy/server/update.sh
```

It downloads the newest `main`, rebuilds the app, updates the database and
restarts the services. It takes a few minutes and ends with `Updated.` The
test data is kept.

If it stops before `Updated.`:
- **`Permission denied (publickey)`**: the deploy key is not on GitHub, or it
  was removed. Do the one-time setup again.
- **`Not possible to fast-forward`** or **`refusing to merge`**: the copy on
  the server has commits that are not on GitHub's `main`. Stop and find out
  why before you force anything.
- Anything else: nothing has changed if it stopped during the download.
  If it stopped during the rebuild, the old version keeps running. See
  "If something looks wrong" below.

### Check it from the console

```
cd /root/nakuru-poultry-platform && git log -1 --oneline && cd deploy/server && docker compose ps && for p in signin/ test-phones/ learn/sw/ learn/en/; do curl -s -o /dev/null -w "$p %{http_code}\n" https://139-59-189-18.sslip.io/$p; done
```

The first line shows the version now running. It should match the newest
commit on `main` on GitHub. All four containers should be `Up` (`db` also
`healthy`), and every page should answer `200`. Then open
`https://139-59-189-18.sslip.io/` in a browser and sign in as komy.

### Apply and check the log limits (already set-up copy)

The logs on the server are limited to 5 days (about the 7-day promise to
readers; see "Log limits on a server copy" in
[hosted-staging.md](hosted-staging.md)). A copy that is already set up gets
this once, without running `setup.sh`. In the console, paste:

```
cd /root/nakuru-poultry-platform && GIT_SSH_COMMAND="ssh -i /root/.ssh/github_deploy -o StrictHostKeyChecking=accept-new" git pull --ff-only git@github.com:solaeg-art/kenya-poultry.git main && bash deploy/server/host/apply-host.sh
```

It installs the limits, restarts the four containers once, and removes
the old logs and stopped containers over the limit. It does not touch the
database, the volumes, backups or other logs. Running it again changes
nothing. Then check:

```
cd /root/nakuru-poultry-platform && bash deploy/server/host/check-logs.sh
```

Good: `journald` for all four containers; oldest entry 6 days or less in the
journal and the text logs; the daily run last ran within a day; `Firewall
logging: off`; the last 10 job runs listed (the first line appears after
04:00 the next morning). If it is not good, run the apply line again, then
the check. If it is still not good, describe in words which line is wrong;
do not paste the output into a chat. To undo it:

```
cd /root/nakuru-poultry-platform && bash deploy/server/host/reverse-host.sh
```

Every later update (the "Update" line above) repeats these settings by
itself.

## Updating from your PC (PowerShell and SSH)

The other way: copy the code from your PC over SSH as a **git bundle**. Use
it when the version you want is on your PC but not yet on GitHub.

### Before you start (on your PC)

- **SSH access.** Log in as root with your SSH key (`~/.ssh/id_ed25519`). Check it:

  ```
  ssh root@139.59.189.18 "hostname"
  ```

  To add another person's key, append their public key to
  `/root/.ssh/authorized_keys` on the server, or add it in the DigitalOcean
  settings for the Droplet.
- **The version to deploy** is committed on `main` on your PC. Run the tests
  first (see [staging-setup.md](staging-setup.md)).

This way puts no key for GitHub on the server.

### Update

Run these on your PC, from the repository folder, in PowerShell.

1. **Make a bundle of `main` and copy it to the server:**

   ```
   git bundle create $env:TEMP\nakuru.bundle main
   scp $env:TEMP\nakuru.bundle root@139.59.189.18:/root/nakuru.bundle
   ```

2. **Update the code, rebuild and restart.** `update.sh` fetches from the
   bundle, rebuilds the app, migrates the database and restarts the
   services. It takes a few minutes on this small server.

   ```
   ssh root@139.59.189.18 "cd /root/nakuru-poultry-platform && git pull --ff-only /root/nakuru.bundle main && SKIP_PULL=1 bash deploy/server/update.sh && rm /root/nakuru.bundle"
   ```

   If `git pull --ff-only` refuses, the server has commits that are not on
   your `main`. Stop and find out why before you force anything.

3. **Check it** (see "Checking it works" below).

### Checking it works

Check from the server, because curl on Windows may fail on HTTPS with
error 43 even when the site works (or use the console check above):

```
ssh root@139.59.189.18 "cd /root/nakuru-poultry-platform/deploy/server && docker compose ps && curl -s -o /dev/null -w 'signin %{http_code}\n' https://139-59-189-18.sslip.io/signin/ && curl -s -o /dev/null -w 'test-phones %{http_code}\n' https://139-59-189-18.sslip.io/test-phones/"
```

All four containers should be `Up` (`db` also `healthy`), and both pages
should answer `200`. Then open `https://139-59-189-18.sslip.io/signin/` in a
browser and sign in as komy.

### Apply and check the log limits from your PC (already set-up copy)

Same steps as the browser route, through SSH. After the code is updated (the
bundle steps above), run:

```
ssh root@139.59.189.18 "cd /root/nakuru-poultry-platform && bash deploy/server/host/apply-host.sh"
ssh root@139.59.189.18 "cd /root/nakuru-poultry-platform && bash deploy/server/host/check-logs.sh"
```

A good result and what to do if it is not good are the same as in the
browser route above. Do not paste the check's output into a chat. The undo
step is:

```
ssh root@139.59.189.18 "cd /root/nakuru-poultry-platform && bash deploy/server/host/reverse-host.sh"
```

## Secrets you may need

Read them on the server, and never paste them into a chat or a file in the
repository.

- **Test-phones password:**

  ```
  ssh root@139.59.189.18 "grep TEST_PHONES /root/nakuru-poultry-platform/deploy/server/app.env"
  ```

- **komy's authenticator** is shown once, at first setup. If it is lost,
  follow [back-office-recovery.md](back-office-recovery.md). On a test copy
  it is also fine to remove everything and set it up again (below).

## If something looks wrong

In the Droplet console, start from the `cd` line. From your PC, `ssh` in
first:

```
ssh root@139.59.189.18
cd /root/nakuru-poultry-platform/deploy/server
docker compose ps
docker compose logs --tail 50 web      # or worker, db, caddy
docker compose restart web worker
```

- **No HTTPS certificate:** `docker compose logs caddy`. Ports 80 and 443 must
  be open in ufw and in any DigitalOcean cloud firewall for the Droplet.
- **Out of memory during a build:** check that swap is on (`swapon --show`).
  If it still fails, resize the Droplet to 2 GB.
- **Disk full:** `docker system prune -f` removes old images. It does not
  touch the database volume.

## First-time setup on a fresh Droplet

Only needed for a new Droplet, or after removing everything. Setup refuses
to run when `deploy/server/.env` already exists.

1. In DigitalOcean, create an Ubuntu 24.04 Droplet (1 GB or more) and add
   your SSH key to it. If you use a new IP address, swap it in for
   `139.59.189.18` and `139-59-189-18` everywhere below and in this file.
2. Copy the code across:

   ```
   git bundle create $env:TEMP\nakuru.bundle main
   scp $env:TEMP\nakuru.bundle root@139.59.189.18:/root/nakuru.bundle
   ssh root@139.59.189.18 "git clone -b main /root/nakuru.bundle /root/nakuru-poultry-platform && rm /root/nakuru.bundle"
   ```

3. Run setup. The test-phones password is generated on the server, so it
   never appears on your screen or in a chat. The output goes to a log that
   only root can read:

   ```
   ssh root@139.59.189.18 'cd /root/nakuru-poultry-platform && umask 077 && TP=$(openssl rand -hex 12) && DOMAIN=139-59-189-18.sslip.io KOMY_PHONE=+254799200000 TEST_PHONES_PASSWORD=$TP bash deploy/server/setup.sh > /root/setup.log 2>&1; echo exit=$?'
   ```

   `exit=0` means it worked. To run it interactively instead, `ssh` in and
   run `bash deploy/server/setup.sh`, which asks the three questions itself.
4. Get komy's authenticator link, add it to the authenticator app on komy's
   phone straight away, then delete the log, because it contains that link:

   ```
   ssh root@139.59.189.18 "grep otpauth /root/setup.log"
   ssh root@139.59.189.18 "rm /root/setup.log"
   ```

5. Check it as described above, and tell the planning team lead the address
   of the hosted copy.

## Using your own domain instead of sslip.io

1. At your domain seller, add an A record (for example `test`) pointing to
   `139.59.189.18`, and wait until it resolves.
2. On the server, in `/root/nakuru-poultry-platform/deploy/server`:
   - in `.env`, set `SITE_ADDRESS=test.yourdomain`;
   - in `app.env`, set `NAKURU_ALLOWED_HOSTS=test.yourdomain` (or several
     addresses, separated by commas).
3. Restart: `docker compose up -d --force-recreate web worker caddy`. Caddy gets
   the new certificate by itself.

## Removing the test copy, data included

```
ssh root@139.59.189.18 "cd /root/nakuru-poultry-platform/deploy/server && docker compose down -v"
```

Then delete the Droplet in DigitalOcean.
