# Running the API servers on Azure

The three servers run on one Azure VM behind Caddy, which gives HTTPS.

Live address: `https://neurovox-sliit.eastasia.cloudapp.azure.com`

| Path | Server |
|---|---|
| `/c1/...` | Component 1 quality gate |
| `/c2/...` | Component 2 phonation |
| `/c3/...` | Component 3 DDK |

The VM is not on all the time. If the address does not open, the VM is
probably stopped (see "Start and stop" below).

## Current setup

| Item | Value |
|---|---|
| Subscription | Azure for Students (USD 100 credit, no card) |
| Resource group | `neurovox-rg2` |
| VM | `neurovox-vm`, Standard_B2als_v2 (2 vCPU, 4 GB RAM) |
| Region | East Asia |
| OS | Ubuntu 24.04, Standard SSD |
| Open ports | 22, 80, 443 |
| DNS name | `neurovox-sliit.eastasia.cloudapp.azure.com` |
| Auto-shutdown | every day 23:00 Sri Lanka time (17:30 UTC) |

The student subscription only allows these regions: `japaneast`,
`koreacentral`, `indiasouthcentral`, `eastasia`, `indonesiacentral`.
We used East Asia because auto-shutdown could not be saved in
India South Central.

## Start and stop

Portal: https://portal.azure.com → search `neurovox-vm`.

- **Start** before testing. After 1-2 minutes open
  `https://neurovox-sliit.eastasia.cloudapp.azure.com/c2/health`.
  If it answers, the app can be used. The containers start by themselves,
  so no SSH is needed.
- **Stop** after testing. The status must say **Stopped (deallocated)**.
- Auto-shutdown stops the VM at 23:00 but it does **not** start it again
  in the morning.

Teammates can start the VM themselves if they are given the
**Virtual Machine Contributor** role (VM page → Access control (IAM)).

## Cost

Azure charges for the time the VM is running, not for how many tests we do.

| Item | Cost |
|---|---|
| VM running | about USD 0.025 per hour |
| Disk | about USD 2 per month (also when stopped) |
| Public IP | about USD 3.6 per month (also when stopped) |
| Data out | first 100 GB per month free |

On all the time this is about USD 24 a month, so the credit lasts about
4 months. Stopping it when not used makes it last much longer. The credit
expires one year after sign-up. Check Cost Management → Cost analysis to
see real numbers.

## Setting it up again from scratch

### 1. Create the VM (Azure Cloud Shell, Bash)

Open Cloud Shell from the portal top bar.

```
az group create -n neurovox-rg2 -l eastasia

az vm create -g neurovox-rg2 -n neurovox-vm \
  --image Ubuntu2404 --size Standard_B2als_v2 \
  --admin-username azureuser --authentication-type password \
  --storage-sku StandardSSD_LRS \
  --public-ip-address-dns-name neurovox-sliit --nsg-rule SSH

az vm open-port -g neurovox-rg2 -n neurovox-vm --port 80,443 --priority 1010

az vm auto-shutdown -g neurovox-rg2 -n neurovox-vm --time 1730 --email <your email>
```

`az vm create` asks for a password. Keep it somewhere safe, it is not
stored in this repo. If the DNS name is taken, use another one and change
`<DOMAIN>` below to match.

### 2. Install Docker

```
ssh azureuser@neurovox-sliit.eastasia.cloudapp.azure.com
curl -fsSL https://get.docker.com | sudo sh
sudo usermod -aG docker $USER
exit
```

SSH in again so the group change works, then check with
`docker run --rm hello-world`.

### 3. Get the code and start

The repo is public, so no token is needed.

```
git clone https://github.com/prasad-xma/KND_CDAP_SE_01.git
cd KND_CDAP_SE_01/parkinson-speech-ai
DOMAIN=neurovox-sliit.eastasia.cloudapp.azure.com docker compose up -d --build
```

The first build takes about 5-10 minutes. Then:

```
docker compose ps           # gate, phonation, ddk and caddy should be Up
docker compose logs caddy   # should say the certificate was obtained
```

Check from a browser:

- `https://<DOMAIN>/c1/health`
- `https://<DOMAIN>/c2/health` (should show `"model_found": true`)
- `https://<DOMAIN>/c3/health`

## Updating after code changes

```
ssh azureuser@neurovox-sliit.eastasia.cloudapp.azure.com
cd KND_CDAP_SE_01/parkinson-speech-ai
git pull
DOMAIN=neurovox-sliit.eastasia.cloudapp.azure.com docker compose up -d --build
```

## Pointing the app at the server

See `neurovox/README.md`. In short, build with
`--dart-define=API_BASE=https://neurovox-sliit.eastasia.cloudapp.azure.com`.

## Privacy

Uploaded recordings are only kept in temp files while a request is
processed. The Docker image has no dataset audio (see `.dockerignore`).
Do not add volumes or logging that save uploaded audio without consent.

The API has no login check yet, so anyone with the address can call it.

## Problems we hit

| Problem | Fix |
|---|---|
| Deployment fails with `RequestDisallowedByAzure` | Region not allowed for student accounts. Use one from the list above. |
| Chosen size not available | Try another allowed region, or another B-series size |
| Auto-shutdown Save button disabled / `InvalidScheduleLocation` | Happened in India South Central. Moving to East Asia fixed it. |
| Address does not open | VM stopped, or ports 80/443 not open (VM → Networking) |
| No certificate in caddy logs | `DOMAIN` must match the DNS name exactly |
| A server keeps restarting | `docker compose logs phonation` (or `gate` / `ddk`) |
| Out of memory | `free -h`. The servers use about 1 GB of the 4 GB. |
