"""Independent two-body and finite-mass force primitives (metres, seconds, kg)."""

import numpy as np
from scipy.optimize import brentq

MU = 3.986004418e14
RE = 6_378_137.0
G0 = 9.80665
EARTH_SPIN = 7.2921159e-5


def cross(a, b):
    return a[..., 0] * b[..., 1] - a[..., 1] * b[..., 0]


def normal(v):
    return np.array([-v[1], v[0]])


def gravity(r):
    return -MU * np.asarray(r) / np.linalg.norm(r, axis=-1)[..., None] ** 3


def elements(r, v):
    radius = np.linalg.norm(r)
    energy = np.dot(v, v) / 2 - MU / radius
    h = cross(r, v)
    ev = -normal(v) * h / MU - r / radius
    a = -MU / (2 * energy)
    e = np.linalg.norm(ev)
    return {
        "a": a,
        "e": e,
        "e_vector": ev,
        "energy": energy,
        "h": h,
        "perigee": a * (1 - e),
        "apogee": a * (1 + e),
    }


def kepler(r, v, time):
    """Elliptic f,g propagation; nonsingular at e=0, signed times supported.

    Solve for the change in eccentric anomaly, without extracting periapsis.
    Hyperbolic/parabolic orbits are deliberately outside this LEO interface.
    """
    r, v = np.asarray(r, float), np.asarray(v, float)
    r0 = np.linalg.norm(r)
    a = elements(r, v)["a"]
    if not np.isfinite(a) or a <= 0:
        raise ValueError("Kepler coast requires a bound ellipse")
    n = np.sqrt(MU / a**3)
    # Whole revolutions do not alter the Cartesian state.
    dt = (time + np.pi / n) % (2 * np.pi / n) - np.pi / n
    sigma = np.dot(r, v) / np.sqrt(MU * a)

    def equation(de):
        return de - (1 - r0 / a) * np.sin(de) + sigma * (1 - np.cos(de)) - n * dt

    de = brentq(equation, -2 * np.pi, 2 * np.pi, xtol=1e-14)
    f = 1 - a / r0 * (1 - np.cos(de))
    g = dt - (de - np.sin(de)) / n
    rf = f * r + g * v
    radius = np.linalg.norm(rf)
    fdot = -np.sqrt(MU * a) * np.sin(de) / (radius * r0)
    gdot = 1 - a / radius * (1 - np.cos(de))
    return rf, fdot * r + gdot * v


def tether_tension(
    m1, m2, displacement, relative_velocity, free_accel, length_accel=0.0
):
    """Required signed constraint force; negative means a cable must go slack.

    This diagnostic is NOT clipped to disguise a compression requirement.
    """
    if min(m1, m2) <= 0:
        raise ValueError("Both tether endpoints need positive finite mass")
    length = np.linalg.norm(displacement)
    u = displacement / length
    transverse2 = (
        np.dot(relative_velocity, relative_velocity) - np.dot(u, relative_velocity) ** 2
    )
    return (
        m1
        * m2
        / (m1 + m2)
        * (np.dot(u, free_accel) + transverse2 / length - length_accel)
    )


def cable_force(displacement, relative_velocity, length, stiffness, damping):
    """Unilateral compliant cable, useful for explicit slack/taut capture.

    Returns force on endpoint 1. A slack cable never pushes or damps.
    Elastic energy is k*max(d-length,0)^2/2; damping removes energy.
    """
    distance = np.linalg.norm(displacement)
    if distance <= length:
        return np.zeros(2)
    u = displacement / distance
    tension = max(
        0.0, stiffness * (distance - length) + damping * np.dot(u, relative_velocity)
    )
    return tension * u


def atmosphere(
    r,
    v,
    reference_accel,
    lift_to_drag=0.0,
    reference_altitude=85_000.0,
    scale_height=7_000.0,
):
    """Continuous rotating-air drag; +L/D points outward on a prograde pass.

    reference_accel absorbs density and Cd*A/m at 7.5 km/s. It is calibrated
    against the *scalar drag impulse* supplied by atmo-scoops, once per shot.
    There is no extra intake-momentum term and no collector thrust.
    """
    rel = v - EARTH_SPIN * normal(r)
    speed = np.linalg.norm(rel)
    altitude = np.linalg.norm(r) - RE
    drag = (
        reference_accel
        * np.exp(np.clip((reference_altitude - altitude) / scale_height, -100, 40))
        * (speed / 7500.0) ** 2
    )
    if speed == 0:
        return np.zeros(2), 0.0
    direction = rel / speed
    return drag * (-direction - lift_to_drag * normal(direction)), drag


def resonance(p, q, perigee_altitude=85_000.0):
    """Drag-free radial-tip seed: p mother turns during q scoop turns."""
    if not 0 < p < q:
        raise ValueError("Require 0 < mother turns p < scoop turns q")
    ratio = p / q
    x = brentq(lambda x: (1 + x) ** 2 - 4 * ratio**2 * x**3, 1.0, 100.0)
    rp = RE + perigee_altitude
    ra = x * rp
    a = (rp + ra) / 2
    rm = a / ratio ** (2 / 3)
    return {
        "mother_radius_m": rm,
        "apogee_radius_m": ra,
        "length_m": rm - ra,
        "scoop_period_s": 2 * np.pi * np.sqrt(a**3 / MU),
        "mother_period_s": 2 * np.pi * np.sqrt(rm**3 / MU),
    }
