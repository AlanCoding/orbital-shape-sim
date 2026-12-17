"""Collector inlet speeds in the repository's wind-free corotating atmosphere."""

import numpy as np
from scipy.optimize import brentq

from .physics import EARTH_SPIN, RE, normal


def collection_pass(state, perigee_time, start, end, ceiling_m=100000.0):
    """Report perigee and an explicitly defined altitude-window speed profile.

    The 100 km ceiling is a reporting convention, not an intake-open command.
    state(t) returns inertial Cartesian position and velocity for one passage.
    Ranges are sampled at 501 times plus the exact perigee event.
    """

    def altitude(t):
        return np.linalg.norm(state(t)[:2]) - RE

    if not start < perigee_time < end or altitude(perigee_time) >= ceiling_m:
        raise ValueError("Need a bracketed perigee below the reporting ceiling")
    entry = brentq(lambda t: altitude(t) - ceiling_m, start, perigee_time, xtol=1e-9)
    exit_time = brentq(lambda t: altitude(t) - ceiling_m, perigee_time, end, xtol=1e-9)
    times = np.unique(np.r_[np.linspace(entry, exit_time, 501), perigee_time])
    yy = np.array([state(t)[:4] for t in times])
    air_velocity = EARTH_SPIN * np.column_stack([-yy[:, 1], yy[:, 0]])
    air_speed = np.linalg.norm(yy[:, 2:4] - air_velocity, axis=1)
    inertial_speed = np.linalg.norm(yy[:, 2:4], axis=1)
    peri = np.asarray(state(perigee_time))
    report = {
        "reference_frame": "Equatorial prograde orbit; rigidly corotating atmosphere; no wind",
        "reporting_window": "Altitude at or below ceiling; not an intake-open schedule",
        "ceiling_altitude_m": ceiling_m,
        "perigee_altitude_m": float(altitude(perigee_time)),
        "perigee_inertial_speed_m_s": float(np.linalg.norm(peri[2:4])),
        "perigee_air_relative_speed_m_s": float(
            np.linalg.norm(peri[2:4] - EARTH_SPIN * normal(peri[:2]))
        ),
        "entry_time_from_perigee_s": float(entry - perigee_time),
        "exit_time_from_perigee_s": float(exit_time - perigee_time),
        "duration_s": float(exit_time - entry),
        "air_relative_speed_range_m_s": [
            float(air_speed.min()),
            float(air_speed.max()),
        ],
        "inertial_speed_range_m_s": [
            float(inertial_speed.min()),
            float(inertial_speed.max()),
        ],
        "range_method": "501 uniformly spaced times plus exact perigee event",
    }
    profile = {
        "time_from_perigee_s": (times - perigee_time).tolist(),
        "altitude_m": (np.linalg.norm(yy[:, :2], axis=1) - RE).tolist(),
        "air_relative_speed_m_s": air_speed.tolist(),
        "inertial_speed_m_s": inertial_speed.tolist(),
    }
    return report, profile
