# Deploying FormSaathi on Oracle Cloud Always Free

One always-on VM runs the backend, the companion site and Caddy (HTTPS) with Docker Compose.
The database stays on Supabase. Nothing here costs money; Oracle asks for a card only to verify identity.

End result:

| What | URL |
|---|---|
| Backend API | `https://<FS_API_DOMAIN>` (e.g. `https://formsaathi-api.duckdns.org/docs`) |
| Companion site | `https://<FS_SITE_DOMAIN>` |
| Extension | loaded unpacked, Options → Backend URL set to the backend URL above |

## 1. Oracle account (manual, one time)

1. Sign up at https://cloud.oracle.com/free (email, phone, card for verification).
2. Choose the **home region** carefully: it cannot be changed later. Busy regions (e.g. `us-ashburn-1`)
   often have no free ARM capacity; a less popular region usually works better.

## 2. Create the VM

Compute → Instances → Create instance:

- **Image:** Canonical Ubuntu 22.04 or 24.04.
- **Shape:** Change shape → Ampere → `VM.Standard.A1.Flex`, **2 OCPU / 12 GB** (free limit is 4 OCPU / 24 GB total).
- **Networking:** keep "Assign a public IPv4 address" ticked.
- **SSH keys:** "Generate a key pair" and download the private key (or upload your own public key).
- Boot volume: default size is fine.

If you get **"Out of host capacity"**, this is normal for the free ARM shape: retry later, or try another
availability domain in the same region.

Note the instance's **public IP**.

## 3. Open ports 80 and 443 (two firewalls)

**a. Oracle network (cloud level).** Instance → Subnet → Security list → Add ingress rules:

| Source CIDR | Protocol | Destination port |
|---|---|---|
| `0.0.0.0/0` | TCP | 80 |
| `0.0.0.0/0` | TCP | 443 |

Port 22 (SSH) is already open. Do **not** open 8000/8080: Caddy is the only way in.

**b. The VM's own firewall.** Oracle's Ubuntu images block everything except SSH with iptables
(not ufw). After SSH-ing in (step 5):

```bash
sudo iptables -I INPUT 6 -m state --state NEW -p tcp --dport 80 -j ACCEPT
sudo iptables -I INPUT 6 -m state --state NEW -p tcp --dport 443 -j ACCEPT
sudo netfilter-persistent save
```

Forgetting one of these two is the usual cause of "deployed but unreachable".

## 4. Free hostnames (DuckDNS)

HTTPS certificates need a hostname, not a bare IP.

1. Sign in at https://www.duckdns.org.
2. Create two subdomains, e.g. `formsaathi-api` and `formsaathi`.
3. Set both to the VM's public IP.

These become `FS_API_DOMAIN=formsaathi-api.duckdns.org` and `FS_SITE_DOMAIN=formsaathi.duckdns.org`.
(If you use names that are not under `duckdns.org`, add them to `host_permissions` in
`extension/manifest.json`.)

## 5. Install Docker on the VM

```bash
ssh -i <private-key-file> ubuntu@<public-ip>

curl -fsSL https://get.docker.com | sudo sh
sudo usermod -aG docker ubuntu
exit   # log out and back in so the group change applies
```

Check: `docker compose version` should print v2.24 or newer (needed for `!reset` in the override file).

## 6. Get the code and secrets on the VM

```bash
git clone https://github.com/Seeratzahra500/formsaathi.git
cd formsaathi
cp .env.example .env
nano .env
```

Fill in `.env` **on the VM only** (never commit it):

```
DATABASE_URL=<Supabase session-pooler connection string>
GEMINI_API_KEY=<key>
FS_API_DOMAIN=formsaathi-api.duckdns.org
FS_SITE_DOMAIN=formsaathi.duckdns.org
CORS_ORIGINS=https://formsaathi.duckdns.org,http://localhost:8080
```

## 7. Start everything

```bash
docker compose -f docker-compose.yml -f docker-compose.oracle.yml up -d --build
```

The first build takes several minutes (it downloads CPU PyTorch and the embedding model).
Caddy fetches HTTPS certificates on first start; give it a minute.

Check:

```bash
docker compose -f docker-compose.yml -f docker-compose.oracle.yml ps
docker compose -f docker-compose.yml -f docker-compose.oracle.yml logs -f caddy backend
curl https://formsaathi-api.duckdns.org/docs
```

All containers use `restart: unless-stopped`, so they come back after a VM reboot.

## 8. Point the clients at it

- **Extension:** reload it in `chrome://extensions` (the manifest gained the DuckDNS host permission),
  then Options → Backend URL → `https://formsaathi-api.duckdns.org` → Save.
- **Companion site:** open `https://formsaathi.duckdns.org` and set the Backend URL field to the same value.

## Updating after new commits

```bash
cd ~/formsaathi
git pull
docker compose -f docker-compose.yml -f docker-compose.oracle.yml up -d --build
```

## Troubleshooting

| Symptom | Likely cause |
|---|---|
| Browser times out on the domain | Port 80/443 closed in the security list or VM iptables (step 3), or DuckDNS points at the wrong IP |
| Caddy logs show certificate errors | Same as above: Let's Encrypt must reach port 80/443 on that hostname |
| Backend container restarting | Bad `DATABASE_URL`/`GEMINI_API_KEY` in `.env`; check `logs backend` |
| Companion page loads, explain calls fail | `CORS_ORIGINS` missing `https://<FS_SITE_DOMAIN>`, or wrong Backend URL in the page |
| Extension shows no explanations | Extension not reloaded after the manifest change, or Options URL still `localhost` |

Oracle may reclaim Always Free instances that stay almost completely idle for a week. Normal use
during the evaluation period avoids that; check the instance is still running before the demo.
