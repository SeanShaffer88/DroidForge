# DroidForge

A small, fast, CLI-first Android build and test runner. It is a purpose-built slice of the Android Studio workflow: build, install, run, and test one Android project from the command line, with no IDE. DroidForge drives the project's own Gradle wrapper and `adb`. It does not replace the toolchain.

## Install

```sh
pip install .
```

This puts a `droidforge` command on your PATH. You can also run it as `python -m droidforge`.

## Setup

You need the same things Gradle itself needs:

- A JDK on your PATH (JDK 17 is a safe pick for current Android Gradle Plugin versions).
- The Android SDK platform-tools, so `adb` is on your PATH.
- An Android project with a Gradle wrapper (`gradlew` / `gradlew.bat`) checked in.

Run `droidforge info` inside a project to check what DroidForge can see.

## Commands

Run every command inside the project root, or pass `--project PATH`. Add `--quiet` to any command for less status output.

### build

Assemble the APK with Gradle and print its path.

```sh
droidforge build
droidforge build --release
```

Runs `gradlew assembleDebug` (or `assembleRelease`). Output streams live. On failure DroidForge exits with the Gradle exit code.

### install

Build if needed, then install the APK on a device with `adb install -r`.

```sh
droidforge install
droidforge install --release --device emulator-5554
droidforge install --no-build
```

`--no-build` installs the APK from a previous build. With no device connected, install stops with a plain error. With more than one device, pick one with `--device`.

### run

Install, then launch the app.

```sh
droidforge run
```

The launch uses `adb shell monkey -p PACKAGE -c android.intent.category.LAUNCHER 1`. Monkey is used because it starts the launcher activity without DroidForge having to parse the manifest for the activity name. It is reliable across projects.

### test

Run unit tests or connected (on-device) tests.

```sh
droidforge test            # gradlew testDebugUnitTest
droidforge test --unit     # same
droidforge test --connected  # gradlew connectedDebugAndroidTest
```

Connected tests need a ready device and stop with a plain error when none is connected.

### devices

List connected devices as a table: serial, state, and model when readable.

```sh
droidforge devices
```

### logs

Show logcat lines for the app process only. The app pid is resolved with `adb shell pidof`.

```sh
droidforge logs
droidforge logs --lines 500
droidforge logs --clear          # clear the log buffer first
droidforge logs --package com.example.other
```

### info

Print project and tool facts as JSON: project path, package id, module, versionName, versionCode, Gradle wrapper presence, adb presence and version, and the connected device count.

```sh
droidforge info
```

## Config: droidforge.json

An optional `droidforge.json` in the project root sets the package id and module:

```json
{
  "package": "com.example.myapp",
  "module": "app"
}
```

- `package`: the app package id. When omitted, DroidForge parses `applicationId` from the module's `build.gradle` or `build.gradle.kts`. The config value wins.
- `module`: the Android application module folder. Default `app`.

## Known limits

- Orchestration only. DroidForge wraps Gradle and adb; it does not compile anything itself.
- Release signing stays in Gradle config. A release build produces whatever your Gradle setup signs, or an unsigned APK when no signing config exists.
- The app launch is monkey-based (see `run` above). There is no deep-link or activity picker.
- One project, one app module at a time. Library modules and multi-app repos are out of scope.
- Logcat output is a snapshot (`logcat -d`), not a live stream.

## Design rules

- Small: one job, a handful of subcommands, standard library only.
- Fast: no daemon, no indexing, straight to Gradle and adb.
- Scriptable: plain errors on stderr, non-zero exit codes, JSON where a machine reads the output.
