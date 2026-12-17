"""Finite guided push/catch strokes around a drag-loaded collector flight.

The carrier is prescribed circular. This closes the collector's position and
velocity at a moving catcher, then holds it at the dock before the next launch.
The guide's full vector force includes differential gravity and Coriolis terms.
It is not a solved pole/tether mechanism or a finite-mass propulsion cycle.
"""

from dataclasses import dataclass

import numpy as np
from scipy.integrate import solve_ivp
from scipy.optimize import root

from .collection_metrics import collection_pass
from .physics import MU, RE, atmosphere, gravity, normal


@dataclass(frozen=True)
class Inputs:
    carrier_altitude_m: float = 200000.0
    perigee_altitude_m: float = 85000.0
    collector_mass_kg: float = 500000.0
    collection_impulse_Ns: float = 6000000.0
    guide_acceleration_m_s2: float = 0.8
    service_time_s: float = 300.0
    scale_height_m: float = 7000.0

    @property
    def radius(self):
        return RE + self.carrier_altitude_m

    @property
    def rate(self):
        return np.sqrt(MU / self.radius**3)

    @property
    def period(self):
        return 2 * np.pi / self.rate


def rotate(v, angle):
    co, si = np.cos(angle), np.sin(angle)
    return np.asarray(v) @ np.array([[co, si], [-si, co]])


def guide_state(c, distance_time, angle, inward=False):
    """Local-frame inertial state on a straight, carrier-rotating guide.

    distance_time is elapsed launch time, or remaining capture time. The dock
    is distance_time=0. Capture reaches the dock continuously at zero speed.
    """
    u = np.array([np.cos(angle), np.sin(angle)])
    a = c.guide_acceleration_m_s2
    q = 0.5 * a * distance_time**2 * u
    qd = (-1 if inward else 1) * a * distance_time * u
    qdd = a * u
    r = np.array([c.radius, 0.0]) + q
    v = qd + c.rate * normal(r)
    acc = qdd + 2 * c.rate * normal(qd) - c.rate**2 * r
    return np.r_[r, v], acc - gravity(r)


def flight(c, coordinates, rtol=2e-12, max_step=10.0):
    tl, al, tc, ac, duration, logdrag = coordinates
    if not (
        0.1 < tl < 5 and 0.1 < tc < 5 and 0.7 < duration < 1.3 and -5 < logdrag < 0
    ):
        raise ValueError("Outside the direct-flight search domain")
    tl, tc, duration = tl * 100, tc * 100, duration * c.period
    initial, _ = guide_state(c, tl, al)

    def rhs(_t, y):
        if np.linalg.norm(y[:2]) < RE + 60000:
            raise ValueError("Collector crossed the ground guard")
        aero, drag = atmosphere(
            y[:2],
            y[2:4],
            10**logdrag,
            0.0,
            c.perigee_altitude_m,
            c.scale_height_m,
        )
        return np.r_[
            y[2:4],
            gravity(y[:2]) + aero,
            c.collector_mass_kg * drag,
            c.collector_mass_kg * np.dot(aero, y[2:4]),
        ]

    def radial_speed(_t, y):
        return np.dot(y[:2], y[2:4])

    sol = solve_ivp(
        rhs,
        (0, duration),
        np.r_[initial, 0.0, 0.0],
        method="DOP853",
        rtol=rtol,
        atol=rtol * 0.01,
        max_step=max_step,
        events=radial_speed,
        dense_output=True,
    )
    events = [(t, y) for t, y in zip(sol.t_events[0], sol.y_events[0])]
    perigees = [(t, y) for t, y in events if np.linalg.norm(y[:2]) < c.radius]
    apogees = [(t, y) for t, y in events if np.linalg.norm(y[:2]) > c.radius]
    if len(perigees) != 1 or len(apogees) != 1:
        raise ValueError("Require one atmospheric minimum and one higher apogee")
    target, _ = guide_state(c, tc, ac, inward=True)
    target = rotate(target.reshape(2, 2), c.rate * duration).ravel()
    residual = np.r_[
        (sol.y[:4, -1] - target) / [1e5, 1e5, 100, 100],
        (np.linalg.norm(perigees[0][1][:2]) - RE - c.perigee_altitude_m) / 1e5,
        sol.y[4, -1] / c.collection_impulse_Ns - 1,
    ]
    return residual, sol, perigees[0], apogees[0]


def solve(c=None, seed=None):
    c = c or Inputs()
    if seed is None:
        seed = [2.01121725, 2.84666060, 1.72067816, 0.21258640, 0.94037619, -1.61198620]
    fit = root(lambda x: flight(c, x)[0], seed, tol=1e-9)
    if np.linalg.norm(fit.fun) > 1e-8:
        raise RuntimeError(f"Direct stroke match failed: {fit.fun}")
    return fit.x


def cycle_state(c, coordinates, sol, time):
    """Release -> free flight -> capture -> dock/transfer -> launch again.

    Contact endpoints match the propagated flight; the initial latch applies no
    impulse. Subsequent launches repeat the local cycle at a new longitude.
    """
    tl, al, tc, ac = coordinates[:4]
    tl, tc = tl * 100, tc * 100
    end = sol.t[-1]
    if time <= end:
        return sol.sol(time)[:4], "Free flight"
    if time <= end + tc:
        local, _ = guide_state(c, end + tc - time, ac, inward=True)
        stage = "Capture stroke"
    elif time <= end + tc + c.service_time_s:
        local = np.array([c.radius, 0.0, 0.0, c.rate * c.radius])
        stage = "Docked: transfer"
    else:
        local, _ = guide_state(c, time - end - tc - c.service_time_s, al)
        stage = "Launch stroke"
    return rotate(local.reshape(2, 2), c.rate * time).ravel(), stage


def summarize(c, coordinates):
    residual, sol, peri, apo = flight(c, coordinates)
    tl, al, tc, ac = coordinates[:4]
    tl, tc = tl * 100, tc * 100
    period = sol.t[-1] + tc + c.service_time_s + tl
    report = {
        "status": "PRESCRIBED_CARRIER_GUIDED_STROKE_CYCLE",
        "verified_finite_mass_mechanism": False,
        "model_limits": [
            "Circular carrier prescribed; carrier recoil and reboost not solved",
            "Two-axis guide reaction required; pole/tether mechanism not solved",
            "Transfer duration assumed; no collected-mass change",
        ],
        "carrier_altitude_m": c.carrier_altitude_m,
        "carrier_period_s": c.period,
        "collector_mass_kg": c.collector_mass_kg,
        "flight_time_s": float(sol.t[-1]),
        "service_time_s": c.service_time_s,
        "release_to_release_time_s": float(period),
        "next_release_longitude_shift_deg": float(np.degrees(c.rate * period) - 360),
        "collection_impulse_Ns": float(sol.y[4, -1]),
        "atmospheric_work_J": float(sol.y[5, -1]),
        "perigee_altitude_m": float(np.linalg.norm(peri[1][:2]) - RE),
        "perigee_time_s": float(peri[0]),
        "apogee_altitude_m": float(np.linalg.norm(apo[1][:2]) - RE),
        "apogee_time_s": float(apo[0]),
        "catch_position_error_m": float(np.linalg.norm(residual[:2]) * 1e5),
        "catch_velocity_error_m_s": float(np.linalg.norm(residual[2:4]) * 100),
        "guide_coordinate_acceleration_m_s2": c.guide_acceleration_m_s2,
        "events": {},
    }
    report["collection"], _ = collection_pass(sol.sol, peri[0], 0.0, sol.t[-1])
    for label, t, angle, inward in [
        ("release", tl, al, False),
        ("catch", tc, ac, True),
    ]:
        y, _ = guide_state(c, t, angle, inward)
        dv = y[2:] - [0, c.rate * c.radius]
        contact = [guide_state(c, dt, angle, inward) for dt in np.linspace(0, t, 1001)]
        forces = np.array([a for _, a in contact])
        power = np.array([c.collector_mass_kg * np.dot(y[2:], a) for y, a in contact])
        dock_energy = -MU * c.collector_mass_kg / (2 * c.radius)
        endpoint_energy = c.collector_mass_kg * (
            np.dot(y[2:], y[2:]) / 2 - MU / np.linalg.norm(y[:2])
        )
        u = np.array([np.cos(angle), np.sin(angle)])
        report["events"][label] = {
            "collector_altitude_m": float(np.linalg.norm(y[:2]) - RE),
            "inertial_speed_m_s": float(np.linalg.norm(y[2:])),
            "relative_to_carrier_speed_m_s": float(np.linalg.norm(dv)),
            "relative_velocity_carrier_radial_alongtrack_m_s": dv.tolist(),
            "speed_along_rotating_guide_m_s": float(c.guide_acceleration_m_s2 * t),
            "stroke_length_m": float(0.5 * c.guide_acceleration_m_s2 * t**2),
            "stroke_time_s": float(t),
            "peak_contact_acceleration_m_s2": float(
                np.linalg.norm(forces, axis=1).max()
            ),
            "peak_transverse_guide_acceleration_m_s2": float(
                abs(np.array(forces) @ normal(u)).max()
            ),
            "peak_contact_force_N": float(
                c.collector_mass_kg * np.linalg.norm(forces, axis=1).max()
            ),
            "peak_absolute_inertial_contact_power_W": float(abs(power).max()),
            "inertial_contact_work_J": float(
                dock_energy - endpoint_energy
                if inward
                else endpoint_energy - dock_energy
            ),
        }
    samples = np.linspace(0, period, 3001)
    states = np.array([cycle_state(c, coordinates, sol, t)[0] for t in samples])
    slip = c.radius * (
        np.unwrap(np.arctan2(states[:, 1], states[:, 0])) - c.rate * samples
    )
    report["alongtrack_slip_range_m"] = [float(slip.min()), float(slip.max())]
    # Same fitted control, tighter independent integration settings.
    tight, _, _, _ = flight(c, coordinates, rtol=5e-13, max_step=3.0)
    report["tight_replay"] = {
        "catch_position_error_m": float(np.linalg.norm(tight[:2]) * 1e5),
        "catch_velocity_error_m_s": float(np.linalg.norm(tight[2:4]) * 100),
    }
    return report, sol
