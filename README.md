# KND_CDAP_SE_01

Final year research project: **language-independent voice screening for
Parkinson's disease** — a smartphone-based triage tool for Sri Lankan primary
care.

All project code lives in **[parkinson-speech-ai/](parkinson-speech-ai/)**.
The mobile app is in **[neurovox/](neurovox/)**.

- New to the project? Start with
  [parkinson-speech-ai/SETUP.md](parkinson-speech-ai/SETUP.md).
- Want the project overview and current results? See
  [parkinson-speech-ai/README.md](parkinson-speech-ai/README.md).

## Deployment

| Part | Where | Notes |
|---|---|---|
| API servers (3 components) | Azure VM, `https://neurovox-sliit.eastasia.cloudapp.azure.com` | Docker + Caddy. Not on all the time. See [AZURE_DEPLOY.md](parkinson-speech-ai/deploy/AZURE_DEPLOY.md) |
| Login / register | Firebase Auth + Firestore (project `neurovox-8f9bd`) | See [neurovox/README.md](neurovox/README.md) |
| App | Android APK, built with `flutter build apk` | See [neurovox/README.md](neurovox/README.md) |
