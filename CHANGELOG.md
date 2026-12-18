# Changelog

## [Unreleased]

## [1.0.0] - 2026-12-18

### Added
- `build` command: runs `gradlew assembleDebug` or `assembleRelease`, streams output, prints the APK path on success, and exits with the Gradle exit code on failure.
- `install` command: builds if needed (skippable with `--no-build`), then installs with `adb install -r` on a chosen or the only ready device.
- `run` command: installs, then launches the app with `adb shell monkey`.
- `test` command: `testDebugUnitTest` for unit tests, `connectedDebugAndroidTest` for on-device tests, with a plain error when no device is connected.
- `devices` command: clean table of serial, state, and model from `adb devices`.
- `logs` command: logcat filtered to the app pid (resolved with `adb shell pidof`), with `--clear`, `--lines`, and `--package`.
- `info` command: project path, package id, module, versionName, versionCode, Gradle wrapper and adb presence, adb version, and device count as JSON.
- Optional `droidforge.json` config for package id and module; package id falls back to parsing `applicationId` from `build.gradle` or `build.gradle.kts`.
- Windows support: uses `gradlew.bat` and `adb.exe` names on Windows.
- `DROIDFORGE_GRADLE` and `DROIDFORGE_ADB` environment overrides for the tool paths.
- Global `--quiet` flag; plain error messages on stderr with non-zero exit codes.

### Changed
-

### Deprecated
-

### Removed
-

### Fixed
-

### Security
-
