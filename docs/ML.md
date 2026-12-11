# ML implementation and evaluation

Classes 0?4 are neutral, forward flexion, backward extension, lateral flexion and transient axial rotation. Class 5 is derived from deviation duration. Profile IDs are configuration metadata.

The generator creates 100 simulated sessions split 70/15/15 into 10,500/2,250/2,250 windows. Inputs exclude profile, session, timestamps and duration metadata. Class-5 windows retain underlying movement labels in movement_class_id. Dataset details are in DATASET_CARD.txt.

Each sensor contributes nine features in upper, middle, lower order. Mean flexion, forward peak, extension peak, lateral peak, RMS axial speed, RMS transverse speed, acceleration-norm population SD, flexion population SD and lateral-angle population SD. Exact names and formulas are in ml/features.py and embedded/spine_core.c. Gravity is rotated to +Y and gyro bias is subtracted. Absolute yaw is unobservable with this six-axis configuration.

Decision-tree selection uses validation macro-F1 across depth and leaf-size candidates. Export has 25 nodes and depth 6. Random forest uses 100 trees, depth 14, minimum leaf size 3.

Clean test class counts are 375, 475, 475, 550, 375. Both models have diagonal confusion matrices with those counts and per-class precision, recall and F1 of 1.0. Full reports are in models/evaluation.json.

Synthetic stress seed 917 adds Gaussian noise to held-out sessions. Probe A adds acceleration SD 0.06 g and gyro SD 1 degree/second. Probe B adds 0.18 g, 2 degrees/second and per-window acceleration-offset SD 0.12 g.

| Probe | DT accuracy | DT macro-F1 | RF accuracy | RF macro-F1 |
|---|---:|---:|---:|---:|
| Extra noise | 0.505778 | 0.378893 | 0.770667 | 0.672173 |
| Acceleration/offset | 0.325778 | 0.217037 | 0.301778 | 0.170251 |

Stress per-class matrices have not been recorded. All partitions share one synthetic generator family. Real-person training samples total zero. Real-world accuracy remains unmeasured.

Vote >= 0.60 and three agreeing outputs adopt a stable label. Four disagreements clear an old label. Profile restrictions have separately configured limits and durations. Shared examples are 12 degrees, 10 seconds and 1.2 seconds to clear. P1-P4 start disabled.

![Held-out clean synthetic confusion matrices](../reports/confusion_matrices.png)
