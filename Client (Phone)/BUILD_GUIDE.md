# Build HaptiCS for Android

The native Java app uses JDK 17, Gradle 8.9 (wrapper included), Android Gradle Plugin 8.7.3, Android SDK Platform 35 and Build Tools 35.0.0. Minimum Android version is 8.0 (API 26). Gradle downloads Java-WebSocket and SLF4J from Maven Central. The first build needs internet access and several GB of free space.

## Android Studio

1. Install [Android Studio](https://developer.android.com/studio) and open the **Client (Phone)** folder containing settings.gradle.
2. In SDK Manager install Android SDK Platform 35 and Build Tools 35.0.0. Use Show Package Details if needed. Accept the SDK terms when prompted. Select a JDK 17 installation for Gradle.
3. Let Gradle sync. Open the terminal in the Client (Phone) folder and run the wrapper command below. Alternatively choose the debug variant and build APKs in the Build menu.

## Windows PowerShell

With a JDK and Android SDK installed, open PowerShell in the repository root. Set JAVA_HOME and ANDROID_HOME to their installation folders if they are not already set.

```powershell
Set-Location "Client (Phone)"
.\gradlew.bat assembleDebug lintDebug
```

On macOS or Linux, open a terminal in **Client (Phone)** and run `sh gradlew assembleDebug lintDebug`.

Find the package in `Client (Phone)/app/build/outputs/apk/debug/app-debug.apk` relative to the repository root.

Verify from the Client (Phone) folder with

```powershell
& "$env:ANDROID_HOME\build-tools\35.0.0\apksigner.bat" verify --verbose .\app\build\outputs\apk\debug\app-debug.apk
```

Gradle signs debug builds automatically. Keep the debug keystore private and reuse the same Android user home to install updates over this build. For installation and hardware checks follow [the user guide](../USER_GUIDE.md).

## Service permissions

Internet allows the LAN WebSocket. Vibration controls the motor. Notification access makes the disconnect action visible. The foreground service uses the [connected device service type](https://developer.android.com/develop/background-work/services/fgs/service-types#connected-device) for the PC connection. CHANGE_WIFI_STATE satisfies its network prerequisite. The app does not change Wi-Fi settings. A timed, renewed wake lock keeps the CPU available during a session. Disconnect after use.
