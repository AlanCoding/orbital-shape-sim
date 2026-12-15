"""Two-scoop geometry for the user's two-equal-half rotovator.

This constructs opposite eccentricity vectors, then independently propagates
both free scoops and the massive barbell through continuous collection loads.
It is a launch/phasing seed, not a solved double-capture or rotor-reset cycle.
"""

import numpy as np
from scipy.integrate import solve_ivp
from scipy.optimize import brentq, root

from .physics import MU, RE, atmosphere, elements, gravity, normal
from .rotovator import endpoints, pair_dynamics


def opposite_perigee_seed(inputs, arm_m=70_000.0):
    """Solve spin and CM tangential speed for two opposite 85-km perigees.

    Release from a tangential barbell. Symmetry gives equal semimajor axes and
    eccentricity magnitudes; cancelling the common x eccentricity component
    makes the two apsidal directions exactly opposite in the ideal coast.
    """
    radius = RE + inputs.center_altitude_m
    vc = np.sqrt(MU / radius)

    def residual(x):
        w = x[0] * 0.001
        v = vc + x[1]
        e = elements(np.array([radius, arm_m]), np.array([-w * arm_m, v]))
        return [
            e["e_vector"][0] * 1000,
            (e["perigee"] - RE - inputs.perigee_altitude_m) / 1000,
        ]

    fit = root(residual, [-2.0, -2.0])
    if not fit.success or np.linalg.norm(fit.fun) > 1e-6:
        raise RuntimeError("Opposite-perigee seed did not converge")
    pair = np.array([radius, 0.0, 0.0, vc + fit.x[1], np.pi / 2, fit.x[0] * 0.001])
    half = inputs.mother_mass_kg / 2
    r1, v1, r2, v2 = endpoints(pair, half, half, 2 * arm_m, 0.0)
    ea, eb = elements(r1, v1), elements(r2, v2)
    return (
        pair,
        np.r_[r1, v1, r2, v2],
        {
            "status": "IDEALIZED_ONLY",
            "arm_m": arm_m,
            "full_length_m": 2 * arm_m,
            "spin_rad_s": float(pair[5]),
            "center_tangential_offset_m_s": float(fit.x[1]),
            "perigee_altitude_m": float(ea["perigee"] - RE),
            "apogee_altitude_m": float(ea["apogee"] - RE),
            "eccentricity_vectors": [ea["e_vector"].tolist(), eb["e_vector"].tolist()],
            "ideal_scoop_period_s": float(2 * np.pi * np.sqrt(ea["a"] ** 3 / MU)),
            "ideal_apsidal_separation_deg": float(
                np.degrees(
                    np.arccos(
                        np.clip(
                            np.dot(ea["e_vector"], eb["e_vector"])
                            / (ea["e"] * eb["e"]),
                            -1,
                            1,
                        )
                    )
                )
            ),
            "verified_cycle": False,
        },
    )


def paired_study(inputs, arm_m=70_000.0, samples=1601):
    pair, scoops, report = opposite_perigee_seed(inputs, arm_m)
    half = inputs.mother_mass_kg / 2
    duration = inputs.period
    # Two impulses per reference mother orbit; total thrust divided equally.
    thrust = 2 * inputs.force if inputs.thrust_N is None else inputs.force
    # Retarget the continuous atmospheric minimum, not just the vacuum perigee.
    radius = RE + inputs.center_altitude_m
    vc = np.sqrt(MU / radius)

    def calibrate(x):
        w = x[0] * 0.001
        initial = np.array([radius, -arm_m, w * arm_m, vc + x[1]])
        coefficient = 10 ** x[2] if inputs.collection_impulse_Ns else 0.0

        def rhs(t, y):
            a, d = atmosphere(
                y[:2],
                y[2:4],
                coefficient,
                inputs.lift_to_drag,
                inputs.perigee_altitude_m,
                inputs.scale_height_m,
            )
            return np.r_[y[2:4], gravity(y[:2]) + a, inputs.scoop_mass_kg * d]

        def peri(t, y):
            return np.dot(y[:2], y[2:4])

        peri.direction = 1
        s = solve_ivp(
            rhs,
            (0, duration),
            np.r_[initial, 0.0],
            method="DOP853",
            rtol=2e-10,
            atol=1e-9,
            max_step=20,
            events=peri,
        )
        if not s.success or len(s.y_events[0]) != 1:
            raise RuntimeError("Paired atmosphere calibration failed")
        return [
            elements(initial[:2], initial[2:4])["e_vector"][0] * 1000,
            (np.linalg.norm(s.y_events[0][0, :2]) - RE - inputs.perigee_altitude_m)
            / 1000,
            (s.y[4, -1] - inputs.collection_impulse_Ns)
            / max(inputs.collection_impulse_Ns, 1),
        ]

    fit = (
        root(calibrate, [pair[5] * 1000, pair[3] - vc, -1.5])
        if inputs.collection_impulse_Ns
        else None
    )
    if fit is not None:
        if not fit.success or np.linalg.norm(fit.fun) > 1e-6:
            raise RuntimeError("Paired retarget did not converge")
        pair[3] = vc + fit.x[1]
        pair[5] = fit.x[0] * 0.001
        r1, v1, r2, v2 = endpoints(pair, half, half, 2 * arm_m, 0.0)
        scoops = np.r_[r1, v1, r2, v2]
        ea, eb = elements(r1, v1), elements(r2, v2)
        report.update(
            spin_rad_s=float(pair[5]),
            center_tangential_offset_m_s=float(fit.x[1]),
            perigee_altitude_m=float(ea["perigee"] - RE),
            apogee_altitude_m=float(ea["apogee"] - RE),
            eccentricity_vectors=[ea["e_vector"].tolist(), eb["e_vector"].tolist()],
            ideal_scoop_period_s=float(2 * np.pi * np.sqrt(ea["a"] ** 3 / MU)),
            continuous_perigee_retargeted=True,
        )

    def integrate(coefficients, dense=False):
        def rhs(t, y):
            dp, *_ = pair_dynamics(y, half, half, (2 * arm_m, 0.0, 0.0), thrust)
            output = list(dp)
            rates = []
            for i, coefficient in enumerate(coefficients):
                r, v = y[6 + 4 * i : 8 + 4 * i], y[8 + 4 * i : 10 + 4 * i]
                a, drag = atmosphere(
                    r,
                    v,
                    coefficient,
                    inputs.lift_to_drag,
                    inputs.perigee_altitude_m,
                    inputs.scale_height_m,
                )
                output.extend(v)
                output.extend(gravity(r) + a)
                rates.append(inputs.scoop_mass_kg * drag)
            return np.r_[output, rates]

        sol = solve_ivp(
            rhs,
            (0, duration),
            np.r_[pair, scoops, 0.0, 0.0],
            method="DOP853",
            rtol=2e-10,
            atol=1e-9,
            max_step=20.0,
            dense_output=dense,
        )
        if not sol.success:
            raise RuntimeError(sol.message)
        return sol

    coefficients = [10 ** fit.x[2], 10 ** fit.x[2]] if fit is not None else [0.0, 0.0]
    sol = integrate(coefficients, True)
    t = np.linspace(0, duration, samples)
    y = sol.sol(t).T
    positions = []
    velocities = []
    tensions = []
    for yi in y:
        r1, v1, r2, v2 = endpoints(yi, half, half, 2 * arm_m, 0.0)
        positions.append([r1, r2, yi[6:8], yi[10:12]])
        velocities.append([v1, v2, yi[8:10], yi[12:14]])
        tensions.append(pair_dynamics(yi, half, half, (2 * arm_m, 0.0, 0.0), thrust)[1])
    r, v = np.array(positions), np.array(velocities)
    accelerations = []
    for j in range(len(t)):
        u = (r[j, 1] - r[j, 0]) / (2 * arm_m)
        a1 = tensions[j] * u / half + thrust / (2 * half) * normal(
            r[j, 0]
        ) / np.linalg.norm(r[j, 0])
        a2 = -tensions[j] * u / half + thrust / (2 * half) * normal(
            r[j, 1]
        ) / np.linalg.norm(r[j, 1])
        aero = [
            atmosphere(
                r[j, i + 2],
                v[j, i + 2],
                coefficients[i],
                inputs.lift_to_drag,
                inputs.perigee_altitude_m,
                inputs.scale_height_m,
            )[0]
            for i in range(2)
        ]
        accelerations.append(np.linalg.norm([a1, a2, *aero], axis=1))
    accelerations = np.array(accelerations)
    perigees = []
    for i in (2, 3):
        radial = np.sum(r[:, i] * v[:, i], axis=1)
        crossings = np.flatnonzero((radial[:-1] < 0) & (radial[1:] >= 0))
        if len(crossings) != 1:
            raise ValueError("Paired seed must have one perigee each")
        j = crossings[0]
        offset = 6 + 4 * (i - 2)
        tp = brentq(
            lambda ti, offset=offset: np.dot(
                sol.sol(ti)[offset : offset + 2], sol.sol(ti)[offset + 2 : offset + 4]
            ),
            t[j],
            t[j + 1],
        )
        rp = sol.sol(tp)[offset : offset + 2]
        perigees.append(
            {
                "time_s": tp,
                "altitude_m": float(np.linalg.norm(rp) - RE),
                "longitude_deg": float(np.degrees(np.arctan2(rp[1], rp[0]))),
            }
        )
    report.update(
        total_thrust_N=thrust,
        reference_drag_m_s2=coefficients,
        perigees=perigees,
        drag_impulses_Ns=y[-1, 14:16].tolist(),
        mother_min_altitude_m=float(np.linalg.norm(r[:, :2], axis=2).min() - RE),
        minimum_tension_N=float(min(tensions)),
        peak_tension_N=float(max(tensions)),
        peak_tether_acceleration_m_s2=float(max(abs(np.array(tensions))) / half),
        peak_non_gravitational_acceleration_m_s2=float(accelerations.max()),
        encounter_position_errors_m=[
            float(np.linalg.norm(r[-1, i + 2] - r[-1, i])) for i in range(2)
        ],
        encounter_speed_errors_m_s=[
            float(np.linalg.norm(v[-1, i + 2] - v[-1, i])) for i in range(2)
        ],
        perigee_time_spacing_s=perigees[1]["time_s"] - perigees[0]["time_s"],
        nominal_half_period_s=duration / 2,
    )
    if (
        report["minimum_tension_N"] < 0
        or report["mother_min_altitude_m"] < inputs.mother_floor_m
        or report["peak_non_gravitational_acceleration_m_s2"]
        > inputs.acceleration_limit_m_s2
        or min(p["altitude_m"] for p in perigees) < inputs.perigee_altitude_m - 1
    ):
        report["status"] = "CONSTRAINT_VIOLATION"
    return report, {
        "time_s": t,
        "positions_m": r,
        "velocities_m_s": v,
        "tension_N": np.array(tensions),
        "state": y,
        "acceleration_m_s2": accelerations,
    }
