# Deployment

## Wiring

| Device | SCL | SDA | AD0 | Role |
|---|---|---|---|---|
| MPU1 | D15/P100 | D14/P101 | GND, 0x68 | Upper/C7 |
| MPU2 | D15/P100 | D14/P101 | 3V3, 0x69 | Middle/T7 |
| MPU3 | D0/P410 | D1/P411 | GND, 0x68 | Lower/L5 |

All IMUs use board 3V3 and common GND. SG90 signal uses D6/P113, red uses separate regulated 5 V, and brown/black joins supply and board GND. Power off before rewiring. DA16600 can occupy PMOD1. Direct communication remains unverified.

## Build and flash

Complete README setup, then use build_firmware.bat, flash_board.bat and start_laptop_dashboard.bat. The flasher releases the viewer, checks the HEX hash and explicitly selects JLINK_SERIAL. Confirm O.K. before launching the viewer. If J-Link reports out of sync, disconnect external actuator power and reconnect the onboard J-Link USB data cable.

start_viewer.bat prints the phone LAN URL. Laptop and phone must share a local network. Set the printed address in Android Settings. DHCP can change it. Keep the viewer running.

Calibrate sets the current pose as neutral and disarms physical outputs. Gyro offset measurement is separately available in Settings. Physical output starts disabled and needs explicit arming. Bench checks use an unloaded servo off the body.

## Android

Install a Java JDK and Android SDK with platform-tools, build-tools and platform API 35. Put adb on PATH or set ADB.

```powershell
$env:JAVA_HOME = "C:/Path/To/JDK"
$env:ANDROID_SDK_ROOT = "C:/Path/To/Android/Sdk"
.\.venv\Scripts\python.exe tools/build_android.py
.\.venv\Scripts\python.exe tools/open_phone.py --install
```

The APK is android/build/SpineSense.apk. The build creates a local debug signing key. Preserve that key for future updates. An existing installation signed with another key cannot be updated directly.

## Synthetic replay and tests

Raw synthetic archives exceed ordinary GitHub file limits and are generated locally. Recorded models and evaluation files are included.

```powershell
.\.venv\Scripts\python.exe -m ml.generate_dataset
.\start_synthetic_demo.bat
```

Retraining uses ml.train, ml.stress_test and ml.evaluate_temporal. Native parity and software tests need GCC on PATH or CC pointing to host GCC. Generate the dataset first.

```powershell
$env:CC = "gcc"
.\.venv\Scripts\python.exe -m ml.verify_c
.\.venv\Scripts\python.exe -m unittest discover -s tests
```

## e2 studio

Import e2studio through File / Import / Existing Projects into Workspace. Relative links expose firmware, embedded ML and build output. This source-view project uses the command-line build. FSP configurator metadata is unavailable in this independent project.

## Configuration

Run tools/setup.py to create disabled profiles.json from the example. P1-P4 require clinician-provided settings confirmation before alerts enable. Build copies network_config.example.h locally if needed. Enter credentials only in the ignored network_config.h.
