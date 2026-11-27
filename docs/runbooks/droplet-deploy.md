# Deploying to the DigitalOcean test Droplet

How to deploy the hosted test copy to the test Droplet, and how to update
it later. Made-up people and numbers only (ADR-003). For the general setup
on any rented server, see [hosted-staging.md](hosted-staging.md).

No password, key or token belongs in this file, in the repository or in a
chat. They live only on the server, in `deploy/server/.env` and
`deploy/server/app.env`, which only root can read.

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
| Repository on GitHub | `solaeg-art/kenya-poultry` (renamed from `nakuru-poultry-platform`; the folder on the server keeps the old name) |
| Containers | `db`, `web`, `worker`, `caddy` (Compose project `nakuru-test`) |
| Firewall | ufw: SSH, 80 and 443 only |

`sslip.io` is a public name service: `139-59-189-18.sslip.io` always points
at `139.59.189.18`, so no DNS record is needed. Caddy gets and renews the
Let's Encrypt certificate by itself.

## Before you start (on your PC)

- **SSH access.** Log in as root with your SSH key (`~/.ssh/id_ed25519`). Check it:

  ```
  ssh root@139.59.189.18 "hostname"
  ```

  To add another person's key, append their public key to
  `/root/.ssh/authorized_keys` on the server, or add it in the DigitalOcean
  settings for the Droplet.
- **The version to deploy** is committed on `main` on your PC. Run the tests
  first (see [staging-setup.md](staging-setup.md)).

The repository is private, so the code is copied over SSH as a **git
bundle**. No GitHub token goes onto the server.

## Updating to a new version (the usual case)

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

## Checking it works

Check from the server, because curl on Windows may fail on HTTPS with
error 43 even when the site works:

```
ssh root@139.59.189.18 "cd /root/nakuru-poultry-platform/deploy/server && docker compose ps && curl -s -o /dev/null -w 'signin %{http_code}\n' https://139-59-189-18.sslip.io/signin/ && curl -s -o /dev/null -w 'test-phones %{http_code}\n' https://139-59-189-18.sslip.io/test-phones/"
```

All four containers should be `Up` (`db` also `healthy`), and both pages
should answer `200`. Then open `https://139-59-189-18.sslip.io/signin/` in a
browser and sign in as komy.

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
