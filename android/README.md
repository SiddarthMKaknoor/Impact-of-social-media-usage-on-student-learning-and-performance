# EduConnect Android Companion

This companion app reads only aggregate daily application foreground durations through Android `UsageStatsManager`.

It does **not** collect messages, passwords, browsing content, accessibility events or notification content.

## Setup

1. Open the `android/` directory in Android Studio.
2. Set the EduConnect HTTPS server URL and API token in the app's `educonnect` shared preferences.
3. Install on an Android 8.0+ device.
4. Grant **Usage Access** when prompted.
5. Grant Android usage consent inside EduConnect and confirm consent in the app UI.

The app schedules a battery-friendly six-hour `WorkManager` sync with network connectivity required and battery-low excluded.

## Build

```powershell
cd android
.\gradlew assembleDebug
```

The APK is produced at `app/build/outputs/apk/debug/app-debug.apk`.

## Validation

Automatic tracking must be validated on a real Android device with Usage Access granted and network access available. Revoking usage consent or removing the saved API token must stop future synchronization.
