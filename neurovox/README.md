# NeuroVox app

Flutter app for the Parkinson's voice screening project. It records the
voice tests, sends them to the API servers in `parkinson-speech-ai/`, and
shows the results.

## Setup

```
cd neurovox
flutter pub get
```

`android/app/google-services.json` must be there, otherwise the Android
build fails. It is in the repo.

## Firebase

Used for login and register (Firebase project `neurovox-8f9bd`).

- **Authentication:** Email/Password is enabled.
- **Firestore:** collection `users`, one document per user id with
  `username`, `age` and `createdAt`. The email and password are only in
  Firebase Auth. Test results are not saved yet.
- **Rules:** copy of the live rules is in `firestore.rules`. Each user can
  only read and write their own document. If you change the file, paste it
  into Firebase Console → Firestore → Rules and publish.

Login code is in `lib/core/services/auth_service.dart`. The screens are in
`lib/screens/auth/`. Widget tests use a fake auth service, so
`flutter test` does not need Firebase.

Ask Matheesha to be added to the Firebase project if you need console
access.

## Connecting to the API servers

| Option | Default | Meaning |
|---|---|---|
| `API_BASE` | empty | Empty: use the laptop servers on ports 8001/8000/8002. Set it to use the Azure server. |
| `QUALITY_GATE` | `false` | `true` runs the Component 1 quality check before scoring |

Laptop servers (phone and laptop on the same Wi-Fi):

```
flutter run
```

Azure server (the VM must be started first, see
`parkinson-speech-ai/deploy/AZURE_DEPLOY.md`):

```
flutter run --dart-define=API_BASE=https://neurovox-sliit.eastasia.cloudapp.azure.com --dart-define=QUALITY_GATE=true
```

## Building the APK

```
flutter build apk --release --dart-define=API_BASE=https://neurovox-sliit.eastasia.cloudapp.azure.com --dart-define=QUALITY_GATE=true
```

Output: `build/app/outputs/flutter-apk/app-release.apk`. Only this file is
needed to install on a phone (allow "install unknown apps"). It is signed
with the debug key, so it is fine for testing but not for the Play Store.

## Checks

```
flutter analyze
flutter test
```

## Known issues

- `assets/icons/` is listed in `pubspec.yaml` but the folder is missing,
  so builds print a warning.
