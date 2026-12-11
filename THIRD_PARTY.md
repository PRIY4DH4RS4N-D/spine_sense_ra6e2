# Source acknowledgments

The SG90 extension additionally uses the Renesas FSP v6.5.0 GPT driver and timer API fetched from the official renesas/fsp repository. Original copyright and BSD-3-Clause notices are retained in the imported source files.

This independent project imports the Renesas FSP 6.5.0 board, CMSIS, and driver files and SEGGER RTT support from the existing `the original e2studio project` installation. Preserve the copyright and license notices inside those files. The board/FSP support is supplied under its included vendor notices; it was not authored for this project.

Quaternion helpers and the Mahony filter in `web/fusion.py` are adapted from the local SPINESENSE `spine_viewer/core.py`, project repository: https://github.com/Senthil7271/SPINESENSE . The new acquisition protocol, three-device diagnostics, server and viewer are separate project files.

Three.js 0.169.0 and OrbitControls are bundled locally under MIT; see `web/vendor/THREE_LICENSE.txt`. Python dependencies have their own installed package license notices. Sensor geometry is constructed procedurally in `web/app.js`; it does not use the earlier supplied reference images.
