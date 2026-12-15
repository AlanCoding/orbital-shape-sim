"""Physical unilateral-cable replay of a constrained rotovator trial.

Both massive mothership halves and the free scoop are integrated in Cartesian
coordinates. Slack is permitted; the line cannot push. The finite stiffness
regularizes taut engagement and its damping loss is explicitly accounted for.
The length profile controls the unstretched cable, NOT the endpoint separation.
"""

import numpy as np
from scipy.integrate import solve_ivp

from .physics import MU, RE, atmosphere, cross, gravity, normal
from .rotovator import endpoints, initial_state, reel


def replay(
    inputs, shot, stiffness=5_000.0, damping_ratio=0.05, samples=1601, rtol=2e-10
):
    if stiffness <= 0 or damping_ratio < 0:
        raise ValueError("Positive stiffness and nonnegative damping required")
    half = inputs.mother_mass_kg / 2
    masses = np.array([half, half, inputs.scoop_mass_kg])
    damping = 2 * damping_ratio * np.sqrt(stiffness * half / 2)
    y0 = initial_state(inputs, shot)
    r1, v1, r2, v2 = endpoints(y0, half, half, 2 * shot.arm_m, 0.0)
    # Initially unstrained line. Its short load-up transient is retained, not
    # eliminated by moving the endpoints away from the specified release state.
    state0 = np.r_[r1, v1, r2, v2, y0[6:10], np.zeros(7)]

    def forces(t, y):
        bodies = y[:12].reshape(3, 4)
        r, v = bodies[:, :2], bodies[:, 2:]
        line = reel(t, shot.flight_s, 2 * shot.arm_m, shot.reel_a_m, shot.reel_b_m)
        d = r[1] - r[0]
        length = np.linalg.norm(d)
        u = d / length
        extension = max(length - line[0], 0.0)
        strain_rate = np.dot(u, v[1] - v[0]) - line[1]
        tension = (
            max(0.0, stiffness * extension + damping * strain_rate)
            if extension > 0
            else 0.0
        )
        heat = (tension - stiffness * extension) * strain_rate if extension > 0 else 0.0
        thrust = np.array(
            [inputs.force / 2 * normal(ri) / np.linalg.norm(ri) for ri in r[:2]]
        )
        aero, drag = atmosphere(
            r[2],
            v[2],
            shot.reference_drag_m_s2,
            inputs.lift_to_drag,
            inputs.perigee_altitude_m,
            inputs.scale_height_m,
        )
        external = np.vstack([thrust, inputs.scoop_mass_kg * aero])
        total = external.copy()
        total[0] += tension * u
        total[1] -= tension * u
        return r, v, total, tension, extension, heat, line, external, drag

    def rhs(t, y):
        r, v, f, T, _extension, heat, line, external, drag = forces(t, y)
        dy = np.column_stack([v, gravity(r) + f / masses[:, None]]).ravel()
        return np.r_[
            dy,
            inputs.scoop_mass_kg * drag,
            np.sum(external[:2] * v[:2]),
            np.sum(cross(r[:2], external[:2])),
            np.dot(external[2], v[2]),
            cross(r[2], external[2]),
            -T * line[1],
            heat,
        ]

    def ground(t, y):
        return min(np.linalg.norm(y[i : i + 2]) - RE - 30000 for i in (0, 4, 8))

    ground.terminal = True
    ground.direction = -1
    sol = solve_ivp(
        rhs,
        (0, shot.flight_s),
        state0,
        method="DOP853",
        rtol=rtol,
        atol=rtol * 1e-3,
        max_step=min(10.0, 0.2 * np.sqrt(half / 2 / stiffness)),
        dense_output=True,
        events=ground,
    )
    if not sol.success:
        raise RuntimeError(sol.message)
    t = np.linspace(0, sol.t[-1], samples)
    y = sol.sol(t).T
    r = y[:, :12].reshape(-1, 3, 4)[:, :, :2]
    v = y[:, :12].reshape(-1, 3, 4)[:, :, 2:]
    values = [forces(ti, yi) for ti, yi in zip(t, y)]
    tension = np.array([z[3] for z in values])
    extension = np.array([z[4] for z in values])
    accelerations = np.array(
        [np.linalg.norm(z[2] / masses[:, None], axis=1) for z in values]
    )
    altitude = np.linalg.norm(r, axis=2) - RE
    E = (
        np.sum(
            masses * (np.sum(v * v, axis=2) / 2 - MU / np.linalg.norm(r, axis=2)),
            axis=1,
        )
        + 0.5 * stiffness * extension**2
    )
    H = np.sum(masses * cross(r, v), axis=1)
    energy_error = E - E[0] - y[:, 13] - y[:, 15] - y[:, 17] + y[:, 18]
    h_error = H - H[0] - y[:, 14] - y[:, 16]
    report = {
        "model": "unilateral elastic cable with two finite equal mothership masses",
        "stiffness_N_m": stiffness,
        "damping_ratio": damping_ratio,
        "completed_flight": bool(sol.t[-1] >= shot.flight_s),
        "elapsed_s": float(sol.t[-1]),
        "max_extension_m": float(extension.max()),
        "minimum_tension_N": float(tension.min()),
        "peak_tension_N": float(tension.max()),
        "slack_sample_fraction": float(np.mean(tension == 0)),
        "encounter_position_error_m": float(np.linalg.norm(r[-1, 2] - r[-1, 1])),
        "encounter_speed_error_m_s": float(np.linalg.norm(v[-1, 2] - v[-1, 1])),
        "mother_min_altitude_m": float(altitude[:, :2].min()),
        "scoop_min_altitude_m": float(altitude[:, 2].min()),
        "peak_acceleration_m_s2": float(accelerations.max()),
        "dissipated_energy_J": float(y[-1, 18]),
        "energy_accounting_error_J": float(max(abs(energy_error))),
        "angular_momentum_accounting_error_kg_m2_s": float(max(abs(h_error))),
        "verified_cycle": False,
    }
    report["status"] = (
        "CONSTRAINT_VIOLATION"
        if (
            altitude[:, :2].min() < inputs.mother_floor_m
            or accelerations.max() > inputs.acceleration_limit_m_s2
            or not report["completed_flight"]
        )
        else "NO_FEASIBLE_SOLUTION_FOUND"
    )
    return report, {
        "time_s": t,
        "positions_m": r,
        "velocities_m_s": v,
        "tension_N": tension,
        "extension_m": extension,
        "altitude_m": altitude,
        "acceleration_m_s2": accelerations,
        "state": y,
        "energy_accounting_error_J": energy_error,
        "angular_momentum_accounting_error": h_error,
    }
