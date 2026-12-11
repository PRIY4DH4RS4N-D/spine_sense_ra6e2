# Quaternion math adapted from SPINESENSE; see THIRD_PARTY.md.
"""Core quaternion Mahony fusion, neutral calibration, yaw high-pass, and 29-joint spine FK."""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Sequence, Tuple

import numpy as np

# 29 anatomical spine joints from Coccyx (0) to Occiput/Skull base (28)
SPINE_JOINT_NAMES: List[str] = [
    "Coccyx",
    "S3", "S2", "S1",
    "L5", "L4", "L3", "L2", "L1",
    "T12", "T11", "T10", "T9", "T8", "T7", "T6", "T5", "T4", "T3", "T2", "T1",
    "C7", "C6", "C5", "C4", "C3", "C2", "C1",
    "Occiput",
]

# Relative anatomical spacing weights for the 28 segments connecting the 29 joints
_SEGMENT_WEIGHTS = np.array([
    0.7, 0.8, 0.9,              # Coccyx -> S3 -> S2 -> S1
    1.2, 1.35, 1.35, 1.35, 1.3, # S1 -> L5..L1
    1.25, 1.2, 1.15, 1.1, 1.05, 1.0, 0.98, 0.95, 0.92, 0.9, 0.88, 0.85,  # L1 -> T12..T1
    0.82, 0.78, 0.76, 0.75, 0.74, 0.72, 0.70, 0.75,  # T1 -> C7..C1 -> Occiput
], dtype=np.float64)
_SEGMENT_WEIGHTS /= np.sum(_SEGMENT_WEIGHTS)

# Sensor anchor indices in the 29-joint chain:
#   MPU1 @ L5 (joint 4), MPU2 @ T7 (joint 14), MPU3 @ C7 (joint 21)
ANCHOR_MPU1 = 4
ANCHOR_MPU2 = 14
ANCHOR_MPU3 = 21


def quat_normalize(q: np.ndarray) -> np.ndarray:
    n = float(np.linalg.norm(q))
    if n < 1e-12:
        return np.array([1.0, 0.0, 0.0, 0.0], dtype=np.float64)
    return q / n


def quat_conj(q: np.ndarray) -> np.ndarray:
    return np.array([q[0], -q[1], -q[2], -q[3]], dtype=np.float64)


def quat_mult(a: np.ndarray, b: np.ndarray) -> np.ndarray:
    aw, ax, ay, az = a
    bw, bx, by, bz = b
    return np.array([
        aw * bw - ax * bx - ay * by - az * bz,
        aw * bx + ax * bw + ay * bz - az * by,
        aw * by - ax * bz + ay * bw + az * bx,
        aw * bz + ax * by - ay * bx + az * bw,
    ], dtype=np.float64)


def quat_to_rotmat(q: np.ndarray) -> np.ndarray:
    w, x, y, z = quat_normalize(q)
    return np.array([
        [1.0 - 2.0 * (y * y + z * z), 2.0 * (x * y - w * z), 2.0 * (x * z + w * y)],
        [2.0 * (x * y + w * z), 1.0 - 2.0 * (x * x + z * z), 2.0 * (y * z - w * x)],
        [2.0 * (x * z - w * y), 2.0 * (y * z + w * x), 1.0 - 2.0 * (x * x + y * y)],
    ], dtype=np.float64)


def rotmat_to_quat(R: np.ndarray) -> np.ndarray:
    tr = float(np.trace(R))
    if tr > 0.0:
        s = math.sqrt(tr + 1.0) * 2.0
        w = 0.25 * s
        x = (R[2, 1] - R[1, 2]) / s
        y = (R[0, 2] - R[2, 0]) / s
        z = (R[1, 0] - R[0, 1]) / s
    elif R[0, 0] > R[1, 1] and R[0, 0] > R[2, 2]:
        s = math.sqrt(1.0 + R[0, 0] - R[1, 1] - R[2, 2]) * 2.0
        w = (R[2, 1] - R[1, 2]) / s
        x = 0.25 * s
        y = (R[0, 1] + R[1, 0]) / s
        z = (R[0, 2] + R[2, 0]) / s
    elif R[1, 1] > R[2, 2]:
        s = math.sqrt(1.0 + R[1, 1] - R[0, 0] - R[2, 2]) * 2.0
        w = (R[0, 2] - R[2, 0]) / s
        x = (R[0, 1] + R[1, 0]) / s
        y = 0.25 * s
        z = (R[1, 2] + R[2, 1]) / s
    else:
        s = math.sqrt(1.0 + R[2, 2] - R[0, 0] - R[1, 1]) * 2.0
        w = (R[1, 0] - R[0, 1]) / s
        x = (R[0, 2] + R[2, 0]) / s
        y = (R[1, 2] + R[2, 1]) / s
        z = 0.25 * s
    return quat_normalize(np.array([w, x, y, z], dtype=np.float64))


def quat_slerp(q0: np.ndarray, q1: np.ndarray, t: float) -> np.ndarray:
    q0 = quat_normalize(q0)
    q1 = quat_normalize(q1)
    dot = float(np.dot(q0, q1))
    if dot < 0.0:
        q1 = -q1
        dot = -dot
    if dot > 0.9995:
        return quat_normalize(q0 + t * (q1 - q0))
    theta_0 = math.acos(min(1.0, max(-1.0, dot)))
    sin_0 = math.sin(theta_0)
    theta = theta_0 * t
    s0 = math.cos(theta) - dot * math.sin(theta) / sin_0
    s1 = math.sin(theta) / sin_0
    return quat_normalize(s0 * q0 + s1 * q1)


def wrap_pi(angle: float) -> float:
    return (angle + math.pi) % (2.0 * math.pi) - math.pi


def quat_from_y_angle(yaw_rad: float) -> np.ndarray:
    half = 0.5 * yaw_rad
    return np.array([math.cos(half), 0.0, math.sin(half), 0.0], dtype=np.float64)


def decompose_swing_twist_y(q: np.ndarray) -> Tuple[np.ndarray, float]:
    """Decompose q = q_swing * q_twist_y where q_twist_y rotates around +Y (up)."""
    q = quat_normalize(q)
    w, _, y, _ = q
    norm_tw = math.hypot(w, y)
    if norm_tw < 1e-12:
        q_twist = np.array([1.0, 0.0, 0.0, 0.0], dtype=np.float64)
    else:
        q_twist = np.array([w / norm_tw, 0.0, y / norm_tw, 0.0], dtype=np.float64)
    if q_twist[0] < 0.0:
        q_twist = -q_twist
    yaw = 2.0 * math.atan2(q_twist[2], q_twist[0])
    q_swing = quat_normalize(quat_mult(q, quat_conj(q_twist)))
    return q_swing, wrap_pi(yaw)


def extract_spine_angles_deg(q: np.ndarray) -> Tuple[float, float, float]:
    """Extract (flexion_deg, lateral_deg, twist_deg) in body frame (+Y up, +Z back, +X right).

    Positive flexion = bending forward (-Z direction).
    Positive lateral = bending right (+X direction).
    Positive twist   = rotating left/CCW around +Y.
    """
    R = quat_to_rotmat(q)
    up_world = R[:, 1]  # where local +Y points in calibrated frame
    flexion = math.degrees(math.atan2(-up_world[2], max(1e-6, math.hypot(up_world[0], up_world[1]))))
    lateral = math.degrees(math.atan2(up_world[0], max(1e-6, up_world[1])))
    _, twist_rad = decompose_swing_twist_y(q)
    twist = math.degrees(twist_rad)
    return flexion, lateral, twist


@dataclass
class MahonyFilter:
    """Quaternion Mahony AHRS filter with body-up = +Y gravity alignment."""

    kp: float = 2.5
    ki: float = 0.05
    q: np.ndarray = field(default_factory=lambda: np.array([1.0, 0.0, 0.0, 0.0], dtype=np.float64))
    integral_err: np.ndarray = field(default_factory=lambda: np.zeros(3, dtype=np.float64))
    initialized: bool = False

    def reset(self) -> None:
        self.q = np.array([1.0, 0.0, 0.0, 0.0], dtype=np.float64)
        self.integral_err[:] = 0.0
        self.initialized = False

    def init_from_accel(self, accel_g: np.ndarray) -> None:
        n = float(np.linalg.norm(accel_g))
        if n < 0.2:
            return
        a = accel_g / n  # points toward world +Y in body frame
        target = np.array([0.0, 1.0, 0.0], dtype=np.float64)
        cross = np.cross(a, target)
        dot = float(np.clip(np.dot(a, target), -1.0, 1.0))
        if dot < -0.9999:
            self.q = np.array([0.0, 1.0, 0.0, 0.0], dtype=np.float64)
        else:
            s = math.sqrt((1.0 + dot) * 2.0)
            self.q = quat_normalize(np.array([0.5 * s, cross[0] / s, cross[1] / s, cross[2] / s], dtype=np.float64))
        self.integral_err[:] = 0.0
        self.initialized = True

    def update(self, accel_g: np.ndarray, gyro_rads: np.ndarray, dt: float) -> np.ndarray:
        if not self.initialized:
            self.init_from_accel(accel_g)
            if not self.initialized:
                return self.q

        omega = gyro_rads.astype(np.float64, copy=True)
        a_norm_val = float(np.linalg.norm(accel_g))
        if 0.3 < a_norm_val < 2.5:
            a_norm = accel_g / a_norm_val
            R = quat_to_rotmat(self.q)
            g_est_body = R[1, :]  # R^T @ [0, 1, 0]
            err = np.cross(a_norm, g_est_body)
            if self.ki > 0.0:
                self.integral_err += self.ki * err * dt
            omega += self.kp * err + self.integral_err

        q_dot = 0.5 * quat_mult(self.q, np.array([0.0, omega[0], omega[1], omega[2]], dtype=np.float64))
        self.q = quat_normalize(self.q + q_dot * dt)
        return self.q


