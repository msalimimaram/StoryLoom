# StoryLoom Flutter client

The Flutter application targets Android, iOS, Windows, macOS, and Linux where supported by the Flutter toolchain.

## Run locally

Install Flutter 3.24+ and start the StoryLoom API with Docker Compose. Platform-specific runner folders are not committed yet. Generate the local runners once from this directory:

```bash
flutter create . --platforms=android,ios,windows,macos,linux
```

Android emulator:

```bash
flutter pub get
flutter run --dart-define=STORYLOOM_API_URL=http://10.0.2.2:8000/api
```

Desktop (when the API is reachable on the same machine):

```bash
flutter run --dart-define=STORYLOOM_API_URL=http://localhost:8000/api
```

For a physical device, use the API host's LAN address and ensure the device can reach it. Do not expose an unauthenticated development API to the public internet.

## Implemented client workflows

- Account registration and sign-in using the StoryLoom JWT API.
- Secure storage of access and refresh tokens with refresh-and-retry behavior.
- Book library, book creation, chapter listing, and chapter creation.
- Persian/English direction switching.
- Paragraph, heading, quote, and formula text editing while preserving unknown rich-content blocks.
- Encrypted local draft recovery, 60-second dirty-only server autosave, manual save, revision checks, and conflict protection.

The Flutter editor currently provides a focused text-writing experience. Rich media editing, collaboration discussions, AI workflows, public publishing, and export controls are not yet integrated into this client; the web client currently has the broader feature set.
