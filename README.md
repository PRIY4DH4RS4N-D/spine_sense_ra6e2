# SpineSense V1
### Three-IMU movement monitoring on Renesas RA6E2

![Animated architecture](docs/assets/architecture.svg)

**RA6 Sentinels** / Senthil Kumar M / Priyadharsan D / S S Jhotheeshwar / Ramaprakash B

SpineSense combines three IMUs, embedded C decision-tree inference, a 3D web dashboard, Android voice guidance and optional SG90 alerts. App version **5.2** includes the updated intro and hardware utilization. Recorded firmware evidence corresponds to build **5.1**.

[Deployment guide](docs/DEPLOYMENT.md) / [ML details](docs/ML.md) / [Proof records](docs/EVIDENCE.md) / [Pin diagram](docs/wiring/SpineSense_V1_Pin_Diagram.png)

## Features

- Upper/C7, middle/T7 and lower/L5 sensor roles.
- Instant Calibrate makes the current pose the display and MCU reference.
- A 25-node, depth-6 embedded tree classifies five movements using 27 features.
- Duration logic generates sustained non-neutral state 5.
- Five configurable monitoring profiles and user-approved restriction settings.
- Live, Anatomy, ML Lab, Trends, Coach and Settings views.
- Ten-second 3D intro, Android voice guidance and connection recovery.
- Explicitly armed SG90 cues with a bounded ten-second burst.

The verified transport is **RA6E2 / USB/J-Link RTT / laptop / local Wi-Fi / Android**. Direct DA16600 radio and DA14531/SmartConsole BLE telemetry remain pending verification. Fresh deployment requires a live hardware check.

## Quick start

Windows PowerShell and Python 3.11 or newer.

```powershell
git clone https://github.com/PRIY4DH4RS4N-D/spine_sense_ra6e2.git
cd spine_sense_ra6e2
py -3.11 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe tools/setup.py
```

Install SEGGER J-Link and Arm GNU Toolchain 13.2. Set your onboard probe serial. ARM_GCC can select an alternative compiler executable and JLINK_DIR can select a SEGGER installation.

```powershell
$env:JLINK_SERIAL = "YOUR_PROBE_SERIAL"
.\build_firmware.bat
.\flash_board.bat
.\start_laptop_dashboard.bat
```

For phone access use start_viewer.bat and the printed laptop LAN address. Keep the terminal running. Full Android and replay instructions are in the deployment guide.

## Dashboard gallery

These development captures document the interface. Anatomy and ML Lab captures use labelled synthetic replay.

![Cinematic intro from an earlier capture](docs/assets/studio4_intro.png)
![Anatomy explorer on synthetic replay](docs/assets/studio5_anatomy.png)
![ML Lab on synthetic replay](docs/assets/studio5_ml.png)

## Recorded hardware performance

| Measurement | Recorded value |
|---|---:|
| Board frames | 500 / 10 seconds, 50 Hz |
| Valid inference packets | 21 |
| Median compute block | 420,016 cycles / 2.10008 ms at 200 MHz |
| Minimum / maximum cycles | 419,985 / 421,236 |
| Median inference interval | 502 ms |
| Flash footprint | 46,904 B / 256 KiB, 17.9% |
| Static and reserved SRAM | 22,832 B / 40 KiB, 55.7% |

The timed block covers quality checks, features, prediction and stability guard. RAM includes reserved stack and heap. Runtime memory peaks, total CPU load, power and end-to-end latency remain unmeasured.

![Recorded resource allocation](docs/assets/utilization.svg)

## Synthetic ML results

The dataset contains 15,000 windows, 100 samples per window and 18 channels. The tree learns movement classes 0-4. Class-5 windows retain an underlying movement label for classifier training. A causal temporal rule generates sustained state 5.

Both models achieved accuracy 1.0 and macro-F1 1.0 on 2,250 clean held-out synthetic windows. Added-noise accuracy falls to 50.58% for the decision tree and 77.07% for the random forest. Stronger acceleration and offset perturbations produce 32.58% and 30.18% accuracy.

**Real-world and clinical accuracy remain unmeasured.** Profile IDs represent configuration choices. Three orientations drive an illustrative spine between measurement sites.

## Project structure

| Folder | Contents |
|---|---|
| firmware | RA6E2 application, FSP support, linker script |
| embedded | Feature extraction, exported tree, alert policy |
| ml | Synthetic generation, training, evaluation |
| web | Server, 3D studio, diagnostics |
| android | Application source and resources |
| models / reports | Exported models and synthetic metrics |
| tests | Software and native C checks |
| docs/evidence | Selected recorded proof |
| e2studio | Importable source-view project |

Large raw archives are generated locally. Private profiles, calibration, Wi-Fi credentials, signing keys and device logs remain local. Firmware and APK binaries are built from source.

## Release checks

The publication checkout passed **62 software tests**, native C label parity on **15,000 / 15,000 synthetic windows**, Python/XML parsing and the RA6E2 firmware build. Placeholder network configuration gives a 46,920 B flash build. Android build instructions use standard SDK environment variables and need validation on a fresh SDK installation. [Check record](docs/evidence/publication_checks.json)

## Attribution

Based on the earlier [Senthil7271/SPINESENSE project](https://github.com/Senthil7271/SPINESENSE), with Renesas FSP, CMSIS, SEGGER RTT and Three.js components. Retain included vendor notices. This publication adds no blanket license for third-party material. See [acknowledgments](THIRD_PARTY.md).
