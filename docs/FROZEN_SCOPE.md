# SpineSense V1 - frozen implementation scope

Accepted user specification, 7 December 2026. This supersedes the earlier ten-pattern proposal.

- P1 Lumbar disc disorders; P2 Spinal curvature disorders; P3 Degenerative spinal disorders; P4 Spinal injury and recovery; P5 Healthy individual.
- Profiles are manually selected configurations. They are never disease targets or diagnostic predictions.
- Classes: 0 Neutral posture; 1 Forward flexion; 2 Backward extension; 3 Lateral flexion; 4 Axial rotation; 5 Sustained non-neutral posture.
- Primary Decision Tree predicts classes 0-4. Class 5 comes from elapsed deviation and personalized rules. It is not trained as an independent movement class.
- Exactly 15,000 synthetic windows: 5 profiles x 6 states x 500 windows. Three IMUs, 18 raw channels. Simulated session groups are disjoint across training, validation and test.
- No real sensor recording, previous calibration capture or user telemetry is used to train or evaluate the ML models.
- Random Forest is the offline comparison model. Optional angle regression is outside the required implementation.
- Embedded C feature extraction, Decision Tree inference, calibration and restrictions target RA6E2.
- Android and 3D dashboard retain the working app and measured-source labels.
- Direct DA16600 Wi-Fi is required by the scope but presently blocked by the module's unresolved startup and unavailable debug hardware. Prepared code is not proof of wireless operation.
- Three IMUs do not measure individual vertebrae or establish spinal diagnoses. Six-axis axial rotation is short-window angular motion, without an absolute heading reference.
- P1-P4 alerts stay disabled until restriction settings are entered and the operator confirms they came from the patient's clinician. Demonstration settings are never clinical recommendations.
