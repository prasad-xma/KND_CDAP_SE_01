# Deploying the three API servers on an Azure VM

Result: one HTTPS address, for example
`https://neurovox-sliit.southeastasia.cloudapp.azure.com`, serving

| Path | Server |
|---|---|
| `/c1/...` | Component 1 quality gate |
| `/c2/...` | Component 2 phonation |
| `/c3/...` | Component 3 DDK |

The app points at it with `--dart-define=API_BASE=https://<that address>`.

Cost: a B2s VM (2 vCPU, 4 GB RAM) is about USD 30-35 a month from the
Azure for Students credit. **Stop the VM when nobody is testing** (step 9).

## 1. Create the VM

Azure portal → search **Virtual machines** → **Create** → **Azure virtual machine**.

**Basics** tab:

| Field | Value |
|---|---|
| Subscription | Azure for Students |
| Resource group | Create new: `neurovox-rg` |
| Virtual machine name | `neurovox-vm` |
| Region | Southeast Asia or Central India (closest to Sri Lanka). If the region is refused, pick one the page allows. |
| Availability options | No infrastructure redundancy required |
| Security type | Standard |
| Image | Ubuntu Server 24.04 LTS - x64 Gen2 |
| Size | **Standard_B2s** (2 vCPUs, 4 GiB) — "See all sizes" if it is not listed |
| Authentication type | Password (simplest) — username `azureuser`, a strong password you keep safe |
| Public inbound ports | Allow selected ports: **SSH (22), HTTP (80), HTTPS (443)** |

**Disks** tab: OS disk type **Standard SSD**, default size is fine.

Leave the other tabs as they are → **Review + create** → **Create**. Takes 1-2 minutes.

## 2. Give it a DNS name (needed for HTTPS)

VM page → **Overview** → next to "DNS name" click **Not configured**
(or **Settings → Configuration**) → DNS name label: `neurovox-sliit`
(any free name) → **Save**.

The full name is shown, e.g. `neurovox-sliit.southeastasia.cloudapp.azure.com`.
This is `<DOMAIN>` below. It stays the same when the VM is stopped and started.

## 3. Optional but recommended: auto-shutdown

VM page → **Operations → Auto-shutdown** → On, e.g. 23:00, time zone
(UTC+05:30) Sri Jayawardenepura, your email for a notice → **Save**.
The VM then never runs all night by mistake.

## 4. Connect to the VM

On the laptop (PowerShell):

```
ssh azureuser@<DOMAIN>
```

Type `yes` the first time, then the password.

## 5. Install Docker (once)

On the VM:

```
curl -fsSL https://get.docker.com | sudo sh
sudo usermod -aG docker $USER
exit
```

Connect again (step 4) so the group change applies, then check:

```
docker run --rm hello-world
```

## 6. Get the code

The repository is private, so git needs a GitHub token:
GitHub → Settings → Developer settings → Personal access tokens →
Fine-grained → only this repository, **Contents: Read-only**.

```
git clone https://github.com/prasad-xma/KND_CDAP_SE_01.git
cd KND_CDAP_SE_01/parkinson-speech-ai
```

Username: your GitHub username. Password: the token (not your GitHub password).

The trained models in `models/` come with the repository. Check:

```
ls models/component2_phonation_phone_only_preprocessed.joblib
```

## 7. Start the servers

```
DOMAIN=<DOMAIN> docker compose up -d --build
```

The first build takes 5-10 minutes. Then:

```
docker compose ps          # four containers, all "running"
docker compose logs caddy  # look for "certificate obtained successfully"
```

From the laptop browser:

- `https://<DOMAIN>/c1/health`
- `https://<DOMAIN>/c2/health`  → `"model_found": true`
- `https://<DOMAIN>/c3/health`

## 8. Point the app at it

```
cd neurovox
flutter run --dart-define=API_BASE=https://<DOMAIN> --dart-define=QUALITY_GATE=true
```

Or build an APK to install on any phone:

```
flutter build apk --release --dart-define=API_BASE=https://<DOMAIN> --dart-define=QUALITY_GATE=true
```

The phone no longer needs to be on the laptop's Wi-Fi.

## 9. Stop / start (to save credit)

- **Stop:** VM page → **Stop**. Status must say **Stopped (deallocated)**;
  only then is the VM not charged (the disk costs about USD 1-2 a month).
- **Start:** VM page → **Start**. Docker restarts the servers by itself after
  about a minute; the DNS name and the certificate stay the same.

## 10. Update after code changes

```
ssh azureuser@<DOMAIN>
cd KND_CDAP_SE_01/parkinson-speech-ai
git pull
DOMAIN=<DOMAIN> docker compose up -d --build
```

## Privacy note

Recordings are only held in temporary files while a request is scored; the
image contains no dataset audio (`.dockerignore`). Do not add a volume or
logging that keeps uploaded audio without the users' consent.

## If something fails

| Problem | Check |
|---|---|
| `https://<DOMAIN>` does not open | Ports 80/443 open? VM page → Networking → inbound rules |
| No certificate in `docker compose logs caddy` | DNS name set (step 2) and exactly the same as `DOMAIN` |
| A server keeps restarting | `docker compose logs phonation` (or `gate` / `ddk`) |
| Out of memory | `free -h`; the three servers need about 2 GB, B2s has 4 GB |
