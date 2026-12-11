# Recorded proof

These records describe development bench observations from 10 December 2026. Fresh deployment needs a live connection check.

- evidence/build.json identifies the firmware hash and compiler.
- evidence/firmware_size.txt records flash 46,904 B and static/reserved SRAM 22,832 B. Stack and heap each reserve 4 KiB. Sensor window uses 7,200 B.
- evidence/ppt_hardware_check.json records 500 frames in 10 seconds and 21 valid inference packets. Median 420,016 cycles is 2.10008 ms at 200 MHz. Inference interval median is 502 ms. The timed block includes quality, features, tree and guard.
- evidence/c_parity.json records native host C parity.
- evidence/servo_bench.json preserves 10.172-second automatic onset and the user's confirmation that the unloaded pointer moved repeatedly and stopped. GPIO readback describes electrical output. Shaft force is unmeasured.
- models/evaluation.json contains held-out synthetic metrics. reports/synthetic_stress.json contains synthetic perturbation metrics.

The measured compute block occupies approximately 0.42% of the recorded inference interval. Total CPU load, runtime memory peaks, power and end-to-end latency remain unmeasured. DA16600 direct wireless, SmartConsole BLE telemetry and coin-motor physical operation remain unverified.

README screenshots show earlier captured UI states. Anatomy and ML Lab gallery images use labelled synthetic replay. Private credentials, local calibration, patient settings, signing keys and device logs are excluded from publication.

## Publication checkout checks

On 11 December 2026 the publication checkout passed 62 tests and native C parity for all 15,000 windows. Its firmware build uses placeholder network configuration and produces 46,920 B flash and 22,832 B static/reserved RAM. The earlier benchmark build used local configuration and had a 46,904 B flash footprint. Publication source checks did not reflash hardware. Android build settings were generalized to JAVA_HOME and ANDROID_SDK_ROOT. A fresh Android build from this checkout remains unverified. See evidence/publication_checks.json and evidence/publication_c_parity.json.
