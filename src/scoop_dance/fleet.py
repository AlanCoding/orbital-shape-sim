"""Separate, reduced station-response screen for phased scoop encounters.

Each completed collection/transfer is represented by a finite tangential load
pulse on the mothership. This tests eccentricity cancellation, not the mechanics
of delivering that load with a rotovator. The full barbell is in rotovator.py.
"""

import numpy as np
from scipy.integrate import solve_ivp
from scipy.optimize import least_squares
from scipy.special import i0e

from .physics import MU, RE


def phase_density(theta, center, width=0.08):
    """Normalized periodic von Mises pulse: integral over 2*pi is one."""
    kappa = 1 / width**2
    return np.exp(kappa * (np.cos(theta - center) - 1)) / (2 * np.pi * i0e(kappa))


def propagate_fleet(
    mass,
    radius,
    impulse,
    phases,
    thrust,
    vr=0.0,
    dv=0.0,
    turns=1,
    width=0.08,
    rtol=2e-10,
    samples_per_turn=800,
):
    if mass <= 0 or radius <= RE or impulse < 0 or thrust < 0 or width <= 0:
        raise ValueError("Invalid fleet model inputs")
    vc = np.sqrt(MU / radius)

    def rhs(theta, y):
        r, radial, tangential, _elapsed, _thrust_impulse, _load_impulse = y
        rate = tangential / r
        density = sum(phase_density(theta, ph, width) for ph in phases)
        load_force = impulse * density * rate
        return (
            np.array(
                [
                    radial,
                    tangential * tangential / r - MU / r**2,
                    -radial * tangential / r + (thrust - load_force) / mass,
                    1.0,
                    thrust,
                    load_force,
                ]
            )
            / rate
        )

    angles = np.linspace(0, turns * 2 * np.pi, turns * samples_per_turn + 1)
    sol = solve_ivp(
        rhs,
        (0, turns * 2 * np.pi),
        [radius, vr, vc + dv, 0, 0, 0],
        method="DOP853",
        rtol=rtol,
        atol=rtol * 1e-2,
        max_step=min(0.03, width / 2),
        t_eval=angles,
    )
    if not sol.success:
        raise RuntimeError(sol.message)
    r, radial, tangential = sol.y[:3]
    # Eccentricity vector in the local radial/transverse frame, then inertial.
    er = r * tangential**2 / MU - 1
    et = -r * radial * tangential / MU
    ex = er * np.cos(angles) - et * np.sin(angles)
    ey = er * np.sin(angles) + et * np.cos(angles)
    return sol, {
        "theta_rad": angles,
        "time_s": sol.y[3],
        "altitude_m": r - RE,
        "radial_velocity_m_s": radial,
        "tangential_velocity_m_s": tangential,
        "eccentricity": np.hypot(ex, ey),
        "eccentricity_x": ex,
        "eccentricity_y": ey,
    }


def study(
    mass=5_000_000.0,
    altitude=300_000.0,
    collection_impulse=6_000_000.0,
    perigee=85_000.0,
    turns=12,
):
    radius = RE + altitude
    period = 2 * np.pi * np.sqrt(radius**3 / MU)
    # Match angular momentum, not an unlabelled equality of impulses at different radii.
    impulse = collection_impulse * (RE + perigee) / radius
    rows, trajectories = [], {}
    for count in (1, 2):
        phases = np.pi / 2 + np.arange(count) * 2 * np.pi / count
        thrust = count * impulse / period
        _sol, arrays = propagate_fleet(
            mass, radius, impulse, phases, thrust, turns=turns
        )
        scale = impulse / mass

        def residual(x, phases=phases, thrust=thrust, scale=scale):
            solution, _ = propagate_fleet(
                mass,
                radius,
                impulse,
                phases,
                thrust * x[2],
                vr=x[0] * scale,
                dv=x[1] * scale,
                samples_per_turn=2,
                rtol=2e-9,
            )
            y = solution.y[:, -1]
            return (
                np.array(
                    [
                        (y[0] - radius) / radius * np.sqrt(MU / radius),
                        y[1] - x[0] * scale,
                        y[2] - np.sqrt(MU / radius) - x[1] * scale,
                    ]
                )
                / scale
            )

        fit = least_squares(
            residual,
            [0.0, 0.0, 1.0],
            bounds=([-10, -10, 0.5], [10, 10, 1.5]),
            diff_step=2e-5,
            max_nfev=60,
            xtol=1e-9,
            ftol=1e-9,
            gtol=1e-9,
        )
        tuned, tuned_arrays = propagate_fleet(
            mass,
            radius,
            impulse,
            phases,
            thrust * fit.x[2],
            vr=fit.x[0] * scale,
            dv=fit.x[1] * scale,
            turns=turns,
        )
        first = tuned.y[:, 800] - tuned.y[:, 0]
        rows.append(
            {
                "scoops": count,
                "model": "finite encounter-load pulses on one point station",
                "phase_separation_deg": 180 if count == 2 else None,
                "collection_impulse_each_Ns": collection_impulse,
                "effective_station_impulse_each_Ns": impulse,
                "continuous_thrust_N": thrust,
                "first_order_eccentricity_kick_per_encounter": 2
                * scale
                / np.sqrt(MU / radius),
                "initially_circular_final_eccentricity": float(
                    arrays["eccentricity"][-1]
                ),
                "initially_circular_min_altitude_m": float(arrays["altitude_m"].min()),
                "tuned_thrust_N": thrust * float(fit.x[2]),
                "initial_radial_velocity_m_s": scale * float(fit.x[0]),
                "initial_tangential_offset_m_s": scale * float(fit.x[1]),
                "one_turn_closure": {
                    "radius_m": float(first[0]),
                    "radial_velocity_m_s": float(first[1]),
                    "tangential_velocity_m_s": float(first[2]),
                },
                "shooting_residual_norm": float(np.linalg.norm(fit.fun)),
                "tuned_max_eccentricity": float(tuned_arrays["eccentricity"].max()),
                "tuned_altitude_range_m": [
                    float(tuned_arrays["altitude_m"].min()),
                    float(tuned_arrays["altitude_m"].max()),
                ],
                "turns": turns,
                "verified_rotovator_cycle": False,
            }
        )
        trajectories[f"{count}_circular"] = arrays
        trajectories[f"{count}_tuned"] = tuned_arrays
    return rows, trajectories
